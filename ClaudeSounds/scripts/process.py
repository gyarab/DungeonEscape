"""Turn raw Stable Audio candidates into game-ready takes, check them and write the manifest.

Usage: python process.py spec.json

For every sound in the spec, candidates are processed in seed order. A candidate
is used as a take only if it passes the automatic technical checks (length,
clipping, silence, onset count for steps). This is not a judgement of how good
it sounds: the person picks the best takes on index.html.

All audio edits run through ffmpeg (trim, mono fold-down, fades, high-pass,
resampling to 48 kHz, loop crossfade, gain, Vorbis). numpy is only used to
measure where to cut and to check the results.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "work" / "gen"
TMP = ROOT / "work" / "tmp"
SR = 48000
CEILING_DBTP = -1.0
LICENCE = ("Generated with Stable Audio 3 Small-SFX by Stability AI. The model is under the "
           "Stability AI Community License (https://stability.ai/license). Section IV(c)(iii): "
           "'You own any outputs generated from the Models'. Commercial use requires registering "
           "with Stability AI (https://stability.ai/community-license) and annual revenue under USD 1M. "
           "Outputs may not be used to train generative AI models. Not legal advice.")


def ff(*args):
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *args]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(cmd) + "\n" + r.stderr)
    return r


def envelope(x, sr, hop=0.005):
    mono = x.mean(axis=1) if x.ndim > 1 else x
    n = int(sr * hop)
    frames = len(mono) // n
    rms = np.sqrt(np.mean(mono[: frames * n].reshape(frames, n) ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms), hop


def loudness(path):
    """Integrated loudness and true peak via ffmpeg ebur128 (short clips padded with silence)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-af",
                        "apad=whole_dur=1.5,ebur128=peak=true:framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True)
    text = r.stderr.split("Summary:")[-1]
    lufs = tp = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("I:"):
            lufs = float(line.split()[1])
        if line.startswith("Peak:"):
            tp = float(line.split()[1])
    return lufs, tp


def mono_filter(channels):
    return "pan=mono|c0=0.5*c0+0.5*c1," if channels == 1 else ""


def render(src, dst, filt, channels):
    """Render src through filter chain to a 48 kHz float intermediate."""
    ff("-i", str(src), "-af",
       f"{mono_filter(channels)}{filt},aresample={SR}:resampler=soxr:precision=28",
       "-ac", str(channels), "-c:a", "pcm_f32le", str(dst))


def finish(tmp, wav, ogg, target, ceiling=CEILING_DBTP):
    lufs, tp = loudness(tmp)
    gain = target - lufs
    limited = False
    if tp + gain > ceiling:
        gain = ceiling - tp
        limited = True
    wav.parent.mkdir(parents=True, exist_ok=True)
    ogg.parent.mkdir(parents=True, exist_ok=True)
    ff("-i", str(tmp), "-af", f"volume={gain:.3f}dB", "-c:a", "pcm_s24le", str(wav))
    ff("-i", str(wav), "-c:a", "libvorbis", "-q:a", "6", str(ogg))
    return gain, limited


def measure(wav, kind):
    x, sr = sf.read(wav, always_2d=True)
    env, hop = envelope(x, sr)
    peak_db = 20 * np.log10(np.abs(x).max() + 1e-12)
    lufs, tp = loudness(wav)
    top = env.max()
    above = np.where(env > top - 40)[0]
    lead_ms = above[0] * hop * 1000 if len(above) else None
    pk = int(env.argmax())
    after = np.where(env[pk:] < top - 40)[0]
    tail_ms = after[0] * hop * 1000 if len(after) else (len(env) - pk) * hop * 1000
    m = {
        "seconds": round(len(x) / sr, 3),
        "channels": x.shape[1],
        "sample_rate": sr,
        "peak_dbfs": round(peak_db, 2),
        "true_peak_dbtp": tp,
        "lufs": lufs,
        "clipped_samples": int((np.abs(x) >= 0.999).sum()),
        "lead_silence_ms": (round(lead_ms, 1) if lead_ms is not None else None) if kind != "loop" else None,
        "silent_fraction": round(float((env < -60).mean()), 3),
        "decay_to_-40db_ms": round(tail_ms, 1),
        "dc_offset": round(float(x.mean()), 5),
    }
    if kind == "loop":
        d = np.abs(np.diff(x, axis=0)).mean()
        seam = np.abs(x[0] - x[-1]).mean()
        n = int(0.05 * sr)
        a = 20 * np.log10(np.sqrt((x[-n:] ** 2).mean()) + 1e-12)
        b = 20 * np.log10(np.sqrt((x[:n] ** 2).mean()) + 1e-12)
        m["seam_jump_vs_mean_step"] = round(float(seam / (d + 1e-12)), 2)
        steps_ = np.abs(np.diff(x, axis=0)).mean(axis=1)
        m["seam_jump_percentile"] = round(float((steps_ < seam).mean() * 100), 2)
        m["seam_level_change_db"] = round(float(b - a), 2)
        frames = len(x) // n
        lv = 20 * np.log10(np.sqrt((x[: frames * n] ** 2).reshape(frames, n, -1).mean(axis=(1, 2))) + 1e-12)
        m["seam_level_percentile"] = round(float((np.abs(np.diff(lv)) < abs(b - a)).mean() * 100), 2)
        if x.shape[1] == 2:
            l, r = x[:, 0], x[:, 1]
            m["stereo_correlation"] = round(float(np.corrcoef(l, r)[0, 1]), 3)
    return m


def problems(m, sound, stretch=1.0):
    out = []
    if m["clipped_samples"]:
        out.append(f"{m['clipped_samples']} clipped samples")
    if sound["kind"] != "loop":
        lo, hi = sound["length"]
        if not lo * 0.8 <= m["seconds"] <= hi * 1.15 * stretch:
            out.append(f"length {m['seconds']} s outside {lo}-{hi} s")
        if m["lead_silence_ms"] is not None and m["lead_silence_ms"] > 30:
            out.append(f"{m['lead_silence_ms']} ms leading silence")
    else:
        if m["silent_fraction"] > 0.2:
            out.append(f"{m['silent_fraction']*100:.0f}% silent")
        if m["seam_jump_percentile"] > 99.5 or m["seam_level_percentile"] > 99:
            out.append("audible seam risk")
    if m["lufs"] is None or m["lufs"] < sound["lufs"] - 4:
        out.append(f"quieter than target ({m['lufs']} LUFS) because the peak limited the gain")
    return out


def spectrogram(wav, png):
    png.parent.mkdir(parents=True, exist_ok=True)
    ff("-i", str(wav), "-lavfi",
       "showspectrumpic=s=720x200:legend=1:scale=log:fscale=log:color=intensity:stop=20000:mode=combined",
       "-frames:v", "1", str(png))


def onsets(x, sr, sound):
    env, hop = envelope(x, sr)
    top = env.max()
    rise = np.diff(env, prepend=env[0])
    floor, need, gap = sound.get("onset_floor", 22), sound.get("onset_rise", 6), sound.get("min_gap", 0.28)
    cand = [i for i in range(2, len(env) - 2)
            if env[i] > top - floor and rise[i] > need and env[i] >= env[i - 2:i + 3].max() - 6]
    picked = []
    for i in cand:
        if not picked or (i - picked[-1]) * hop >= gap:
            picked.append(i)
    return [p * hop for p in picked], env, hop


def oneshot_cut(x, sr, sound):
    env, hop = envelope(x, sr)
    top = env.max()
    head, tail_db = sound.get("cut_db", [40, 52])
    above = np.where(env > top - head)[0]
    start = max(0.0, above[0] * hop - 0.004)
    tail = np.where(env > top - tail_db)[0]
    end = tail[-1] * hop + 0.06
    lo, hi = sound["length"]
    end = min(end, start + hi, len(x) / sr)
    return start, end


def read_candidate(cand):
    x, sr = sf.read(cand, always_2d=True)
    x = x[: len(x) - int(0.08 * sr)]  # the last ~50 ms of a generation can hold a decoder glitch
    # generation runs without the library's clamp, so real clipping shows up as flat-topped runs
    mono = x.mean(axis=1)
    flat = (np.diff(mono) == 0) & (np.abs(mono[1:]) > 0.5 * np.abs(mono).max())
    return x, sr, int(flat.sum())


def finalize(sound, name, tmp, meta, cand, filt, t, label=None, stretch=1.0):
    wav = ROOT / "wav" / sound["id"] / f"{name}.wav"
    ogg = ROOT / "ogg" / sound["id"] / f"{name}.ogg"
    gain, limited = finish(tmp, wav, ogg, sound["lufs"], ceiling=-3.0 if sound["kind"] == "loop" else CEILING_DBTP)
    tmp.unlink(missing_ok=True)
    m = measure(wav, sound["kind"])
    png = ROOT / "spectro" / sound["id"] / f"{name}.png"
    spectrogram(wav, png)
    rec = {
        "file": str(wav.relative_to(ROOT)),
        "ogg": str(ogg.relative_to(ROOT)),
        "spectrogram": str(png.relative_to(ROOT)),
        "sound": sound["id"],
        "take": t,
        "variation": int(name.split("_v")[1]) if "_v" in name else None,
        "label": label,
        "purpose": sound["purpose"],
        "prompt": meta["prompt"],
        "seed": meta["seed"],
        "model": f"stabilityai/stable-audio-3-{meta.get('model', 'small-sfx')}",
        "steps": meta.get("steps", 8),
        "raw_candidate": str(cand.relative_to(ROOT)) if cand else None,
        "processing": f"{filt}, resampled to 48 kHz (soxr), gain {gain:+.2f} dB toward {sound['lufs']} LUFS"
                      f"{' (limited by the true-peak ceiling)' if limited else ''}, 24-bit WAV; OGG Vorbis q6",
        "source": "Stable Audio 3 Small-SFX, generated locally on the CPU" + (", layered with ffmpeg" if meta.get("parts") else ""),
        "licence": LICENCE,
        "loop": sound["kind"] == "loop",
        "checks": m,
    }
    if meta.get("parts"):
        rec["parts"] = meta["parts"]
    if meta.get("derived_from"):
        rec["derived_from"] = meta["derived_from"]
    return rec, problems(m, sound, stretch=stretch)


def cut_entry(sound, cand, x, sr, meta, name, s, e, t, semis=0, label=None):
    tmp = TMP / f"{name}.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    d = e - s
    fo = min(sound.get("fade_out", 0.08 if sound["kind"] == "steps" else 0.25), d * 0.35)
    hp = sound.get("highpass", 35)
    chain = (f"atrim={s:.4f}:{e:.4f},asetpts=N/SR/TB,highpass=f={hp},"
             f"afade=t=in:d=0.002,afade=t=out:st={d-fo:.4f}:d={fo:.4f}:curve=exp")
    if semis:
        chain += f",asetrate={sr}*{2 ** (semis / 12):.6f}"
    render(cand, tmp, chain, sound["channels"])
    filt = (f"cut {s:.3f}-{e:.3f}s of the raw take, "
            f"{f'pitched {semis:+d} semitones by playback rate (also slower), ' if semis else ''}"
            f"{'mono fold-down, ' if sound['channels'] == 1 else ''}{hp} Hz high-pass, "
            f"2 ms fade-in, {fo*1000:.0f} ms fade-out")
    return finalize(sound, name, tmp, meta, cand, filt, t, label=label, stretch=2 ** (-semis / 12))


def loop_entry(sound, cand, meta, name, t):
    tmp = TMP / f"{name}.wav"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    s = meta.get("loop_start", sound.get("loop_start", 2.0))
    L, c, ch = meta.get("loop_seconds", sound["loop_seconds"]), sound["crossfade"], sound["channels"]
    full = TMP / f"{name}_full.wav"  # filter and resample the whole take first, so no filter starts inside the loop
    render(cand, full, f"highpass=f={sound.get('highpass', 25)}", ch)
    ff("-i", str(full), "-filter_complex",
       f"[0]asplit=3[a][b][m];"
       f"[a]atrim={s+L}:{s+L+c},asetpts=N/SR/TB,afade=t=out:d={c}:curve=qsin[ta];"
       f"[b]atrim={s}:{s+c},asetpts=N/SR/TB,afade=t=in:d={c}:curve=qsin[hb];"
       f"[ta][hb]amix=inputs=2:normalize=0[head];"
       f"[m]atrim={s+c}:{s+L},asetpts=N/SR/TB[body];"
       f"[head][body]concat=n=2:v=0:a=1[out]",
       "-map", "[out]", "-ac", str(ch), "-c:a", "pcm_f32le", str(tmp))
    full.unlink(missing_ok=True)
    filt = (f"loop {L}s from {s}s of the raw take, {c}s equal-power crossfade of the end into the start, "
            f"{'mono fold-down, ' if ch == 1 else ''}{sound.get('highpass', 25)} Hz high-pass")
    return finalize(sound, name, tmp, meta, cand, filt, t)


HARD = ("clipped", "outside", "silent", "leading silence")


def is_hard(reasons):
    return [r for r in reasons if any(h in r for h in HARD)]


def drop(recs):
    for r in recs:
        for k in ("file", "ogg", "spectrogram"):
            (ROOT / r[k]).unlink(missing_ok=True)


def cand_index(path):
    return int(re.search(r"_c(\d+)_s[^_]*$", path.stem).group(1))


def overload(meta):
    """Garbage generations decode far over full scale; real ones stay near or under 1.0."""
    return not meta.get("composite") and meta.get("raw_peak", 0) > 2.5


def candidates(sound):
    return sorted((GEN / sound["id"]).glob("*.wav"), key=cand_index)


def process_sound(sound, manifest_sounds=None):
    for sub in ("wav", "ogg", "spectro"):
        for old in (ROOT / sub / sound["id"]).glob("*"):
            old.unlink()
    takes, rejects = [], []
    if sound["kind"] == "derived":
        takes = derive(sound, manifest_sounds)
    elif sound.get("set"):
        groups = {}
        for cand in candidates(sound):
            meta = json.loads(cand.with_suffix(".json").read_text())
            groups.setdefault(meta["prompt"], []).append((cand, meta))
        for prompt, items in groups.items():
            if len(takes) >= sound["takes"]:
                break
            t = len(takes) + 1
            recs = []
            for cand, meta in items:
                if len(recs) >= sound["variations"]:
                    break
                if overload(meta):
                    rejects.append({"candidate": cand.name, "reason": f"decoder overload (raw peak {meta['raw_peak']:.1f}x full scale)"})
                    continue
                x, sr, flat = read_candidate(cand)
                if flat > 3:
                    rejects.append({"candidate": cand.name, "reason": f"flat-topped (clipped) samples: {flat}"})
                    continue
                s, e = oneshot_cut(x, sr, sound)
                rec, reasons = cut_entry(sound, cand, x, sr, meta, f"{sound['id']}_t{t}_v{len(recs)+1}", s, e, t)
                if is_hard(reasons):
                    drop([rec])
                    rejects.append({"candidate": cand.name, "reason": "; ".join(is_hard(reasons))})
                    continue
                rec["warnings"] = reasons
                recs.append(rec)
            if len(recs) >= max(3, sound["variations"] - 1):
                takes.append(recs)
            else:
                drop(recs)
                rejects.append({"candidate": f"prompt group '{prompt[:60]}...'", "reason": f"only {len(recs)} usable variations"})
    else:
        per_prompt = {}
        for cand in candidates(sound):
            if len(takes) >= sound["takes"]:
                break
            meta = json.loads(cand.with_suffix(".json").read_text())
            limit = sound.get("label_takes", {}).get(meta["prompt"], sound.get("per_prompt"))
            if limit and per_prompt.get(meta["prompt"], 0) >= limit:
                continue
            if overload(meta):
                rejects.append({"candidate": cand.name, "reason": f"decoder overload (raw peak {meta['raw_peak']:.1f}x full scale)"})
                continue
            x, sr, flat = read_candidate(cand)
            if flat > 3:
                rejects.append({"candidate": cand.name, "reason": f"flat-topped (clipped) samples: {flat}"})
                continue
            t = len(takes) + 1
            base = f"{sound['id']}_t{t}"
            recs, reasons = [], []
            if sound["kind"] == "steps":
                times, env, hop = onsets(x, sr, sound)
                if len(times) < sound["variations"]:
                    rejects.append({"candidate": cand.name, "reason": f"only {len(times)} clear onsets"})
                    continue
                strength = [env[int(s / hop):int(s / hop) + 10].max() for s in times]
                order = sorted(sorted(range(len(times)), key=lambda i: -strength[i])[:sound["variations"]])
                for v, i in enumerate(order, 1):
                    s = max(0.0, times[i] - 0.012)
                    nxt = times[i + 1] - 0.03 if i + 1 < len(times) else len(x) / sr
                    seg_env = env[int(s / hop):int(min(nxt, s + sound["length"][1]) / hop)]
                    quiet = np.where(seg_env < seg_env.max() - sound.get("tail_db", 45))[0]
                    quiet = quiet[quiet > 8]
                    e = s + (quiet[0] * hop + 0.03 if len(quiet) else len(seg_env) * hop)
                    e = min(e, nxt, s + sound["length"][1])
                    rec, r = cut_entry(sound, cand, x, sr, meta, f"{base}_v{v}", s, e, t)
                    recs.append(rec); reasons += r
            elif sound["kind"] == "oneshot":
                s, e = oneshot_cut(x, sr, sound)
                variants = sound.get("pitch_variants") or [None]
                for v, semis in enumerate(variants, 1):
                    name = f"{base}_v{v}" if semis is not None else base
                    label = (f"{semis:+d} semitones" if semis else "original") if semis is not None else None
                    rec, r = cut_entry(sound, cand, x, sr, meta, name, s, e, t, semis=semis or 0, label=label)
                    recs.append(rec); reasons += r
            else:
                rec, r = loop_entry(sound, cand, meta, base, t)
                recs.append(rec); reasons += r
            if is_hard(reasons):
                rejects.append({"candidate": cand.name, "reason": "; ".join(sorted(set(is_hard(reasons))))})
                drop(recs)
                continue
            for rec in recs:
                rec["warnings"] = problems(rec["checks"], sound,
                                           stretch=rec["checks"]["seconds"] / recs[0]["checks"]["seconds"])
            per_prompt[meta["prompt"]] = per_prompt.get(meta["prompt"], 0) + 1
            takes.append(recs)
    entry = {
        "id": sound["id"],
        "group": sound.get("group"),
        "cadence": sound.get("cadence"),
        "purpose": sound["purpose"],
        "kind": sound["kind"],
        "channels": sound["channels"],
        "target_lufs": sound["lufs"],
        "prompt_names": {**dict(zip(sound.get("prompts", []), sound.get("prompt_names", []))),
                         **{c["label"]: c.get("name", "layered") for c in (sound.get("composes") or ([sound["compose"]] if sound.get("compose") else []))}},
        "takes": takes,
        "rejected_candidates": rejects,
    }
    print(f"{sound['id']}: {len(takes)} takes, {len(rejects)} rejected", flush=True)
    return entry


def derive(sound, manifest_sounds):
    """Filter every file of another sound (and optionally layer a part on top) to make e.g. steps heard through a floor."""
    src = next(s for s in manifest_sounds if s["id"] == sound["from"])
    layer = candidates({"id": sound["layer"]}) if sound.get("layer") else []
    takes = []
    if sound.get("variants"):
        for ti, tn in enumerate(sound["takes_from"], 1):
            r = src["takes"][tn - 1][sound.get("file_index", 0)]
            recs = []
            for vi, var in enumerate(sound["variants"], 1):
                name = f"{sound['id']}_t{ti}_v{vi}"
                tmp = TMP / f"{name}.wav"
                tmp.parent.mkdir(parents=True, exist_ok=True)
                ff("-i", str(ROOT / r["file"]), "-af", var["filter"].replace("SR", str(SR)), "-ac", "1", "-c:a", "pcm_f32le", str(tmp))
                meta = {"prompt": r["prompt"], "seed": r["seed"], "derived_from": r["file"]}
                rec, reasons = finalize(sound, name, tmp, meta, None,
                                        f"derived from your approved {r['file']}: {var['label']} ({var['filter']})", ti, label=var["label"])
                rec["warnings"] = reasons
                recs.append(rec)
            takes.append(recs)
        return takes
    for ti, take in enumerate(src["takes"][: sound["takes"]], 1):
        recs = []
        for vi, r in enumerate(take, 1):
            name = f"{sound['id']}_t{ti}_v{vi}"
            tmp = TMP / f"{name}.wav"
            tmp.parent.mkdir(parents=True, exist_ok=True)
            srcwav = ROOT / r["file"]
            meta = {"prompt": r["prompt"], "seed": r["seed"], "derived_from": r["file"]}
            if layer:
                lc = layer[(ti * 7 + vi) % len(layer)]
                lmeta = json.loads(lc.with_suffix(".json").read_text())
                x, sr, _ = read_candidate(lc)
                s, e = oneshot_cut(x, sr, {"length": [0.05, sound["layer_seconds"]]})
                ff("-i", str(srcwav), "-i", str(lc), "-filter_complex",
                   f"[0]{sound['filter']}[a];"
                   f"[1]atrim={s:.4f}:{e:.4f},asetpts=N/SR/TB,pan=mono|c0=0.5*c0+0.5*c1,"
                   f"aresample={SR}:resampler=soxr,highpass=f=300,afade=t=out:st={max(0.01,(e-s)*0.5):.3f}:d={(e-s)*0.5:.3f},"
                   f"volume={sound['layer_gain_db']}dB,adelay={int(sound.get('layer_delay', 0.02)*1000)}[b];"
                   f"[a][b]amix=inputs=2:normalize=0:duration=longest",
                   "-ac", "1", "-c:a", "pcm_f32le", str(tmp))
                meta["parts"] = [{"role": "creature step", "file": r["file"]},
                                 {"role": sound["layer"], "raw": str(lc.relative_to(ROOT)), "prompt": lmeta["prompt"], "seed": lmeta["seed"]}]
                filt = f"derived from {r['file']}: {sound['filter']}; layered with {sound['layer']} ({lmeta['seed']}) at {sound['layer_gain_db']} dB"
            else:
                ff("-i", str(srcwav), "-af", sound["filter"], "-ac", "1", "-c:a", "pcm_f32le", str(tmp))
                filt = f"derived from {r['file']}: {sound['filter']}"
            rec, reasons = finalize(sound, name, tmp, meta, None, filt, ti)
            rec["warnings"] = reasons
            recs.append(rec)
        takes.append(recs)
    return takes


def main():
    from multiprocessing import Pool
    spec = json.loads(Path(sys.argv[1]).read_text())
    only = set(sys.argv[2:])
    mpath = ROOT / "manifest.json"
    manifest = json.loads(mpath.read_text()) if mpath.exists() else {}
    manifest.update({"generator": "Stable Audio 3 Small-SFX (CPU), https://github.com/Stability-AI/stable-audio-3",
                     "format": "WAV 48 kHz 24-bit master + OGG Vorbis q6 for the game",
                     "licence": LICENCE})
    todo = [s for s in spec["sounds"] if not s.get("part") and (not only or s["id"] in only)]
    old = {s["id"]: s for s in manifest.get("sounds", [])}
    plain = [s for s in todo if s["kind"] != "derived"]
    with Pool(6) as pool:
        results = pool.map(process_sound, plain, chunksize=1)
    def carry(e):
        prev = old.get(e["id"])
        if prev:
            hist = prev.get("review_history", [])
            if prev.get("review"):
                hist = hist + [{**prev["review"], "takes_then": [[r["file"] for r in t] for t in prev["takes"]]}]
            if hist:
                e["review_history"] = hist
        old[e["id"]] = e

    for e in results:
        carry(e)
    for s in todo:
        if s["kind"] == "derived":
            carry(process_sound(s, list(old.values())))
    order = {s["id"]: i for i, s in enumerate(spec["sounds"])}
    sounds = sorted(old.values(), key=lambda s: order.get(s["id"], -1))
    manifest["sounds"] = sounds
    mpath.write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()

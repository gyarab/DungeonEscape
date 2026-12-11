"""Build layered candidates from separately generated parts, so process.py treats them like any raw take.

Usage: python compose.py spec.json [only_sound ...]

A sound with a "compose" block gets candidates work/gen/<id>/<id>_c<100+n>_s<seeds>.wav.
Modes:
  sequence  parts placed one after another ("gap" seconds after the previous part ends,
            negative to overlap), each cut to its active region and peak-matched to gain_db
  mix       whole parts layered from t=0, loudness-matched to lufs_offset (for beds)
  xfade     explicit raw files joined end to start with an equal-power crossfade (longer beds)
  layer     explicit raw files layered from t=0, loudness-matched
numpy measures where to cut and how loud parts are; ffmpeg does all trimming and mixing.
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from process import GEN, ROOT, cand_index, ff, loudness, oneshot_cut, read_candidate  # noqa: E402

RAW_SR = 44100


def part_candidates(pid):
    return sorted((GEN / pid).glob("*.wav"), key=cand_index)


def meta_of(path):
    return json.loads(Path(path).with_suffix(".json").read_text())


def approved_meta(path):
    """Prompt and seed of an approved, already processed take, looked up in the manifest."""
    m = json.loads((ROOT / "manifest.json").read_text())
    rel = str(Path(path).relative_to(ROOT))
    for s in m["sounds"]:
        for t in s["takes"]:
            for r in t:
                if r["file"] == rel:
                    return {"prompt": r["prompt"], "seed": r["seed"]}
    return {"prompt": "unknown", "seed": None}


def build(sound, n, out):
    c = sound["compose"]
    mode = c["mode"]
    inputs, chains, parts = [], [], []
    if mode == "sequence":
        t = 0.0
        for k, p in enumerate(c["parts"]):
            if p.get("files"):
                src = ROOT / p["files"][(n + p.get("offset", 0)) % len(p["files"])]
            else:
                cands = part_candidates(p["from"])
                src = cands[(n + p.get("offset", 0)) % len(cands)]
            x, sr, _ = read_candidate(src)
            if p.get("starts"):  # fixed cut points into a longer approved file (one per composite)
                s = p["starts"][n % len(p["starts"])]
                e = min(len(x) / sr, s + p.get("max", 2.0))
            else:
                s, e = oneshot_cut(x, sr, {"length": [0.0, p.get("max", 2.0)]})
            seg = x[int(s * sr):int(e * sr)]
            peak = 20 * np.log10(np.abs(seg).max() + 1e-9)
            at = p.get("at", t + p.get("gap", 0.0)) if k else 0.0
            at = max(0.0, at)
            fo = min(0.15, (e - s) * 0.3)
            inputs += ["-i", str(src)]
            pre = p.get("filter", "") + "," if p.get("filter") else ""
            chains.append(f"[{k}]aresample={RAW_SR},aformat=channel_layouts=stereo,atrim={s:.4f}:{e:.4f},asetpts=N/SR/TB,{pre}afade=t=in:d=0.003,"
                          f"afade=t=out:st={e-s-fo:.4f}:d={fo:.4f},volume={p.get('gain_db', 0) - peak:.2f}dB,"
                          f"adelay={int(at*1000)}:all=1[p{k}]")
            m = meta_of(src) if src.with_suffix(".json").exists() else approved_meta(src)
            parts.append({"role": p.get("role", p.get("from")), "raw": str(src.relative_to(ROOT)), "prompt": m["prompt"], "seed": m["seed"],
                          "cut": [round(s, 3), round(e, 3)], "at": round(at, 3), "gain_db": p.get("gain_db", 0)})
            t = at + (e - s)
    elif mode in ("mix", "layer"):
        for k, p in enumerate(c["parts"]):
            if mode == "mix":
                cands = part_candidates(p["from"])
                src = cands[(n + p.get("offset", 0)) % len(cands)]
            else:
                src = ROOT / p["file"]
            s0, s1 = p.get("start", 0), p.get("end")
            lufs, _ = loudness(src)
            inputs += ["-i", str(src)]
            trim = f"atrim={s0}:{s1}," if s1 else (f"atrim={s0}," if s0 else "")
            chains.append(f"[{k}]{trim}asetpts=N/SR/TB,volume={p.get('lufs_offset', 0) - lufs:.2f}dB[p{k}]")
            m = meta_of(src)
            parts.append({"role": p.get("from", p.get("file")), "raw": str(src.relative_to(ROOT)), "prompt": m["prompt"],
                          "seed": m["seed"], "lufs_offset": p.get("lufs_offset", 0)})
    elif mode == "xfade":
        d = c["crossfade"]
        for k, p in enumerate(c["parts"]):
            src = ROOT / p["file"]
            lufs, _ = loudness(src)
            inputs += ["-i", str(src)]
            chains.append(f"[{k}]atrim={p['start']}:{p['end']},asetpts=N/SR/TB,volume={-lufs - 30:.2f}dB[p{k}]")
            m = meta_of(src)
            parts.append({"role": "bed section", "raw": str(src.relative_to(ROOT)), "prompt": m["prompt"], "seed": m["seed"],
                          "cut": [p["start"], p["end"]]})
    k = len(c["parts"])
    if mode == "xfade":
        graph = ";".join(chains)
        prev = "p0"
        for i in range(1, k):
            graph += f";[{prev}][p{i}]acrossfade=d={c['crossfade']}:c1=qsin:c2=qsin[x{i}]"
            prev = f"x{i}"
        graph += f";[{prev}]anull[out]"
    else:
        graph = ";".join(chains) + ";" + "".join(f"[p{i}]" for i in range(k)) + \
            f"amix=inputs={k}:normalize=0:duration=longest[out]"
    out.parent.mkdir(parents=True, exist_ok=True)
    ff(*inputs, "-filter_complex", graph, "-map", "[out]", "-ar", str(RAW_SR), "-ac", "2", "-c:a", "pcm_f32le", str(out))
    x, _ = sf.read(out)
    meta = {"prompt": c["label"], "seed": [p["seed"] for p in parts], "model": "small-sfx", "steps": 8,
            "parts": parts, "composite": mode, "raw_peak": float(np.abs(x).max())}
    meta.update({k2: v for k2, v in c.get("meta", {}).items()})
    out.with_suffix(".json").write_text(json.dumps(meta, indent=1))


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    only = set(sys.argv[2:])
    for sound in spec["sounds"]:
        comps = sound.get("composes") or ([sound["compose"]] if sound.get("compose") else [])
        if not comps or (only and sound["id"] not in only):
            continue
        idx = 100
        for comp in comps:
            for n in range(comp.get("count", 1)):
                idx += 1
                out = GEN / sound["id"] / f"{sound['id']}_c{idx}_s{comp['label'][:0]}x{n}.wav"
                for old in (GEN / sound["id"]).glob(f"{sound['id']}_c{idx}_*"):
                    old.unlink()
                build({**sound, "compose": comp}, n, out)
                print("composed", out.name, flush=True)


if __name__ == "__main__":
    main()

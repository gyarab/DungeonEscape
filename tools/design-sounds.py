#!/usr/bin/env python3
"""Design the cues that have no recording yet from the approved recordings already in the game.

Usage: python3 tools/design-sounds.py [id ...]

Each cue below is a recipe: approved takes from sounds/ are trimmed, pitched, filtered, stretched,
layered and repeated with sox. Results go to sounds-designed/<id>/<id>_d<n>.ogg with a
sounds-designed/manifest.json; tools/sync-assets.mjs merges them into sounds/library.json.
An approved recording of the same ID in ClaudeSounds always takes precedence over a designed one.
Needs sox with Ogg Vorbis support. The output is the same for the same sources (seeded variation).
"""
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "sounds"
OUT = ROOT / "sounds-designed"
RATE = "48000"
tmp = Path(tempfile.mkdtemp(prefix="design-sounds-"))
_n = 0


def t(name="x"):
    global _n
    _n += 1
    return tmp / f"{name}_{_n}.wav"


def sox(*args):
    subprocess.run(["sox", *map(str, args)], check=True, stderr=subprocess.PIPE)


def src(sound_id, i=0):
    files = sorted((SRC / sound_id).glob("*.ogg"))
    if not files:
        raise SystemExit(f"missing source {sound_id}")
    return files[i % len(files)]


def fx(inp, *effects):
    """inp -> mono 48 kHz wav with the sox effects applied."""
    out = t()
    sox(inp, "-c", "1", "-r", RATE, out, *effects)
    return out


def pad(inp, delay):
    return fx(inp, "pad", f"{delay:.3f}") if delay > 0 else inp


def mix(*layers):
    """layers: (file, gain_dB, delay_s). Each layer is delayed and levelled, then summed."""
    parts = [fx(pad(f, d), "gain", g) for f, g, d in layers]
    if len(parts) == 1:
        return parts[0]
    out = t("mix")
    sox("-m", *parts, out)
    return out


def cat(*files):
    out = t("cat")
    sox(*files, out)
    return out


def silence(seconds):
    out = t("sil")
    sox("-n", "-c", "1", "-r", RATE, out, "trim", "0", f"{seconds:.3f}")
    return out


def tone(*args):
    out = t("tone")
    sox("-n", "-c", "1", "-r", RATE, out, "synth", *args)
    return out


def finish(inp, sound_id, n, fade_out=0.04, level=-1.0):
    d = OUT / sound_id
    d.mkdir(parents=True, exist_ok=True)
    out = d / f"{sound_id}_d{n}.ogg"
    sox(inp, "-C", "5", out, "highpass", "35", "fade", "t", "0.004", "0", f"{fade_out}", "gain", "-n", level)
    return out.name


# ---------- recipes: (id, kind, purpose, variations, build(rng, n)) ----------
def claw_scratch(r, n):
    # claws dragged down a locker door: a wood scrape pitched up and thinned, over the locker rattle
    a = fx(src("wedge_place", n), "pitch", 350 + r.randint(-80, 80), "highpass", 1400, "tempo", 0.7)
    b = fx(src("locker_check", n), "highpass", 700)
    c = fx(src("wedge_place", n + 1), "pitch", 600 + r.randint(-60, 60), "highpass", 2200, "tempo", 0.6)
    return mix((b, -9, 0), (a, 0, 0.05), (c, -4, 0.32))


def false_latch(r, n):
    # a latch that catches twice: the bronze lock's first clack, again a beat later and a little lower
    clack = fx(src("bronze_unlock", n), "trim", 0, 0.42, "fade", "l", "0", "0.42", "0.08")
    second = fx(clack, "pitch", -120 - r.randint(0, 60))
    return cat(clack, silence(0.18 + r.random() * 0.06), second)


def hunter_alert(r, n):
    # a sharp snort: the front of a growl, pitched up and cut short, with a breath behind it
    g = fx(src("monster_growl", 2 * n), "trim", 0.05, 0.42, "fade", "l", "0.01", "0.42", "0.25", "pitch", 380 + r.randint(-60, 60), "highpass", 260)
    b = fx(src("monster_ambush_breath", n), "trim", 0, 0.5, "fade", "l", "0", "0.5", "0.15", "highpass", 900)
    return mix((g, 0, 0), (b, -8, 0.12))


def hunter_intercept(r, n):
    # moving off to cut you off: a growl dropped lower that rises as it goes
    g = fx(src("monster_growl", 2 * n + 1), "pitch", -350, "bend", "0.1,500,0.8", "tempo", 0.85)
    return mix((g, 0, 0), (fx(src("hunter_step", n), "lowpass", 900), -6, 0.6))


def lurker_alert(r, n):
    # a long wet click: three short knocks pitched high, over a low throat rumble
    k = fx(src("stone_impact", n), "trim", 0, 0.06, "fade", "l", "0", "0.06", "0.02", "pitch", 1100 + r.randint(-100, 100), "highpass", 1800)
    clicks = cat(k, silence(0.07), fx(k, "pitch", -80), silence(0.09), fx(k, "pitch", 60))
    rumble = fx(src("monster_growl", n + 3), "pitch", -700, "lowpass", 500, "trim", 0, 0.6, "fade", "l", "0.05", "0.6", "0.2")
    return mix((rumble, -10, 0), (clicks, 0, 0.05))


def lurker_intercept(r, n):
    # a heavy body dragged fast along stone
    s = fx(src("tower_rope", n), "tempo", 0.45, "lowpass", 900, "pitch", -400)
    s2 = fx(src("wedge_place", n), "tempo", 0.5, "lowpass", 700, "pitch", -600)
    return mix((s, 0, 0), (s2, -3, 0.25), (fx(src("lurker_step", n), "lowpass", 600), -5, 0.7))


def keeper_step(r, n):
    # a heavy rubber boot, and the pipe he drags grinding along the floor after it
    boot = fx(src("step_walk_steel", n), "lowpass", 1300, "pitch", -250)
    thud = fx(src("hunter_step", n), "lowpass", 400)
    scrape = fx(src("tower_loose_metal", 0), "trim", 0.05 * (n % 4), 0.42, "fade", "l", "0.01", "0.42", "0.12", "highpass", 1500,
                "pitch", r.randint(-200, 200), "tempo", 1.1)
    return mix((thud, -6, 0), (boot, 0, 0), (scrape, -9, 0.06))


def keeper_alert(r, n):
    # a hiss through the respirator, then the click of its valve
    hiss = fx(src("monster_ambush_breath", n + 1), "pitch", 300, "highpass", 700, "equalizer", 2400, "1q", 9, "flanger", "0", "2", "0", "70", "0.6", "gain", "-n", "-1")
    click = fx(src("camera_switch", n), "trim", 0, 0.08, "fade", "l", "0", "0.08", "0.03", "highpass", 2500)
    return mix((hiss, 0, 0), (click, -11, 0.55))


def keeper_intercept(r, n):
    # the pipe dragged fast across concrete and steel
    s = fx(src("tower_loose_metal", 0), "tempo", 1.5, "highpass", 900, "pitch", -150 + r.randint(-80, 80))
    return mix((s, 0, 0), (fx(s, "pitch", 200), -6, 0.35), (fx(src("step_walk_steel", n), "lowpass", 1200), -6, 0.15))


def imitation_decoy(r, n):
    # the creature's copy of the decoy: the same tick, but the third gap is wrong
    tk = fx(src("decoy_tick", n), "pitch", -40)
    gaps = [0.12, 0.12, 0.21, 0.12]
    parts = []
    for i, g in enumerate(gaps):
        parts += [fx(tk, "pitch", r.randint(-30, 30)), silence(g)]
    return cat(*parts, tk)


def lift_crank(r, n):
    # the foundry lift's crank: a ratchet of lever clicks, slowing as the weight rises
    clicks = []
    for i in range(6):
        c = fx(src("secret_lever", i + n), "trim", 0, 0.16, "fade", "l", "0", "0.16", "0.04", "pitch", -200 + r.randint(-60, 60))
        clicks += [c, silence(0.1 + i * 0.03)]
    chain = fx(src("tower_rope", n), "tempo", 0.6, "lowpass", 1500)
    return mix((cat(*clicks), 0, 0), (chain, -9, 0.1))


def lift_drop(r, n):
    # the lift falling: the gate slam pitched down, with rubble rolling behind it
    slam = fx(src("gate_drop", n), "pitch", -300)
    tail = fx(src("cave_collapse", n), "lowpass", 800, "trim", 0.2, 1.3)
    return mix((slam, 0, 0), (tail, -6, 0.15))


def relay_surge(r, n):
    # an overloaded relay: the breaker slam, a rising mains hum, and spitting sparks
    hum = fx(tone("1.4", "sine", "50:120", "sine", "100:240"), "gain", -12, "tremolo", 9, 40)
    sparks = fx(src("lantern_sputter", 0), "highpass", 2500, "pitch", 600)
    return mix((src("breaker_on", n), 0, 0), (hum, -4, 0.1), (sparks, -3, 0.5), (fx(sparks, "reverse"), -6, 0.9))


def vault_break(r, n):
    # a metal latch shattering: a hard metallic hit, splinters, loose metal falling
    hit = fx(src("stone_impact", n), "pitch", 500, "highpass", 600)
    return mix((src("gate_drop", n + 1), -3, 0), (hit, 0, 0.01), (src("wedge_break", 0), -4, 0.03),
               (src("tower_loose_metal", 0), -6, 0.25))


def monster_breath(r, n):
    # a slower, deeper breath while hunting
    return fx(src("monster_ambush_breath", n), "pitch", -180 - r.randint(0, 80), "tempo", 0.88)


def monster_step_water(r, n):
    # a creature wading: the splash pitched down, under a heavy footfall
    return mix((fx(src("step_water", n), "pitch", -450), 0, 0), (fx(src("hunter_step", n), "lowpass", 500), -5, 0))


RECIPES = [
    ("claw_scratch", "effect", "Creature claws scraping a hiding place", 2, claw_scratch),
    ("false_latch", "effect", "Habit-trap tell: a door latch that catches twice", 2, false_latch),
    ("hunter_alert", "creature", "The Hunter hears the explorer: a sharp snort", 2, hunter_alert),
    ("hunter_intercept", "creature", "The Hunter moves off to cut the explorer off", 2, hunter_intercept),
    ("lurker_alert", "creature", "The Lurker hears the explorer: a long wet click", 2, lurker_alert),
    ("lurker_intercept", "creature", "The Lurker moves off to cut the explorer off: a dragging scrape", 2, lurker_intercept),
    ("keeper_step", "steps", "The Keeper walking: rubber boot and the dragged pipe", 4, keeper_step),
    ("keeper_alert", "creature", "The Keeper hears the explorer: respirator hiss and valve click", 2, keeper_alert),
    ("keeper_intercept", "creature", "The Keeper moves off to cut the explorer off: pipe dragged fast", 2, keeper_intercept),
    ("imitation_decoy", "effect", "Habit-trap tell: the creature's imitation of the decoy, with an uneven tick", 2, imitation_decoy),
    ("lift_crank", "effect", "Foundry lift crank ratchet", 2, lift_crank),
    ("lift_drop", "effect", "Foundry lift dropping", 1, lift_drop),
    ("relay_surge", "effect", "Archive relay overload", 2, relay_surge),
    ("vault_break", "effect", "Vault latch broken", 1, vault_break),
    ("monster_breath", "creature", "Creature breathing while it hunts", 3, monster_breath),
    ("monster_step_water", "steps", "Creature wading through water", 3, monster_step_water),
]


def main():
    only = set(sys.argv[1:])
    man_file = OUT / "manifest.json"
    man = json.loads(man_file.read_text()) if man_file.exists() else {"sounds": {}}
    for sid, kind, purpose, count, build in RECIPES:
        if only and sid not in only:
            continue
        shutil.rmtree(OUT / sid, ignore_errors=True)
        files = []
        for n in range(1, count + 1):
            rng = random.Random(f"{sid}:{n}")
            files.append(finish(build(rng, n), sid, n))
        man["sounds"][sid] = {"kind": kind, "purpose": purpose, "files": files,
                              "notes": "Designed from approved recordings with sox (tools/design-sounds.py)."}
        print(f"{sid}: {len(files)} files")
    OUT.mkdir(exist_ok=True)
    man_file.write_text(json.dumps(man, indent=1) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

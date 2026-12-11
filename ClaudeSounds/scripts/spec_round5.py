"""Write spec_round5.json: the 5 sounds still unusable after round 4 (review 2026-12-10).

Generated-only attempts failed twice for these, so most takes are now built from approved takes
(damp steps, the oil bottle pickup, the map and fuse pickups, the stone impacts, the key) with a short
generated part layered on, plus a few new prompts. Approved files used are named in each take's label.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from spec_full import safe  # noqa: E402  (also rewrites spec_full.json, unchanged)

SFX = "TrackType: SFX, "
DRY = "close-miked, dry, dead room, foley"
sounds = []
_seed = [22000]


def seeds(n):
    s = list(range(_seed[0], _seed[0] + n))
    _seed[0] += 50
    return s


def wav(sid, t, v=None):
    return f"wav/{sid}/{sid}_t{t}" + (f"_v{v}" if v else "") + ".wav"


def pitch(st):
    return f"asetrate=44100*{2 ** (st / 12):.5f},aresample=44100"


def part(id, prompts, gen, n=6):
    sounds.append({"id": id, "part": True, "kind": "oneshot", "channels": 1, "gen_seconds": safe(gen),
                   "prompts": [SFX + p for p in prompts], "seeds": seeds(n), "purpose": "component", "length": [0, gen], "lufs": -24})


def sound(id, group, purpose, prompts, names, length, lufs, composes, gen=1.0, n=None, **kw):
    d = {"id": id, "group": group, "purpose": purpose, "kind": "oneshot", "channels": 1, "length": list(length), "lufs": lufs}
    if prompts:
        d.update(prompts=[SFX + p for p in prompts], prompt_names=names, gen_seconds=safe(gen), seeds=seeds(n or 2 * len(prompts)), per_prompt=1)
    d["composes"] = composes
    d["label_takes"] = {c["label"]: c.get("takes", c["count"]) for c in composes}
    d["takes"] = (len(prompts) if prompts else 0) + sum(d["label_takes"].values())
    d.update(kw)
    sounds.append(d)


def comp(name, label, parts, count=1):
    return {"mode": "sequence", "count": count, "name": name, "label": label, "parts": parts}


P = "Player and equipment"

# ---- step_water: approved damp steps + a generated splash, 5 variations per take
part("splash", ["Small Water Splash", "splash, water, puddle, small splash, wet, foley",
                f"a boot stamping into a shallow puddle, one short wet splash, {DRY}"], 1.0, n=12)
damp = [wav("step_walk_damp", 1, v) for v in range(1, 6)]
sounds.append({
    "id": "step_water", "group": P, "purpose": "Wading step in the Flooded Cistern (rounds 1 and 2 did not sound like water)",
    "kind": "oneshot", "channels": 1, "set": True, "variations": 5, "length": [0.2, 0.55], "lufs": -23, "cadence": 0.75,
    "prompts": [SFX + "Footstep In Puddle Splash", SFX + "footstep, puddle, splash, water, wet, boot, single step, foley"],
    "prompt_names": ["title", "tags"], "gen_seconds": 1.0, "seeds": seeds(10),
    "composes": [
        comp("your damp step + splash", "Built from your approved step_walk_damp take 1, with a generated water splash on each step",
             [{"files": damp, "max": 0.3, "gain_db": -2, "role": "approved step_walk_damp t1"},
              {"from": "splash", "at": 0.02, "max": 0.45, "gain_db": -1}], count=5),
        comp("your damp step + louder splash", "Your approved step_walk_damp take 1 under a louder, longer generated splash (deeper water)",
             [{"files": damp, "offset": 2, "max": 0.3, "gain_db": -5, "role": "approved step_walk_damp t1"},
              {"from": "splash", "offset": 5, "at": 0.0, "max": 0.5, "gain_db": 0}], count=5)],
    "takes": 4})

# ---- lantern_refill: approved oil bottle pickup, then a pour
part("glug", ["Liquid Glug Pour Short", "glug, pour, liquid, bottle, gurgle, oil, foley",
              f"a short pour of oil from a small flask, two quick glugs, {DRY}"], 1.0, n=6)
oil, drain = wav("pickup_oil", 4), wav("cistern_drain", 1)
sound("lantern_refill", P, "Use spare oil: flask handling, then a short pour into the lantern",
      ["Pouring Oil From Small Bottle", "pouring, oil, small bottle, pour, trickle, glug, foley"], ["title", "tags"],
      (0.5, 1.4), -25, gen=2.0, composes=[
          comp("your oil bottle + pour", "Your approved pickup_oil take 4 (bottle and slosh), then a generated short pour",
               [{"files": [oil], "max": 0.5, "gain_db": -2, "role": "approved pickup_oil t4"},
                {"from": "glug", "gap": 0.05, "max": 0.7, "gain_db": -2}], count=3),
          comp("your oil bottle + your drain, +5 st", "Your approved pickup_oil take 4, then the start of your approved cistern_drain take 1 pitched up 5 semitones as the pour",
               [{"files": [oil], "max": 0.5, "gain_db": -2, "role": "approved pickup_oil t4"},
                {"files": [drain], "gap": 0.05, "max": 0.6, "gain_db": -6, "filter": pitch(5) + ",afade=t=out:st=0.4:d=0.2", "role": "approved cistern_drain t1 +5 st"}]),
          comp("your oil bottle + your drain, +8 st", "Same, with the drain pitched up 8 semitones (smaller, thinner pour)",
               [{"files": [oil], "max": 0.5, "gain_db": -2, "role": "approved pickup_oil t4"},
                {"files": [drain], "gap": 0.05, "max": 0.6, "gain_db": -7, "filter": pitch(8) + ",afade=t=out:st=0.4:d=0.2", "role": "approved cistern_drain t1 +8 st"}])])

# ---- pickup_generic: soft handling from approved pickups
mp, fuse = wav("pickup_map", 1), wav("pickup_fuse", 3)
sound("pickup_generic", P, "Generic pickup fallback: a soft, neutral handling sound",
      ["Cloth Bag Pick Up", "cloth, fabric, rustle, grab, pouch, handling, short, foley",
       f"a hand grabbing a small cloth bundle, one soft fabric rustle, {DRY}"], ["title", "tags", "description"],
      (0.15, 0.6), -26, composes=[
          comp("your map pickup, softer", "Your approved pickup_map take 1, low-passed so it reads as a soft generic handling sound",
               [{"files": [mp], "max": 0.6, "gain_db": -1, "filter": "lowpass=f=2500", "role": "approved pickup_map t1"}]),
          comp("your fuse click + map rustle", "Your approved pickup_fuse take 3 click with a quiet layer of your pickup_map take 1",
               [{"files": [fuse], "max": 0.3, "gain_db": -1, "role": "approved pickup_fuse t3"},
                {"files": [mp], "at": 0.02, "max": 0.45, "gain_db": -9, "filter": "lowpass=f=3500", "role": "approved pickup_map t1"}]),
          comp("your potion pickup, duller", "Your approved pickup_potion take 4, low-passed and quieter",
               [{"files": [wav("pickup_potion", 4)], "max": 0.5, "gain_db": -3, "filter": "lowpass=f=2000", "role": "approved pickup_potion t4"}])])

# ---- pickup_stones: two of your approved stone impacts knocked together
st = [wav("stone_impact", 3, v) for v in range(1, 6)]
sound("pickup_stones", P, "Pick up stones: a couple of pebbles clacking in a hand",
      ["Rocks Clacking Together", "pebbles in hand, stones clicking, rock clack, handful, small stones, foley",
       f"two small stones knocked together in a hand, a quick clack clack, {DRY}"], ["title", "tags", "description"],
      (0.15, 0.6), -25, composes=[
          comp("two of your stone hits", "Two of your approved stone_impact take 3 variations, 70 ms apart, high-passed so they read as small stones in a hand",
               [{"files": st, "max": 0.25, "gain_db": -2, "filter": "highpass=f=350", "role": "approved stone_impact t3"},
                {"files": st, "offset": 2, "at": 0.07, "max": 0.25, "gain_db": -6, "filter": "highpass=f=350", "role": "approved stone_impact t3"}], count=3)])

# ---- pickup_escape_key: a heavier version of the approved key
key = wav("pickup_key", 2)
sound("pickup_escape_key", P, "Take the escape key: heavier and more important than an ordinary key",
      ["Heavy Iron Key Pick Up", "large key, iron, heavy, metal clank, pick up, stone table, foley",
       f"lifting a heavy old iron key off a stone table, a low metal scrape and a dull clank, {DRY}"], ["title", "tags", "description"],
      (0.2, 0.8), -22, composes=[
          comp(f"your key −{s} st", f"Your approved pickup_key take 2 pitched down {s} semitones, so it sounds bigger and heavier",
               [{"files": [key], "max": 0.7, "gain_db": -1, "filter": pitch(-s), "role": f"approved pickup_key t2 -{s} st"}]) for s in (4, 7)] + [
          comp("your key −5 st + lantern handle", "Your approved pickup_key take 2 down 5 semitones over the metal clink of your lantern_up take 3",
               [{"files": [wav("lantern_up", 3)], "max": 0.4, "gain_db": -8, "role": "approved lantern_up t3"},
                {"files": [key], "at": 0.03, "max": 0.7, "gain_db": -1, "filter": pitch(-5), "role": "approved pickup_key t2 -5 st"}])])

(HERE / "spec_round5.json").write_text(json.dumps({"model": "small-sfx", "steps": 8, "sounds": sounds}, indent=1))
print(len([s for s in sounds if not s.get("part")]), "sounds,", sum(len(s.get("seeds", [])) for s in sounds if s.get("prompts")), "generations")

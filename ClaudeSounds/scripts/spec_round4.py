"""Write spec_round4.json: the 24 sounds the user rejected in the full-set review (2026-12-10), plus a deeper bell.

What failed: liquids, small handling sounds, breaths/voices and big physical events. Two changes:
1. Three prompt styles per sound, two takes each: a Freesound-style title, a tag list and a rewritten
   description. The model was trained on Freesound/AudioSparx metadata, so short titles and tags may fit better.
2. Where an approved take exists, build from it with ffmpeg instead of generating from scratch
   (wake from the approved growls, escape key from the approved key, capture from the approved snarl,
   stalker retreat from the approved creature steps, deeper bell and the escape chime from bell take 1).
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
_seed = [20000]


def seeds(n):
    s = list(range(_seed[0], _seed[0] + n))
    _seed[0] += 50
    return s


def styles(title, tags, desc):
    return [SFX + title, SFX + tags, SFX + desc]


NAMES = ["title", "tags", "description"]


def redo(id, group, purpose, title, tags, desc, gen, length, lufs, kind="oneshot", per=2, extra=None, **kw):
    d = {"id": id, "group": group, "purpose": purpose, "kind": kind, "channels": kw.pop("channels", 1),
         "gen_seconds": safe(gen), "takes": kw.pop("takes", 3 * per), "per_prompt": per, "length": list(length),
         "lufs": lufs, "prompts": styles(title, tags, desc), "prompt_names": NAMES, "seeds": seeds(kw.pop("n", 3 * (per + 1)))}
    d.update(kw)
    if extra:
        d["composes"] = extra
        d["takes"] += sum(c.get("takes", c["count"]) for c in extra)
        d["label_takes"] = {c["label"]: c.get("takes", c["count"]) for c in extra}
    sounds.append(d)
    return d


def part(id, prompts, gen, n=6):
    prompts = [prompts] if isinstance(prompts, str) else prompts
    sounds.append({"id": id, "part": True, "kind": "oneshot", "channels": 1, "gen_seconds": safe(gen),
                   "prompts": [SFX + p for p in prompts], "seeds": seeds(n), "purpose": "component", "length": [0, gen], "lufs": -24})


def wav(sid, t, v=None):
    return f"wav/{sid}/{sid}_t{t}" + (f"_v{v}" if v else "") + ".wav"


P, C, D, A = "Player and equipment", "Creatures and hiding", "Dungeon mechanisms and events", "Ambience and interface"

# ---------------- player and equipment
redo("step_water", P, "Wading step in the Flooded Cistern (round 1 sounded like aluminium foil)",
     "Footsteps Walking In Shallow Water", "footsteps, water, splash, wading, shallow water, wet, puddle, walking, field recording",
     f"boots walking through ankle-deep water, each step a heavy wet splash and slosh, {DRY}",
     gen=7, length=(0.2, 0.45), lufs=-23, kind="steps", variations=5, min_gap=0.45, tail_db=60, fade_out=0.12, cadence=0.75)
redo("lantern_refill", P, "Use spare oil: flask cap, short pour into the lantern",
     "Pouring Liquid Into Small Container", "pouring, liquid, oil, pour, glug, trickle, small bottle, foley",
     f"unscrewing a small metal cap and pouring a little oil from a flask, a short liquid glug and trickle, {DRY}",
     gen=2.0, length=(0.5, 1.2), lufs=-25)
redo("pickup_generic", P, "Generic pickup fallback", "Pick Up Item Foley", "pickup, item, grab, handling, cloth, leather pouch, foley, short",
     f"picking up a small leather pouch from a stone floor, a brief leather and cloth handling sound, {DRY}", gen=1.0, length=(0.15, 0.5), lufs=-26)
redo("pickup_oil", P, "Pick up oil", "Glass Bottle Pick Up With Liquid Slosh", "glass bottle, pick up, liquid, slosh, glass, bottle handling, foley",
     f"picking up a small glass bottle half full of oil, a soft glass tap and a short liquid slosh, {DRY}", gen=1.0, length=(0.15, 0.6), lufs=-25)
redo("pickup_stones", P, "Pick up stones", "Pebbles Grabbed From Ground", "pebbles, stones, gravel, grab, handful, rattle, rocks in hand, foley",
     f"grabbing a few small pebbles from a stone floor, stones briefly rattling together in a hand, {DRY}", gen=1.0, length=(0.15, 0.6), lufs=-25)
redo("pickup_map", P, "Pick up the map", "Paper Handling Short", "paper, parchment, map, rustle, crinkle, fold, paper handling, foley",
     f"picking up an old folded sheet of parchment, a short crisp paper rustle, {DRY}", gen=1.0, length=(0.15, 0.6), lufs=-26)
redo("pickup_potion", P, "Pick up a potion (round 1 sounded like coins)", "Glass Bottle Pick Up", "glass bottle, potion, pick up, glass, liquid, cork, foley",
     f"picking up a small corked glass potion bottle, one soft glass knock and a little liquid swirl, {DRY}", gen=1.0, length=(0.15, 0.6), lufs=-25)
key = wav("pickup_key", 2)
redo("pickup_escape_key", P, "Take the escape key: distinct two-note metal jingle (round 1 sounded like coins)",
     "Old Key Pick Up", "key, iron key, metal, pick up, single key, metallic ring, foley",
     f"picking up a single large old iron key from a stone floor, a short scrape and one metallic ring, {DRY}",
     gen=1.0, length=(0.2, 0.6), lufs=-22, per=1,
     extra=[{"mode": "sequence", "count": 2, "name": "your key, two notes (+5 st)", "label": "Built from your approved pickup_key take 2 and a copy 5 semitones higher, 0.12 s later",
             "parts": [{"files": [key], "max": 0.5, "gain_db": -1, "role": "approved pickup_key t2"},
                       {"files": [key], "at": 0.12, "max": 0.5, "gain_db": -4, "filter": "asetrate=44100*1.3348,aresample=44100", "role": "same key +5 semitones"}]},
            {"mode": "sequence", "count": 1, "name": "your key, two notes (+7 st)", "label": "Built from your approved pickup_key take 2 and a copy 7 semitones higher, 0.14 s later",
             "parts": [{"files": [key], "max": 0.5, "gain_db": -1, "role": "approved pickup_key t2"},
                       {"files": [key], "at": 0.14, "max": 0.5, "gain_db": -4, "filter": "asetrate=44100*1.4983,aresample=44100", "role": "same key +7 semitones"}]}])

part("cork_pop", ["Cork Pop From Bottle", "cork pop, bottle, uncork, pop, cork", f"pulling a cork out of a small glass bottle, one clean pop, {DRY}"], 1.0, n=6)
part("gulp", ["Single Gulp Swallow Drink", "drinking, gulp, swallow, drink, sip, human", f"a person taking one gulp of liquid and swallowing, {DRY}"], 1.0, n=6)
part("tail_speed", ["Sharp Inhale Gasp", "inhale, breath, sharp inhale, gasp, human"], 1.0, n=4)
part("tail_invis", ["Soft Magic Shimmer", "shimmer, magic, sparkle, ethereal, soft whoosh, fade"], 2.0, n=4)
for pid, tail, g in (("potion_speed", "tail_speed", -5), ("potion_invisibility", "tail_invis", -9)):
    sounds.append({"id": pid, "group": P, "purpose": f"Drink a {pid.split('_')[1]} potion: cork pop, gulp, then "
                   + ("a sharp breath in" if "speed" in pid else "a faint shimmer"),
                   "kind": "oneshot", "channels": 1, "takes": 6, "length": [0.45, 1.3], "lufs": -22, "cut_db": [40, 55],
                   "compose": {"mode": "sequence", "count": 8, "name": "cork + gulp + " + tail.split("_")[1],
                               "label": f"Layered: a cork pop, a gulp, then a {'breath in' if 'speed' in pid else 'shimmer'} (three generations joined with ffmpeg)",
                               "parts": [{"from": "cork_pop", "max": 0.3, "gain_db": -3},
                                         {"from": "gulp", "gap": 0.08, "max": 0.45, "gain_db": -2},
                                         {"from": tail, "gap": 0.0, "max": 0.45, "gain_db": g}]}})
redo("stamina_breath", P, "Low stamina: three quiet short breaths", "Heavy Breathing Out Of Breath Male",
     "breathing, breath, panting, tired, out of breath, male, human",
     "a man out of breath after running, three short tired breaths in and out through the mouth, close-miked, dry", gen=3.0, length=(0.9, 2.5), lufs=-29)

# ---------------- creatures
growls = [wav("monster_growl", t, 1) for t in (6, 12, 7, 10)]
redo("monster_wake", C, "Monster wakes: gut growl beginning low, ending in a rasp",
     "Monster Growl Deep", "growl, monster, creature, deep, guttural, beast, horror, snarl",
     "creature growl, horror sound design, deep low-pitched guttural growl with a breathy rasp at the end, close-miked, dry",
     gen=2.0, length=(0.6, 1.3), lufs=-19, per=1,
     extra=[{"mode": "sequence", "count": 4, "name": "cut from your growls", "label": "Cut from your approved growls (t6, t12, t7, t10): first 1.2 s with a slow fade-in so it starts low",
             "parts": [{"files": growls, "max": 1.25, "gain_db": -1, "filter": "afade=t=in:d=0.18:curve=qsin", "role": "approved monster_growl"}]},
            {"mode": "sequence", "count": 2, "name": "your growls, −3 st", "label": "Your approved growls (t6, t12) pitched down 3 semitones and cut to 1.2 s",
             "parts": [{"files": growls[:2], "max": 1.05, "gain_db": -1, "filter": "asetrate=44100*0.8409,aresample=44100,afade=t=in:d=0.2:curve=qsin", "role": "approved monster_growl -3 st"}]}])
sounds[-1]["seeds"] = seeds(6)
sounds.append({"id": "monster_ambush_breath", "group": C, "purpose": "Nearby creature holding an ambush: brief soft breathing",
               "kind": "oneshot", "channels": 1, "gen_seconds": 2.0, "takes": 3, "length": [0.4, 0.95], "lufs": -28,
               "set": True, "variations": 4, "prompt_names": NAMES, "seeds": seeds(18),
               "prompts": styles("Monster Breathing Slow Low", "breathing, monster, creature, breath, snort, low, beast, animal",
                                 "a large animal breathing slowly in the dark, deep low snorting breaths, close-miked, dry"),
               "cadence": 1.4})
lurk = [wav("lurker_step", 1, v) for v in range(1, 6)]
hunt = [wav("hunter_step", 1, v) for v in range(1, 6)]
redo("stalker_retreat", C, "Stalker backs away: one backward scrape and a fading step (round 1 sounded like opening something)",
     "Creature Footsteps Walking Away", "creature, footsteps, walking away, scrape, retreat, monster, stone",
     "a heavy creature dragging one foot backwards on stone, then a single quieter footstep, then silence, close-miked, dry",
     gen=2.0, length=(0.3, 0.9), lufs=-25, per=1,
     extra=[{"mode": "sequence", "count": 4, "name": "your creature steps", "label": "Built from your approved steps: a lurker drag (lurker_step t1), then a quieter, duller hunter step (hunter_step t1)",
             "parts": [{"files": lurk, "max": 0.4, "gain_db": -1, "role": "approved lurker_step t1"},
                       {"files": hunt, "offset": 2, "gap": 0.12, "max": 0.3, "gain_db": -9, "filter": "lowpass=f=1800", "role": "approved hunter_step t1, quieter"}]}])
part("whoosh", ["Fast Whoosh Swing", "whoosh, swing, swoosh, fast, air, movement", f"a fast heavy swing through the air, one short whoosh, {DRY}"], 1.0, n=6)
part("body_hit", ["Body Hit Punch Heavy", "body hit, punch, impact, thud, body fall, heavy, fight", f"a heavy body slam into a person, one dull close thud, {DRY}"], 1.0, n=6)
snarl = wav("monster_spotted", 1)
redo("capture", C, "Caught: lunge, close impact, fast tail into silence",
     "Monster Attack Lunge", "monster attack, lunge, bite, snarl, impact, creature, horror",
     "a monster lunging at the listener, a fast whoosh into a heavy close impact and a short snarl, horror sound design, close-miked, dry",
     gen=1.0, length=(0.35, 0.9), lufs=-16, per=1, n=6,
     extra=[{"mode": "sequence", "count": 4, "name": "whoosh + hit + your snarl", "label": "Layered: a generated whoosh and body hit, with your approved monster_spotted take 1 snarl",
             "parts": [{"from": "whoosh", "max": 0.25, "gain_db": -6},
                       {"from": "body_hit", "gap": -0.04, "max": 0.3, "gain_db": -1},
                       {"files": [snarl], "at": 0.12, "max": 0.5, "gain_db": -5, "role": "approved monster_spotted t1"}]}])

# ---------------- mechanisms
part("door_latch2", ["Door Latch Lift Metal Click", "door latch, latch, metal click, old door, lift, foley"], 1.0, n=6)
part("door_creak2", ["Old Wooden Door Creak Open", "door creak, creaking door, old door, hinge, squeak, wooden door, opening slowly"], 3.0, n=6)
part("door_stop", ["Wooden Door Bump Stop", "door, wooden door, bump, knock, stop, thud, soft"], 1.0, n=4)
sounds.append({"id": "door_wood", "group": D, "purpose": "Old heavy wooden door opening (round 2: the layered latch + creak was closest)",
               "kind": "oneshot", "channels": 1, "takes": 6, "length": [0.8, 3.0], "lufs": -22, "per_prompt": 2,
               "composes": [
                   {"mode": "sequence", "count": 3, "name": "latch + creak (new seeds)", "label": "Layered: iron latch clack, then a hinge creak (new seeds of the round-2 parts)",
                    "parts": [{"from": "door_latch", "offset": 3, "max": 0.35, "gain_db": -3}, {"from": "door_creak", "offset": 3, "gap": 0.04, "max": 2.0, "gain_db": -1}]},
                   {"mode": "sequence", "count": 3, "name": "latch + slow creak", "label": "Layered: latch, then a slower creak from Freesound-style prompts",
                    "parts": [{"from": "door_latch2", "max": 0.35, "gain_db": -3}, {"from": "door_creak2", "gap": 0.05, "max": 2.4, "gain_db": -1}]},
                   {"mode": "sequence", "count": 3, "name": "latch + creak + stop", "label": "Layered: latch, creak, and the door bumping to a stop",
                    "parts": [{"from": "door_latch2", "offset": 3, "max": 0.35, "gain_db": -3}, {"from": "door_creak2", "offset": 3, "gap": 0.05, "max": 2.0, "gain_db": -1},
                              {"from": "door_stop", "gap": -0.1, "max": 0.4, "gain_db": -6}]}]})
redo("gate_drop", D, "Trap gate drops: descending rattle and a dense bar impact", "Iron Gate Slam Down",
     "gate, metal gate, slam, iron bars, crash, chain rattle, prison door, heavy",
     "a heavy iron gate slamming down, metal bars crashing onto a stone floor with a rattling chain, close-miked, dry", gen=2.0, length=(0.5, 1.2), lufs=-18)
redo("cave_collapse", D, "Cave ceiling drops debris (round 1 sounded like cardboard)", "Rockfall Rocks Falling Debris",
     "rockfall, rocks, falling, debris, rubble, collapse, stones, boulders, heavy impact",
     "large rocks and boulders crashing down onto a stone floor, heavy rockfall with rubble and gravel, close-miked, dry", gen=2.0, length=(0.6, 1.6), lufs=-16)
redo("shutter_raise", D, "Powered steel shutter opens (~1.15 s)", "Roller Shutter Door Opening",
     "roller shutter, garage door, metal door, electric motor, opening, rattle, industrial",
     "an electric roller shutter door opening, motor hum and metal slats rattling as they roll up, ending with a clunk, close-miked, dry",
     gen=2.0, length=(0.9, 1.5), lufs=-19)
redo("pump_start", D, "Cistern pump starts (round 1 take 3 was closest)", "Old Electric Motor Start Up",
     "motor, start up, pump, electric motor, machine, industrial, engine start, whir",
     "an old electric motor starting up, a clunk and the motor whirring up to speed with a rattle, industrial, close-miked, dry",
     gen=2.0, length=(0.6, 1.6), lufs=-20)
redo("sluice_open", D, "Wet gate release as the passage opens", "Water Gate Opening Rush",
     "water, rush, gush, sluice, valve, flow, splash, gate release",
     "a heavy metal valve opening and water suddenly rushing through a pipe, close-miked, dry", gen=2.0, length=(0.5, 1.4), lufs=-21)
redo("tower_loose_metal", D, "False alarm: loose metal that sounds like a step", "Metal Object Dropped On Wooden Floor",
     "metal, clank, drop, rattle, impact, metal plate, wooden floor, foley",
     f"a loose metal plate dropped on a wooden floor, a single clank and a short rattle, {DRY}", gen=1.0, length=(0.25, 0.75), lufs=-21)
bell = wav("tower_bell", 1)
sounds.append({"id": "tower_bell_deeper", "group": D, "purpose": "Your approved tower_bell take 1, pitched lower ('should be a little bit deeper')",
               "kind": "oneshot", "channels": 1, "takes": 3, "length": [3.0, 8.0], "lufs": -16, "fade_out": 1.5, "cut_db": [40, 62],
               "composes": [{"mode": "sequence", "count": 1, "name": f"−{st} semitones", "label": f"Your approved tower_bell take 1 pitched down {st} semitones (also rings longer)",
                             "parts": [{"files": [bell], "max": 8.0, "gain_db": -1, "filter": f"asetrate=44100*{2 ** (-st / 12):.5f},aresample=44100", "role": "approved tower_bell t1"}]}
                            for st in (2, 3, 5)]})

# ---------------- ambience and interface
redo("ambience_cistern", A, "Cistern bed: still water and drips (round 1 sounded like someone peeing)", "Cave Water Drips Ambience",
     "ambience, cave, water drops, dripping, drips, underground, cistern, quiet, room tone",
     "ambience, an underground stone reservoir, slow single water drips falling into a still pool, quiet low room tone, no running water, no music, no voices",
     gen=38, length=(0, 0), lufs=-32, kind="loop", channels=2, loop_seconds=30, crossfade=3, per=2, n=9)
redo("escape_success", A, "Exit reached: quiet resolved tone", "Soft Chime Bell Ding", "chime, bell, ding, soft, gentle, single tone, resolve",
     "a single soft low bell chime with a long gentle decay, calm and resolved", gen=2.0, length=(0.3, 1.0), lufs=-22, per=1,
     extra=[{"mode": "sequence", "count": 1, "name": f"your bell +{st} st", "label": f"Your approved tower_bell take 1 pitched up {st} semitones and cut short",
             "parts": [{"files": [bell], "max": 1.0, "gain_db": -1, "filter": f"asetrate=44100*{2 ** (st / 12):.5f},aresample=44100", "role": "approved tower_bell t1"}]}
            for st in (7, 12)])

(HERE / "spec_round4.json").write_text(json.dumps({"model": "small-sfx", "steps": 8, "sounds": sounds}, indent=1))
real = [s for s in sounds if not s.get("part")]
print(len(real), "sounds,", sum(len(s.get("seeds", [])) for s in sounds if s.get("prompts")), "generations")

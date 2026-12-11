"""Write spec_full.json: every sound in SOUND_CHECKLIST.md that isn't approved yet, plus the door redo.

Direction from the test-set review (2026-12-10):
- footsteps: short, tight, dry cuts like step_walk_stone take 3 (take 2 with long tails was rejected)
- pickups: the "brief bright jingle with a quick decay" wording of pickup_key take 2
- creatures: the "horror sound design, deep low-pitched guttural" wording of growl take 6/12
- ambience: the three dungeon loops joined (and layered) into ambience_cellar
- door: none of round 1 sounded like a door, so three new approaches
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRY = "close-miked, dry, dead room, foley"
SFX = "TrackType: SFX, "
sounds = []
_seed = [6000]


def safe(d):
    """Stable Audio 3 Small-SFX decodes garbage (16-34x over full scale) at many lengths, e.g. 0.5, 0.8,
    1.1, 1.2, 1.5, 1.6, 1.8, 2.2 s, while 1.0, 1.4, 2.0, 3.0, 4.0 s and 6 s or more came out clean in a
    grid test (2026-12-10). Generate at the next clean length and cut afterwards."""
    for ok in (1.0, 1.4, 2.0, 3.0, 4.0):
        if d <= ok:
            return ok
    return max(d, 6.0) if d < 6 else d


def seeds(n):
    s = list(range(_seed[0], _seed[0] + n))
    _seed[0] += 50
    return s


def add(id, group, purpose, prompts, kind="oneshot", gen=1.0, length=(0.1, 1.0), lufs=-24, n=5, **kw):
    if isinstance(prompts, str):
        prompts = [prompts]
    prompts = [SFX + p for p in prompts]
    d = {"id": id, "group": group, "purpose": purpose, "kind": kind, "channels": kw.pop("channels", 1),
         "gen_seconds": safe(gen), "takes": kw.pop("takes", 3), "length": list(length), "lufs": lufs,
         "prompts": prompts, "seeds": seeds(kw.pop("seeds", n))}
    d.update(kw)
    sounds.append(d)
    return d


def steps(id, group, purpose, prompt, lufs, length=(0.1, 0.25), gen=7, **kw):
    return add(id, group, purpose, prompt, kind="steps", gen=gen, length=length, lufs=lufs,
               variations=5, n=6, **kw)


def loop(id, group, purpose, prompt, loop_seconds=30, crossfade=3, lufs=-32, channels=2, n=4, **kw):
    return add(id, group, purpose, prompt, kind="loop", gen=loop_seconds + crossfade + 5, lufs=lufs,
               channels=channels, loop_seconds=loop_seconds, crossfade=crossfade, n=n, length=[0, 0], **kw)


def part(id, prompt, gen=1.0, n=5):
    sounds.append({"id": id, "part": True, "kind": "oneshot", "channels": 1, "gen_seconds": safe(gen),
                   "prompts": [SFX + prompt], "seeds": seeds(n), "purpose": "component", "length": [0, gen], "lufs": -24})


P = "Player and equipment"
C = "Creatures and hiding"
D = "Dungeon mechanisms and events"
A = "Ambience and interface"

# ---- footsteps: walk / sprint / sneak on stone, damp stone and steel walkway, plus wading
SURF = {
    "stone": "a dry stone flagstone floor",
    "damp": "a wet damp stone floor with thin puddles",
    "steel": "a steel grating catwalk in an old power plant",
}
for key, floor in SURF.items():
    if key != "stone":
        steps(f"step_walk_{key}", P, f"Regular step on {key} ({'checklist: step_walk_stone, damp/steel set'})",
              f"footsteps, a man slowly walking in heavy leather boots on {floor}, short firm heel strikes"
              f"{', a slight wet slap' if key == 'damp' else ', a short metallic clank' if key == 'steel' else ''}, {DRY}",
              lufs=-27, length=(0.1, 0.25))
    steps(f"step_sprint_{key}", P, f"Sprint step on {key} (checklist: step_sprint_stone)",
          f"footsteps, a man running fast in heavy leather boots on {floor}, hard heavy heel impacts with gear and clothing movement, {DRY}",
          lufs=-24, length=(0.1, 0.25), gen=6, min_gap=0.2)
    steps(f"step_sneak_{key}", P, f"Sneak step on {key} (checklist: step_sneak_stone)",
          f"footsteps, a person sneaking very slowly and softly on {floor}, gentle toe placement with a little sand grit, quiet, {DRY}",
          lufs=-33, length=(0.1, 0.25), gen=8, min_gap=0.4, onset_floor=28)
steps("step_water", P, "Wading step in the Flooded Cistern",
      f"footsteps, a man wading slowly through shallow ankle-deep water, each step a clear splash with a short trickle, {DRY}",
      lufs=-23, length=(0.2, 0.45), gen=7, min_gap=0.45, tail_db=60, fade_out=0.12)

add("climb_ladder", P, "Climbing the ladder between floors (~0.9 s)",
    f"climbing a loose rusty iron ladder, boots and hands on metal rungs, three or four rattling rung clanks, {DRY}",
    gen=1.5, length=(0.6, 1.1), lufs=-24)
add("climb_tower", P, "Climbing the spiral stone stairs of the Bell Tower (~1.35 s)",
    f"boots climbing spiral stone stairs, four quick scraping footsteps going up, {DRY}", gen=2.0, length=(0.9, 1.6), lufs=-25)
add("lantern_on", P, "Switch the lantern on",
    f"an old oil lantern being lit, a small metal click and a soft whoosh as the flame catches, {DRY}", gen=1.0, length=(0.1, 0.6), lufs=-26)
add("lantern_off", P, "Switch the lantern off",
    f"an oil lantern being turned off, a small metal click and the flame snuffed with a soft puff, {DRY}", gen=1.0, length=(0.1, 0.5), lufs=-27)
add("lantern_sputter", P, "Low oil: soft, infrequent sputter",
    f"a small oil lamp flame sputtering and flickering softly as it runs out of oil, {DRY}", gen=1.0, length=(0.15, 0.6), lufs=-31)
add("lantern_down", P, "Set the lantern down (L)",
    f"setting a metal and glass oil lantern down on a stone floor, a small glass and metal clink with a little weight, {DRY}", gen=0.8, length=(0.15, 0.4), lufs=-25)
add("lantern_up", P, "Pick the lantern back up (L)",
    f"picking up a metal oil lantern from a stone floor by its wire handle, a brief metallic handle rattle, {DRY}", gen=0.8, length=(0.15, 0.4), lufs=-26)
add("lantern_refill", P, "Use spare oil (K)",
    f"unscrewing a small metal flask cap and pouring a little oil into a lantern, short liquid pour, {DRY}", gen=1.5, length=(0.5, 1.1), lufs=-25)
add("stone_throw", P, "Release a thrown stone",
    f"a quick arm throw, a cloth sleeve swish as a person tosses a small stone, quiet, {DRY}", gen=0.6, length=(0.1, 0.4), lufs=-31)
add("stone_impact", P, "Thrown stone lands (spatialized at the landing tile)",
    [f"a small stone landing on a stone floor, a sharp click and one or two small bounces, {DRY}",
     f"a pebble thrown onto flagstones, a hard click then a short rattle as it skitters, {DRY}",
     f"a small rock dropped on a stone floor, a crisp impact and a light ricochet, {DRY}"],
    gen=1.0, length=(0.2, 0.65), lufs=-22, set=True, variations=5, seeds=18,
    prompt_names=["click and bounces", "click and skitter", "impact and ricochet"])
add("decoy_start", P, "Wind-up decoy released",
    f"winding up a small clockwork toy with a metal key, a quick ratchet, {DRY}", gen=1.0, length=(0.3, 0.9), lufs=-26)
steps("decoy_tick", P, "Decoy ticking, cut as single one-shots so the game keeps its timing",
      f"a small clockwork mechanism ticking steadily, crisp dry mechanical ticks, {DRY}",
      lufs=-26, length=(0.03, 0.12), gen=4, min_gap=0.12, onset_floor=18, fade_out=0.02, highpass=80)
add("decoy_stop", P, "Decoy winds down",
    f"a clockwork toy winding down, the ticking slows and stops with a final click, {DRY}", gen=2.0, length=(0.4, 1.5), lufs=-26)
add("wedge_place", P, "Wedge an open doorway",
    f"a small wooden wedge tapped into a door gap, one short wooden knock, {DRY}", gen=0.6, length=(0.15, 0.5), lufs=-24)
add("wedge_break", P, "A creature forces through a wedged door",
    f"a wooden wedge splitting and cracking loudly as a heavy door is forced open, then a dull thud, {DRY}", gen=1.0, length=(0.25, 0.8), lufs=-19)

PICK = "picked up by hand, brief, quick decay, " + DRY
add("pickup_generic", P, "Generic pickup fallback", f"a small object picked up from a stone floor, a brief soft handling sound, {PICK}", length=(0.15, 0.45), lufs=-26)
add("pickup_oil", P, "Pick up oil", f"a small glass flask of oil {PICK.replace('brief', 'one brief glass clink with a little liquid slosh,')}", length=(0.15, 0.45))
add("pickup_stones", P, "Pick up stones", f"a handful of small stones scooped up, stones briefly shifting and clicking together, {PICK}", length=(0.15, 0.45))
add("pickup_map", P, "Pick up the map", f"an old folded paper map picked up, a crisp short paper rustle, {PICK}", length=(0.15, 0.45))
add("pickup_fuse", P, "Pick up the fuse", f"a ceramic electrical fuse {PICK.replace('brief', 'one small hard ceramic click,')}", length=(0.15, 0.45))
add("pickup_potion", P, "Pick up a potion", f"a small glass vial {PICK.replace('brief', 'one brief bright glass clink with a tiny liquid slosh,')}", length=(0.15, 0.45))
add("pickup_escape_key", P, "Take the escape key (the wake growl follows)",
    f"a heavy old iron key {PICK.replace('brief', 'one clear two-note metallic jingle,')}", length=(0.2, 0.5), lufs=-22)

part("potion_drink", f"pulling a cork from a small glass bottle with a pop, then one gulp swallow, {DRY}", gen=1.4)
part("potion_tail_speed", f"a sharp quick rising inhale breath, energized, close-miked, dry", gen=0.8)
part("potion_tail_invis", "a faint airy shimmering whoosh fading out, soft and diffuse, sound effect", gen=1.2)
for pid, tail, gain in (("potion_speed", "potion_tail_speed", -4), ("potion_invisibility", "potion_tail_invis", -8)):
    sounds.append({"id": pid, "group": P, "purpose": f"Drink a {pid.split('_')[1]} potion: cork pop and swallow, then "
                   + ("a rising breath" if "speed" in pid else "a faint diffuse shimmer"),
                   "kind": "oneshot", "channels": 1, "takes": 3, "length": [0.45, 1.2], "lufs": -22, "cut_db": [40, 55],
                   "compose": {"mode": "sequence", "count": 5, "name": "cork + swallow + tail",
                               "label": f"Layered: cork pop and swallow, then {'rising breath' if 'speed' in pid else 'shimmer'} (separate generations joined with ffmpeg)",
                               "parts": [{"from": "potion_drink", "max": 0.8, "gain_db": -1},
                                         {"from": tail, "gap": -0.05, "max": 0.5, "gain_db": gain}]}})
add("stamina_breath", P, "Low stamina: three quiet short breaths",
    "a tired person taking three quiet short breaths after running, close-miked, dry, no heartbeat", gen=2.5, length=(0.9, 2.5), lufs=-29)

# ---- creatures (designed-creature direction)
CRE = "horror creature sound design, close-miked, dry"
steps("hunter_step", C, "Hunter footstep (fast, hard, dry claw scrape)",
      f"footsteps of a fast heavy clawed creature running on a stone floor, hard footfalls with a dry claw scrape, {CRE}",
      lufs=-24, length=(0.12, 0.3), gen=6, min_gap=0.18)
steps("lurker_step", C, "Lurker footstep (slow, weighty, damp drag)",
      f"slow heavy footsteps of a large wet creature on stone, weighty impacts with a damp dragging scrape after each step, {CRE}",
      lufs=-24, length=(0.18, 0.4), gen=9, min_gap=0.5, tail_db=40, fade_out=0.12)
part("ceiling_rattle", f"a little dust and grit rattling down from old wooden floorboards above, a brief tiny debris trickle, {DRY}", gen=1.0, n=8)
sounds.append({"id": "monster_step_above", "group": C, "purpose": "Creature walking on the floor above (Bell Tower): muffled step with a short ceiling rattle",
               "kind": "derived", "from": "hunter_step", "channels": 1, "takes": 3, "length": [0.1, 0.6], "lufs": -30,
               "filter": "lowpass=f=1500,highpass=f=70", "layer": "ceiling_rattle", "layer_gain_db": -10, "layer_seconds": 0.35, "layer_delay": 0.03})
sounds.append({"id": "monster_step_below", "group": C, "purpose": "Creature walking on the floor below: softer, filtered impact",
               "kind": "derived", "from": "hunter_step", "channels": 1, "takes": 3, "length": [0.1, 0.4], "lufs": -32,
               "filter": "lowpass=f=420,lowpass=f=420,highpass=f=40"})
add("monster_wake", C, "Monster wakes: gut growl beginning low, ending in a rasp",
    [f"creature growl, deep low-pitched guttural growl that rises and ends in a harsh breathy rasp, {CRE}",
     f"monster awakening, a slow deep gut growl starting very low and ending in a rasping exhale, {CRE}"],
    gen=1.4, length=(0.6, 1.3), lufs=-19, n=6, pitch_variants=[0, -4], prompt_names=["rising to rasp", "slow gut growl"])
add("monster_ambush_breath", C, "Nearby creature holding an ambush: brief soft breathing",
    [f"a large creature breathing slowly and softly through its nose while lying in wait, low wet breath, {CRE}",
     f"a big beast's quiet slow exhale and inhale, low and husky, {CRE}",
     f"a hidden monster breathing softly, one slow raspy breath in and out, {CRE}"],
    gen=1.2, length=(0.4, 0.9), lufs=-28, set=True, variations=4, seeds=15, prompt_names=["nose breath", "husky", "raspy"])
add("stalker_retreat", C, "Stalker backs away out of view",
    f"a creature taking one slow backward scrape on stone and a single fading footstep, then silence, {CRE}", gen=1.0, length=(0.3, 0.7), lufs=-25)
add("monster_spotted", C, "Monster gets a clear sighting (distinct from the wake growl)",
    f"creature alert snarl, a sharp short inhale into a brief aggressive snarl, {CRE}", gen=0.8, length=(0.3, 0.7), lufs=-19)
add("hide_enter", C, "Enter a hiding spot", f"a person quickly squeezing into a metal locker, clothing rustle, a soft latch click and one body shift, {DRY}",
    gen=1.0, length=(0.3, 0.7), lufs=-26)
add("hide_exit", C, "Leave a hiding spot", f"a person pushing open a metal locker door and stepping out, a soft latch and clothing rustle, {DRY}",
    gen=1.0, length=(0.3, 0.7), lufs=-26)
add("locker_check", C, "Creature checks the locker", f"a metal locker handle yanked hard once or twice, rattling thin sheet-metal door, {DRY}",
    gen=1.0, length=(0.3, 0.8), lufs=-20)
add("capture", C, "Caught: lunge, close impact, fast tail into silence",
    f"a monster lunging and slamming into a person, a fast whoosh, a heavy close body impact and a short snarl, {CRE}", gen=1.0, length=(0.35, 0.85), lufs=-16)

# ---- mechanisms
part("door_latch", f"an old iron door latch being lifted, a single metallic clack, {DRY}", gen=0.6)
part("door_creak", f"a heavy wooden door hinge creaking slowly, a long low squeaky creak, {DRY}", gen=2.0)
add("door_wood", D, "Old heavy wooden door opening (redo: round 1 didn't sound like a door)",
    [f"door creak, an old wooden door slowly creaking open on rusty hinges, a long squeaky hinge creak, {DRY}",
     f"an old wooden door opening, the latch clicks and the hinges squeal as the heavy door swings open, {DRY}"],
    gen=2.5, length=(0.8, 2.6), lufs=-22, takes=6, per_prompt=2, n=6, prompt_names=["hinge creak", "latch and squeal"],
    compose={"mode": "sequence", "count": 3, "name": "latch + creak (layered)",
             "label": "Layered: iron latch clack, then a separate hinge creak (two generations joined with ffmpeg)",
             "parts": [{"from": "door_latch", "max": 0.35, "gain_db": -3}, {"from": "door_creak", "gap": 0.04, "max": 2.0, "gain_db": -1}]})
add("bronze_unlock", D, "Unlock the bronze shortcut door",
    f"a heavy key turning in an old lock, a bolt sliding back with a clunk, then a short low door hinge groan, {DRY}", gen=1.5, length=(0.6, 1.2), lufs=-22)
add("secret_lever", D, "Pull the cave lever", f"pulling a heavy old iron lever, one dry iron clunk, {DRY}", gen=0.6, length=(0.12, 0.45), lufs=-20)
add("secret_passage", D, "Secret stone passage slides open", f"a heavy stone slab sliding open over gritty stone, a grinding scrape, {DRY}",
    gen=1.5, length=(0.7, 1.4), lufs=-20)
add("gate_drop", D, "Trap gate drops", f"a heavy iron portcullis gate dropping fast, a descending chain rattle and a dense metal bar impact on stone, {DRY}",
    gen=1.2, length=(0.5, 1.1), lufs=-18)
add("draft_snuff", D, "A draft blows the lantern out", "a short gust of cold air that blows out a candle flame with a soft snuff, then quiet, close-miked, dry",
    gen=0.8, length=(0.3, 0.7), lufs=-26)
add("cave_collapse", D, "Cave ceiling drops debris",
    "cave ceiling collapse, a sharp rock crack, several heavy stones falling and a trailing scatter of gravel, close-miked, dry", gen=1.6, length=(0.6, 1.5), lufs=-16)
add("breaker_on", D, "Service Wing power goes on",
    "throwing a large old electrical breaker switch in a power plant, a firm clack, a single electrical bang, then a short buzz settling down, close-miked, dry",
    gen=1.0, length=(0.4, 0.8), lufs=-18)
add("camera_on", D, "Security terminal on", "an old security monitor switching on, a quiet relay click and a short analog CRT tick, close-miked, dry",
    gen=0.5, length=(0.08, 0.35), lufs=-28)
add("camera_switch", D, "Cycle the camera feed", "a quiet mechanical relay click switching channels on an old analog monitor, close-miked, dry",
    gen=0.5, length=(0.08, 0.3), lufs=-28)
add("camera_off", D, "Security terminal off", "an old CRT monitor switching off, a relay click and a short fading electrical tick, close-miked, dry",
    gen=0.5, length=(0.08, 0.35), lufs=-28)
add("shutter_raise", D, "Powered steel shutter opens (~1.15 s)",
    "a steel roller shutter door rising, an electric motor whirring and rollers rattling, ending with a stop clank, industrial, close-miked, dry",
    gen=1.4, length=(0.9, 1.4), lufs=-19)
add("pump_start", D, "Cistern pump starts", "an old electric water pump starting up, a rattling starter and the motor spinning up, industrial, close-miked, dry",
    gen=1.5, length=(0.6, 1.5), lufs=-20)
loop("pump_draining", D, "Pump running during the 6 s drain (mono, loopable); motor in front of the water",
     "an old electric water pump running steadily, a low rhythmic pumping motor with a little water flow behind it, industrial, close-miked, dry",
     loop_seconds=6, crossfade=1, lufs=-22, channels=1)
add("pump_stop", D, "Pump winds down", "an old electric water pump motor winding down and stopping with a clunk, industrial, close-miked, dry",
    gen=2.0, length=(0.8, 2.0), lufs=-21)
add("cistern_drain", D, "Water level lowers", "water draining from a large stone basin, gurgling and receding water, close-miked, dry",
    gen=3.0, length=(1.5, 3.0), lufs=-24)
add("sluice_open", D, "Passage becomes usable: wet gate release", f"a heavy wet wooden sluice gate releasing, a wet clunk and a short rush of water, {DRY}",
    gen=1.2, length=(0.5, 1.2), lufs=-21)
add("tower_bell", D, "Bell rope pulled: deep bronze strike with a natural 3-6 s decay",
    "a single strike of a large deep bronze church bell, rich upper harmonics, long natural ringing decay, close-miked, dry",
    gen=6.0, length=(3.0, 6.0), lufs=-16, fade_out=1.2, cut_db=[40, 62])
add("tower_rope", D, "Bell rope strain just before the strike", f"a thick bell rope pulled hard, dry rope strain and a wooden pulley creak, {DRY}",
    gen=0.6, length=(0.15, 0.4), lufs=-24)
add("tower_loose_metal", D, "False alarm: loose metal sounds like a step",
    f"a loose piece of metal clattering on a wooden floor, one step-like thud with a light metallic ring and a second small shift, {DRY}",
    gen=1.0, length=(0.25, 0.7), lufs=-21)

# ---- ambience and interface
AMB = "no music, no voices"
cellar_src = [f"work/gen/ambience_dungeon/ambience_dungeon_c{c}_s{s}.wav" for c, s in ((1, 5101), (3, 5103), (4, 5104))]
sounds.append({"id": "ambience_cellar", "group": A, "purpose": "Cellar bed built from the three approved dungeon loops (joined end to end, or layered)",
               "kind": "loop", "channels": 2, "takes": 2, "lufs": -32, "loop_seconds": 30, "crossfade": 3, "length": [0, 0],
               "composes": [
                   {"mode": "xfade", "count": 1, "crossfade": 3, "name": "joined (90 s)",
                    "label": "Joined: the three approved dungeon loops in sequence with 3 s crossfades (90 s loop)",
                    "parts": [{"file": f, "start": 2, "end": 37} for f in cellar_src],
                    "meta": {"loop_seconds": 93, "loop_start": 0}},
                   {"mode": "layer", "count": 1, "name": "layered (30 s)",
                    "label": "Layered: the three approved dungeon loops played on top of each other (30 s loop)",
                    "parts": [{"file": f, "start": 2, "end": 37, "lufs_offset": 0} for f in cellar_src],
                    "meta": {"loop_seconds": 30, "loop_start": 1}}]})
loop("ambience_cave", A, "Cave bed: cave air and distant drips",
     f"ambience, inside a large natural rock cave, cool still air, very low rumble, distant irregular water drips, {AMB}")
loop("ambience_service_off", A, "Service Wing, power off: concrete room tone",
     f"ambience, an empty abandoned concrete room in an old power plant with the power off, very quiet room tone, faint low air movement, {AMB}")
part("hum_bed", "steady low electrical hum of old transformers and fluorescent lights, mains hum with a slight buzz, industrial power plant", gen=38, n=4)
sounds.append({"id": "ambience_service_on", "group": A, "purpose": "Service Wing, power on: the same room tone plus electrical hum",
               "kind": "loop", "channels": 2, "takes": 3, "lufs": -30, "loop_seconds": 30, "crossfade": 3, "length": [0, 0],
               "compose": {"mode": "mix", "count": 4, "name": "room tone + hum",
                           "label": "Layered: ambience_service_off room tone plus a separate electrical hum bed",
                           "parts": [{"from": "ambience_service_off", "lufs_offset": 0}, {"from": "hum_bed", "lufs_offset": -3}]}})
loop("ambience_cistern", A, "Cistern bed: water and drips",
     [f"ambience, a flooded underground stone cistern, slow water gently lapping, frequent water drips into a pool, damp, {AMB}",
      f"ambience, continuous soft water lapping against stone walls in a flooded underground cistern, steady low room tone, water drips, {AMB}"],
     n=8, prompt_names=["lapping and drips", "steady lapping"])
loop("ambience_tower", A, "Tower bed: wind and timber strain",
     f"ambience, inside an old stone bell tower, wind blowing through gaps, occasional creaking of old wooden beams, {AMB}")
loop("menu_loop", A, "Main menu and pause: sparse low drone, no beat",
     "dark ambient drone, sparse low droning texture, slowly evolving, no beat, no melody, horror atmosphere, sound design",
     loop_seconds=40, crossfade=4, lufs=-28)
loop("danger_loop", A, "Creature nearby: low texture that fades in with distance",
     "low ominous tension texture, deep rumbling drone with slow pulsing unease, horror sound design, no beat, no melody",
     loop_seconds=15, crossfade=2, lufs=-30)
loop("lantern_burn", A, "Lantern flame bed (mono, positioned with the lantern)",
     "a small oil lamp flame burning steadily, soft gentle flame crackle and hiss, close-miked, dry",
     loop_seconds=10, crossfade=1.5, lufs=-34, channels=1)
add("ui_select", A, "Menu confirm", "a single short dry mechanical switch click, close-miked, dry", gen=0.4, length=(0.05, 0.2), lufs=-24)
add("ui_error", A, "Rejected selection (different pitch shape from select)", "a short dull low muted wooden thunk, close-miked, dry",
    gen=0.4, length=(0.05, 0.25), lufs=-24)
add("escape_success", A, "Exit reached: quiet resolved tone", "a quiet resolved low bell chime, one soft tone with a gentle decay, calm",
    gen=1.2, length=(0.3, 0.9), lufs=-22)
add("achievement", A, "Achievement awarded: short badge cue", "a short soft metallic badge chime, two quick bright notes, subtle",
    gen=0.8, length=(0.25, 0.8), lufs=-22)

CADENCE = {"step_walk": 0.52, "step_sprint": 0.33, "step_sneak": 0.85, "step_water": 0.75, "hunter_step": 0.3,
           "lurker_step": 0.95, "monster_step": 0.45, "decoy_tick": 0.25, "stone_impact": 0.9, "monster_ambush": 1.4}
for snd in sounds:
    for k, v in CADENCE.items():
        if snd["id"].startswith(k):
            snd["cadence"] = v

(HERE / "spec_full.json").write_text(json.dumps({"model": "small-sfx", "steps": 8, "sounds": sounds}, indent=1))
real = [s for s in sounds if not s.get("part")]
print(len(real), "sounds,", sum(len(s.get("seeds", [])) for s in sounds), "generations,",
      round(sum(len(s.get("seeds", [])) * s.get("gen_seconds", 0) for s in sounds) / 60, 1), "min of audio")

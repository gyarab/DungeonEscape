"""Write spec_round6.json: step_water, the only sound still unusable after round 5 (review 2026-12-10).

Generated splashes failed three times ("aluminium foil"), so most takes now cut real water texture out of the
approved cistern_drain take 1 at its loudest moments and lay it under the approved damp step.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SFX = "TrackType: SFX, "
damp = [f"wav/step_walk_damp/step_walk_damp_t1_v{v}.wav" for v in range(1, 6)]
drain = ["wav/cistern_drain/cistern_drain_t1.wav"]
starts = [0.25, 0.75, 1.2, 1.6, 0.5]
pitch = lambda st: f"asetrate=44100*{2 ** (st / 12):.5f},aresample=44100"


def comp(name, label, water, gain=-3):
    return {"mode": "sequence", "count": 5, "name": name, "label": label,
            "parts": [{"files": damp, "max": 0.3, "gain_db": -2, "role": "approved step_walk_damp t1"}, dict(water, at=0.0, gain_db=gain)]}


sounds = [{
    "id": "step_water", "group": "Player and equipment", "purpose": "Wading step in the Flooded Cistern (rounds 1–3 did not sound like water)",
    "kind": "oneshot", "channels": 1, "set": True, "variations": 5, "length": [0.2, 0.55], "lufs": -23, "cadence": 0.75,
    "prompts": [SFX + "Water Slosh Wading", SFX + "sloshing, wading, water, slosh, legs in water, splash, foley"],
    "prompt_names": ["title", "tags"], "gen_seconds": 1.0, "seeds": list(range(23000, 23010)),
    "composes": [
        comp("your damp step + your drain water", "Your approved step_walk_damp take 1 with a 0.35 s slice of your approved cistern_drain take 1 on each step",
             {"files": drain, "starts": starts, "max": 0.35, "filter": "lowpass=f=6000", "role": "approved cistern_drain t1 slice"}),
        comp("your damp step + your drain water, −4 st", "Same, with the drain slice pitched down 4 semitones (heavier, deeper water)",
             {"files": drain, "starts": starts[2:] + starts[:2], "max": 0.3, "filter": pitch(-4) + ",lowpass=f=5000", "role": "approved cistern_drain t1 slice −4 st"}, gain=-2),
        comp("your damp step + darker splash", "Your approved step_walk_damp take 1 with the round-5 generated splash, pitched down 3 semitones and low-passed to remove the foil-like hiss",
             {"from": "splash", "max": 0.45, "filter": pitch(-3) + ",lowpass=f=3000", "role": "generated splash, darker"}, gain=-2)],
    "takes": 5}]
(HERE / "spec_round6.json").write_text(json.dumps({"model": "small-sfx", "steps": 8, "sounds": sounds}, indent=1))
print("ok")

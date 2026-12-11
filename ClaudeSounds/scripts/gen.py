"""Generate raw candidates with Stable Audio 3 Small-SFX on the CPU.

Usage: python gen.py spec.json [only_sound ...]

Reads the "sounds" list of the spec and writes one raw 44.1 kHz stereo WAV per
(sound, candidate) to ClaudeSounds/work/gen/<id>/<id>_c<n>_s<seed>.wav.
Existing files are skipped, so the script can be re-run after an interruption.
"""
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")  # the GPU belongs to another session

import soundfile as sf  # noqa: E402
import torch  # noqa: E402
from stable_audio_3 import StableAudioModel  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# StableAudioModel.generate ends with result.clamp(-1, 1), which hard-clips loud
# outputs (growls hit full scale for up to a third of their samples). Skip only
# that exact clamp while generating; the float WAV keeps the true peaks and
# process.py sets the level afterwards.
_clamp = torch.Tensor.clamp


def _no_unit_clamp(self, *args, **kwargs):
    if args == (-1, 1) and not kwargs:
        return self
    return _clamp(self, *args, **kwargs)
torch.set_num_threads(max(1, (os.cpu_count() or 4) - 2))


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    only = set(sys.argv[2:])
    jobs = []
    for sound in spec["sounds"]:
        if (only and sound["id"] not in only) or not sound.get("prompts"):
            continue
        for n, seed in enumerate(sound["seeds"], 1):
            prompt = sound["prompts"][(n - 1) % len(sound["prompts"])]
            out = ROOT / "work" / "gen" / sound["id"] / f"{sound['id']}_c{n}_s{seed}.wav"
            if not out.exists():
                jobs.append((sound, n, seed, prompt, out))
    if not jobs:
        print("nothing to do")
        return
    t = time.time()
    model = StableAudioModel.from_pretrained(spec.get("model", "small-sfx"), device="cpu")
    sr = model.model_config.get("sample_rate", 44100)
    print(f"model loaded in {time.time() - t:.1f}s, sample rate {sr}", flush=True)
    torch.Tensor.clamp = _no_unit_clamp
    for sound, n, seed, prompt, out in jobs:
        t = time.time()
        audio = model.generate(prompt=prompt, duration=sound["gen_seconds"], seed=seed,
                               steps=spec.get("steps", 8))
        out.parent.mkdir(parents=True, exist_ok=True)
        data = audio[0].float().cpu().numpy().T
        sf.write(out, data, sr, subtype="FLOAT")
        meta = {"prompt": prompt, "seed": seed, "gen_seconds": sound["gen_seconds"],
                "model": spec.get("model", "small-sfx"), "steps": spec.get("steps", 8),
                "sample_rate": sr, "raw_peak": float(abs(data).max()), "unclamped": True}
        out.with_suffix(".json").write_text(json.dumps(meta, indent=1))
        print(f"{out.name}: {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    main()

"""Transcribe the ASR subset with faster-whisper large-v3-turbo on the GPU (run via run_gpu.sh).

python -m eval.acqpod.asr.transcribe --audio-dir DIR --out-dir DIR --variant {baseline,prompt,hotwords}
    [--episodes qualcomm,spacex,enron,bitcoin]

Writes <out-dir>/<variant>/<episode>.txt and <out-dir>/<variant>/timing.json.
"""
import argparse
import json
import threading
import time
from pathlib import Path

import torch
from faster_whisper import BatchedInferencePipeline, WhisperModel

from eval.acqpod.asr.dataset import ASR_EPISODES
from eval.acqpod.asr.glossary import build_prompt, default_glossary, load_metadata

DATA_ROOT = Path("eval/datasets/acqpod")


class PeakVram:
    """Samples device-wide used GPU memory every 0.2 s (includes the Windows desktop's share)."""

    def __enter__(self):
        self.peak, self._stop = 0, False

        def loop():
            while not self._stop:
                free, total = torch.cuda.mem_get_info()
                self.peak = max(self.peak, total - free)
                time.sleep(0.2)

        self._t = threading.Thread(target=loop, daemon=True)
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop = True
        self._t.join()


def find_audio(audio_dir: Path, name: str) -> Path:
    """<audio-dir>/<name>.mp3, matching the file name case-insensitively (the download is Qualcomm.mp3)."""
    for p in audio_dir.glob("*.mp3"):
        if p.stem.lower() == name.lower():
            return p
    raise FileNotFoundError(f"no {name}.mp3 in {audio_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--variant", choices=["baseline", "prompt", "hotwords"], required=True)
    ap.add_argument("--episodes", default=",".join(ASR_EPISODES))
    args = ap.parse_args()

    episodes = args.episodes.split(",")
    out = args.out_dir / args.variant
    out.mkdir(parents=True, exist_ok=True)

    extra = {}
    if args.variant != "baseline":
        glossary = default_glossary(DATA_ROOT)
        meta = {r["file_name"]: r for r in load_metadata(DATA_ROOT)}
        print(f"glossary: {len(glossary)} terms", flush=True)

    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    pipeline = BatchedInferencePipeline(model=model)

    timing = {}
    for ep in episodes:
        if args.variant != "baseline":
            prompt = build_prompt(meta.get(ep, {"blog_title": ep}), glossary)  # smoke clips: no metadata
            extra = {"initial_prompt" if args.variant == "prompt" else "hotwords": prompt}
            print(f"{ep} {args.variant}: {prompt[:200]}", flush=True)
        with PeakVram() as vram:
            t0 = time.perf_counter()
            segments, info = pipeline.transcribe(str(find_audio(args.audio_dir, ep)), batch_size=16,
                                                 language="en", **extra)
            text = " ".join(s.text.strip() for s in segments)  # the generator does the actual work
            asr_s = time.perf_counter() - t0
        (out / f"{ep}.txt").write_text(text, encoding="utf-8")
        timing[ep] = {"audio_s": round(info.duration, 1), "asr_s": round(asr_s, 1),
                      "rtfx": round(info.duration / asr_s, 1), "peak_vram_mib": vram.peak // 2**20}
        print(ep, json.dumps(timing[ep]), flush=True)

    (out / "timing.json").write_text(json.dumps(timing, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

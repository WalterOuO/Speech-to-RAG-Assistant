"""Transcribe the evaluated episodes with the product ASR (faster-whisper turbo on the GPU).

.\\eval\\docker_eval.ps1 -Gpu eval.acqpod.asr.transcribe --out-dir DIR --variant {baseline,prompt,hotwords}
    [--episodes a,b] [--force] [--audio-dir DIR]

Writes <out-dir>/<variant>/<episode>.txt and merges <out-dir>/<variant>/timing.json
(audio_s, asr_s, rtfx, peak_vram_mib per episode). Episodes that already have a .txt are skipped
unless --force, so an interrupted run resumes where it stopped.
Free the GPU first: `ollama stop qwen3:8b` and `docker compose -p rag-demo stop worker`.
"""
import argparse
import json
import subprocess
import threading
import time
from pathlib import Path

from eval.acqpod.dataset import DATA_ROOT, EPISODES


class PeakVram:
    """Samples device-wide used GPU memory every 0.2 s (includes the Windows desktop's share)."""

    def __enter__(self):
        import torch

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
    """<audio-dir>/<name>.mp3; audio files are named by the lowercase QA file_name."""
    p = audio_dir / f"{name}.mp3"
    if not p.is_file():
        raise FileNotFoundError(f"no {name}.mp3 in {audio_dir}")
    return p


def audio_seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def pending_episodes(out: Path, episodes: list[str], force: bool) -> list[str]:
    """Episodes still to transcribe: all of them with force, else those without a .txt in `out`."""
    return list(episodes) if force else [ep for ep in episodes if not (out / f"{ep}.txt").exists()]


def merge_timing(path: Path, new: dict) -> dict:
    """Update timing.json with `new` episodes, keeping the ones from earlier (interrupted) runs."""
    timing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    timing.update(new)
    path.write_text(json.dumps(timing, indent=2) + "\n", encoding="utf-8")
    return timing


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio-dir", type=Path, default=DATA_ROOT / "audio")
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--variant", choices=["baseline", "prompt", "hotwords"], required=True)
    ap.add_argument("--episodes", default=",".join(EPISODES))
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    from app.tasks.speech_tasks import transcribe
    from eval.acqpod.asr.glossary import build_prompt, default_glossary, load_metadata

    out = args.out_dir / args.variant
    out.mkdir(parents=True, exist_ok=True)
    todo = pending_episodes(out, args.episodes.split(","), args.force)
    print(f"{len(todo)} episodes to transcribe -> {out}", flush=True)

    if args.variant != "baseline":
        glossary = default_glossary(DATA_ROOT)
        meta = {r["file_name"]: r for r in load_metadata(DATA_ROOT)}
        print(f"glossary: {len(glossary)} terms", flush=True)

    for ep in todo:
        opts = {}
        if args.variant != "baseline":
            prompt = build_prompt(meta.get(ep, {"blog_title": ep}), glossary)  # smoke clips: no metadata
            opts = {"initial_prompt" if args.variant == "prompt" else "hotwords": prompt}
            print(f"{ep} {args.variant}: {prompt[:200]}", flush=True)
        audio = find_audio(args.audio_dir, ep)
        duration = audio_seconds(audio)
        with PeakVram() as vram:
            t0 = time.perf_counter()
            text = transcribe(str(audio), **opts)
            asr_s = time.perf_counter() - t0
        (out / f"{ep}.txt").write_text(text, encoding="utf-8")
        row = {"audio_s": round(duration, 1), "asr_s": round(asr_s, 1), "rtfx": round(duration / asr_s, 1),
               "peak_vram_mib": vram.peak // 2**20}
        merge_timing(out / "timing.json", {ep: row})  # after every episode, so a crash loses at most one
        print(ep, json.dumps(row), f"chars={len(text)}", flush=True)


if __name__ == "__main__":
    main()

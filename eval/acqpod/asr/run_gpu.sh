#!/usr/bin/env bash
# Run the ASR transcription CLI inside a throwaway rag-demo-worker container started with --gpus all.
# faster-whisper's ctranslate2 is built against CUDA 12, so it needs the CUDA 12 cuBLAS/cuDNN wheels on
# LD_LIBRARY_PATH (docs/environment-reference.md, "GPU in Docker").
set -euo pipefail
pip install -q faster-whisper==1.2.1 nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*" -r eval/requirements.txt 2>&1 \
  | grep -v -E "notice|WARNING: Running pip as" || true
SP=$(python -c "import site; print(site.getsitepackages()[0])")
export LD_LIBRARY_PATH="$SP/nvidia/cublas/lib:$SP/nvidia/cudnn/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
python -m eval.acqpod.asr.transcribe "$@"

# 04: 產品 ASR 換成 faster-whisper turbo

**What to build:** 產品轉錄改用 faster-whisper large-v3-turbo（cuda、float16、`BatchedInferencePipeline`、batch 16、英文），模型參數都可由設定覆寫，模型延遲載入（web 也會 import 這個模組但沒有 GPU）。`transcribe` 可選擇帶 `initial_prompt` 或 `hotwords`，只有給值時才傳下去，回傳段落 strip 後以空白串接的文字。依賴從 openai-whisper 換成 faster-whisper 和 CUDA 12 cuBLAS/cuDNN 9 wheels，Dockerfile 設好函式庫路徑。

Source plan: Task 2 的 ASR、Settings、requirements、Dockerfile、conftest 部分

**Blocked by:** 03

**Status:** done

image 裡的 torch 是 CUDA 13 版（`nvidia/cu13/lib`），cu12 wheels 裝在 `nvidia/cublas/lib`、`nvidia/cudnn/lib`，不衝突；在一次性 `--gpus all` 容器裡 `ctranslate2.get_cuda_device_count() == 1`。

- [x] 測試改用假的 `faster_whisper` 模組；import 不載入模型
- [x] `get_asr_pipeline` 用 turbo 設定建模型並包成 batched pipeline，只建一次
- [x] `transcribe` 的參數與串接行為、prompt/hotwords 只在給值時傳入，都有測試
- [x] Settings 刪 `WHISPER_MODEL`，新增 `ASR_*` 五個設定；預設值和 env 覆寫有測試
- [x] requirements：faster-whisper 1.2.1、ctranslate2 4.9.1、av 18.1.1、nvidia-cublas-cu12 12.9.3.13、nvidia-cudnn-cu12 9.28.1.4，刪 openai-whisper；Dockerfile 加 `LD_LIBRARY_PATH`
- [x] `DTEST tests/` 全部通過（70 passed）
- [x] commit `feat(asr): faster-whisper turbo on GPU, split transcribe and index_transcript`

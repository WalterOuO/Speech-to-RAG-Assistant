# acqpod 第 0–1 步（ASR 選型收尾、ASR 驗證與優化）Implementation Plan

> **已被取代**：這份計畫依據舊版 spec（4 集 ASR + text RAG），只完成 Task 1–3。現行設計見 `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`，新計畫另寫。

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用 turbo 轉錄 4 集 acqpod 音檔，算出 WER、專有名詞錯誤率、答案關鍵詞召回率，跑 3 個 ASR 優化實驗並依事先固定的規則決定採用，最後把產品 ASR 換成 faster-whisper turbo。

**Architecture:** 評估程式是 `eval/acqpod/asr/` 底下的純 Python 模組（計分、專有名詞清單、校正、採用判斷），用 pytest 測試；GPU 轉錄由一支 CLI 加一支 shell 腳本，在 `rag-demo-worker` 的一次性 Docker 容器裡執行。結果寫到 `eval/results/01-asr/`。產品改動只碰 `app/tasks/speech_tasks.py`、`app/config.py` 和 Docker 設定。

**Tech Stack:** Python 3.11、faster-whisper 1.2.1（CTranslate2，CUDA 12 cuBLAS/cuDNN）、jiwer、Ollama `qwen3:8b`、pytest、Docker（`--gpus all`）。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-rag-eval-design.md`（第 0、1 步，及第 5.1 節）。統計說明：`docs/evaluation-statistics.md`。環境問題一律看 `docs/environment-reference.md`。

**範圍:** 這份計畫只涵蓋 spec 的第 0 和第 1 步。第 2 步以後另寫計畫。

## Global Constraints

- 環境：本機 Python 會被 SAC 擋，**所有測試和腳本都在 Docker 裡跑**。測試指令（以下簡稱 `DTEST <path>`）：
  `docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q pytest -r eval/requirements.txt; python -m pytest <path> -p no:cacheprovider"`
- 讀 QA 檔用 `encoding="mac_roman"`；metadata 和逐字稿用 UTF-8。
- WER 的正規化沿用現有規則（小寫、去標點、去 `um/uh/mm/hmm/mhm`、去講者標籤 `Ben:`/`David:`、去開頭免責聲明），**不改用 Whisper 的 `EnglishTextNormalizer`**。
- 排除區段：用 turbo baseline 找「連續 ≥ 30 字對不上」的區段**一次**，以參考稿的字詞位置記錄，經使用者確認是廣告後凍結，所有實驗共用。
- **防止偷看答案**：專有名詞清單和提示詞**只能**來自 `acquired_metadata.csv` 或**這 4 集以外**的逐字稿；不能來自 qualcomm、spacex、enron、bitcoin 的參考逐字稿或 `human_answer`。
- turbo 設定：`WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")` 加 `BatchedInferencePipeline`，`batch_size=16`、`language="en"`。
- ASR 子集：`file_name` ∈ {`qualcomm`, `spacex`, `enron`, `bitcoin`}，共 20 題（6、5、5、4）。
- 採用標準（4 集合計，實驗前固定）：WER 下降 ≥ 0.3 個百分點，**或** 專有名詞 unique 多對 ≥ 2 個；**而且** WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
- git：使用者直接 commit 到 `main`。只 `git add` 計畫列出的路徑；**不要** add `.agents/`、`.vscode/`、`CLAUDE.md`、`docs/agents/`、`skills-lock.json`。commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- GPU 一次只跑一件事：ASR 和 Ollama 共用 8 GB 顯卡，要輪流用。

## Review Focus

1. **QA 檔的撇號**：Mac Roman 讀出的撇號是 `‘`（U+2018），例如 `Hedy‘s`。關鍵詞比對前，兩邊都要能正規化成相同的字，不然關鍵詞會被誤判成沒找到。→ Task 2 的 `test_tokens_strip_curly_apostrophes`。
2. **講者標籤出現在句子中間**：參考稿裡 `Ben:` / `David:` 會出現在同一行的句子中間，不只在行首。要被移除，而且下一個字要當成句首（不能被算成專有名詞）。→ Task 2 的 `test_speaker_label_mid_line_is_removed_and_starts_sentence`。
3. **LLM 校正把一段文字刪短或改寫**：qwen3:8b 可能漏掉句子或改寫內容。字數差超過 5% 的段落，要退回原文。→ Task 6 的 `test_llm_correction_falls_back_when_length_changes`。
4. **音檔沒有任何語音**：VAD 切不出任何段落時，產品的轉錄結果是空字串，不能讓任務崩潰。任務仍要標成 completed，也不寫入任何 chunk。→ Task 8 的 `test_process_audio_task_handles_silent_audio`。
5. **Docker build context 帶進資料集**：`.dockerignore` 沒排除 `eval/datasets/`，重建 image 會把約 12 小時的音檔複製進去。→ Task 8 的 `.dockerignore` 步驟與 build context 大小檢查。

---

### Task 1: 第 0 步收尾：記錄 ASR 選型並 commit

**Files:**
- Create: `eval/results/00-asr-selection/README.md`
- Commit（已存在的改動）：`.gitignore`、`eval/datasets/acqpod/README.md`、`docs/environment-reference.md`（由 `environment-setup.md` 改名）、`docs/evaluation-statistics.md`、`HANDOFF.md`、`docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md`、`docs/superpowers/specs/2026-11-28-acqpod-rag-eval-design.md`、`docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`、`app/tasks/speech_tasks.py`、`tests/test_tasks.py`

**Interfaces:**
- Produces: `eval/results/<stage>/` 的目錄慣例（後面每個階段都用）。

- [ ] **Step 1: 寫 `eval/results/00-asr-selection/README.md`**

  內容從 spec 第 6 節「第 0 步」原樣複製：測試條件、三模型比較表、turbo 執行方式那一行、指標的意思與計算方式、結論「使用 openai/whisper-large-v3-turbo 模型作為 ASR 模型」。不要加其他模型的執行細節。

- [ ] **Step 2: 跑全部測試，確認通過**

  `eval/requirements.txt` 還不存在，所以這裡不用 `DTEST`：
  Run: `docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q pytest; python -m pytest tests/ -p no:cacheprovider"`
  Expected: `35 passed`

- [ ] **Step 3: Commit**

  ```bash
  git add .gitignore eval/datasets/acqpod/README.md eval/results/00-asr-selection/README.md docs/environment-reference.md docs/environment-setup.md docs/evaluation-statistics.md HANDOFF.md docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md docs/superpowers/specs/2026-11-28-acqpod-rag-eval-design.md docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md app/tasks/speech_tasks.py tests/test_tasks.py
  git commit -m "docs: record ASR selection (whisper-large-v3-turbo), eval spec and environment reference"
  ```

  `git status --short` 之後應該只剩使用者的工具檔（`.agents/` 等）是未追蹤。

---

### Task 2: ASR 計分模組（正規化、WER 加固定排除區段、專有名詞、關鍵詞召回率）

**Files:**
- Create: `eval/__init__.py`、`eval/acqpod/__init__.py`、`eval/acqpod/asr/__init__.py`（皆空）
- Create: `eval/requirements.txt`（`jiwer==` 實際安裝的版本）。**在 Step 1 之前先建立**，因為 `DTEST` 會安裝它。
- Create: `eval/acqpod/asr/metrics.py`
- Create: `eval/acqpod/asr/dataset.py`
- Test: `tests/eval/__init__.py`、`tests/eval/test_asr_metrics.py`、`tests/eval/test_asr_dataset.py`

**Interfaces:**
- Produces（`metrics.py`）：
  - `Token = NamedTuple("Token", [("lower", str), ("cased", str), ("sentence_start", bool)])`
  - `tokens(text: str) -> list[Token]`
  - `Region = tuple[int, int]`：參考稿的字詞位置，半開區間 `[start, end)`；`start == end` 表示「轉錄稿在此位置多出一段」。
  - `find_unmatched_regions(ref: list[Token], hyp: list[Token], min_len: int = 30) -> list[Region]`
  - `wer_excluding(ref: list[Token], hyp: list[Token], regions: list[Region]) -> WerResult`，其中 `WerResult` 是 dataclass：`wer: float, substitutions: int, deletions: int, insertions: int, ref_words: int`
  - `proper_noun_terms(ref: list[Token], regions: list[Region]) -> Counter[str]`
  - `term_recall(terms: Counter[str], hyp: list[Token]) -> RecallResult`，dataclass：`found: set[str], missed: set[str], unique: float, occurrences: float`
  - `keyword_recall(keywords: list[str], text_tokens: list[Token]) -> list[bool]`（每個關鍵詞是否以連續字詞片語出現）
- Produces（`dataset.py`）：
  - `ASR_EPISODES = ("qualcomm", "spacex", "enron", "bitcoin")`
  - `load_qa(path: Path) -> list[dict[str, str]]`（`mac_roman`）
  - `asr_questions(qa: list[dict]) -> list[dict]`（只留 `file_name` 在 `ASR_EPISODES` 的題目）
  - `transcript_path(root: Path, name: str) -> Path`（`root/acquired-individual-transcripts/acquired-individual-transcripts/<name>.txt`）

- [ ] **Step 1: 寫 `tokens()` 的失敗測試**

  ```python
  def test_tokens_drop_fillers_punctuation_and_disclaimer():
      text = "Transcript: (disclaimer: may contain errors) Ben: Um, we met Qualcomm. David: Uh yes."
      assert [t.lower for t in tokens(text)] == ["we", "met", "qualcomm", "yes"]

  def test_speaker_label_mid_line_is_removed_and_starts_sentence():
      toks = tokens("that was it David: Irwin Jacobs founded it")
      assert [t.lower for t in toks] == ["that", "was", "it", "irwin", "jacobs", "founded", "it"]
      assert toks[3].sentence_start is True and toks[4].sentence_start is False

  def test_tokens_strip_curly_apostrophes():
      assert [t.lower for t in tokens("Hedy‘s and Hedy’s and Hedy's")] == ["hedys", "and", "hedys", "and", "hedys"]
  ```

- [ ] **Step 2: Run，確認失敗**

  Run: `DTEST tests/eval/test_asr_metrics.py`
  Expected: FAIL（`ModuleNotFoundError: eval.acqpod.asr.metrics`）

- [ ] **Step 3: 實作 `tokens()`**

  從 `C:\Users\User\AppData\Local\Temp\claude\e7b91b75007224c6\8cb4a846-20b3-4390-8411-9c421394f1b2\scratchpad\asr_accuracy.py` 的 `tokens()` 移植，行為相同（那個檔案在暫存資料夾，可能已被清掉；不見了就依上面三個測試和 Global Constraints 的正規化規則重寫）。撇號 `'`、`‘`、`’` 都刪掉，連字號換成空白。

- [ ] **Step 4: Run，確認通過**

  Run: `DTEST tests/eval/test_asr_metrics.py`
  Expected: PASS

- [ ] **Step 5: 寫排除區段與 WER 的失敗測試**

  ```python
  def toks(s): return tokens(s)

  def test_find_unmatched_regions_marks_long_replacement_only():
      ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
      hyp = toks("a b c " + " ".join(f"other{i}" for i in range(31)) + " d e")
      assert find_unmatched_regions(ref, hyp, min_len=30) == [(3, 33)]

  def test_short_mismatch_is_not_a_region():
      assert find_unmatched_regions(toks("a b c d"), toks("a x c d"), min_len=30) == []

  def test_wer_excluding_ignores_region_and_counts_the_rest():
      # the error sits at index 0, away from the region, so difflib keeps it as its own opcode
      ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
      hyp = toks("z b c " + " ".join(f"other{i}" for i in range(31)) + " d e")
      r = wer_excluding(ref, hyp, [(3, 33)])
      assert (r.substitutions, r.deletions, r.insertions, r.ref_words) == (1, 0, 0, 5)
      assert r.wer == pytest.approx(0.2)

  def test_frozen_region_applies_to_a_different_hypothesis():
      ref = toks("a b c " + " ".join(f"ad{i}" for i in range(30)) + " d e")
      hyp2 = toks("a b c " + " ".join(f"zz{i}" for i in range(28)) + " d e")
      assert wer_excluding(ref, hyp2, [(3, 33)]).wer == 0.0
  ```

- [ ] **Step 6: Run，確認失敗**

  Run: `DTEST tests/eval/test_asr_metrics.py`
  Expected: FAIL（函式未定義）

- [ ] **Step 7: 實作 `find_unmatched_regions` 與 `wer_excluding`**

  兩者都用 `difflib.SequenceMatcher(None, ref_lower, hyp_lower, autojunk=False).get_opcodes()`。`find_unmatched_regions`：非 `equal`、且 `max(i2-i1, j2-j1) >= min_len` 的 opcode，輸出 `(i1, i2)`。`wer_excluding`：丟掉落在任一區段內的參考稿字詞，以及 opcode 參考範圍和區段重疊的轉錄稿字詞，剩下的用 `jiwer.process_words` 算：

  ```python
  def _in_region(i1, i2, regions):
      return any((i1 < e and i2 > s) or (i1 == i2 and s <= i1 <= e) for s, e in regions)
  ```

- [ ] **Step 8: Run，確認通過**

  Run: `DTEST tests/eval/test_asr_metrics.py`
  Expected: PASS

- [ ] **Step 9: 寫專有名詞與關鍵詞的失敗測試**

  ```python
  def test_proper_noun_terms_skip_sentence_start_i_words_and_regions():
      ref = toks("The deal. Then Qualcomm and Irwin met. I said Qualcomm.")
      assert proper_noun_terms(ref, []) == Counter({"qualcomm": 2, "irwin": 1})
      assert proper_noun_terms(ref, [(3, 4)]) == Counter({"qualcomm": 1, "irwin": 1})

  def test_term_recall_unique_and_occurrences():
      r = term_recall(Counter({"qualcomm": 2, "irwin": 1}), toks("qualcomm erwin"))
      assert r.found == {"qualcomm"} and r.missed == {"irwin"}
      assert r.unique == pytest.approx(0.5) and r.occurrences == pytest.approx(1 / 3)

  def test_keyword_recall_matches_phrases_after_normalization():
      assert keyword_recall(["$68 per share", "Hedy‘s"], toks("it was 68 per share for Hedy's patent")) == [True, True]
      assert keyword_recall(["Irwin Jacobs"], toks("erwin jacobs")) == [False]
  ```

- [ ] **Step 10: Run，確認失敗，再實作 `proper_noun_terms`、`term_recall`、`keyword_recall`，再 Run 確認通過**

  `proper_noun_terms`：首字母大寫、不是句首、不在 `{"i","im","ive","ill","id"}`、不在任何區段內的字詞，以小寫計數。`term_recall`：unique = 找到的種類 ÷ 總種類；occurrences = Σ min(轉錄稿次數, 參考稿次數) ÷ 參考稿總次數。`keyword_recall`：關鍵詞先過 `tokens()`，在 `text_tokens` 的小寫序列中找連續子序列。

  Run: `DTEST tests/eval/test_asr_metrics.py`
  Expected: 先 FAIL，實作後 PASS

- [ ] **Step 11: 寫 `dataset.py` 的測試並實作**

  ```python
  def test_asr_questions_keeps_only_the_four_episodes(tmp_path):
      p = tmp_path / "qa.csv"
      p.write_bytes("question,human_answer,file_name\nQ1,A1,qualcomm\nQ2,A2,costco\nQ3,Fr\x8fres,enron\n".encode("latin-1"))
      qs = asr_questions(load_qa(p))
      assert [q["file_name"] for q in qs] == ["qualcomm", "enron"]
      assert qs[1]["human_answer"] == "Frères"
  ```

  Run: `DTEST tests/eval/test_asr_dataset.py`
  Expected: 先 FAIL，實作後 PASS

- [ ] **Step 12: 用真實資料檢查題數**

  Run: `docker run --rm -v "${PWD}:/src" -w /src --entrypoint python rag-demo-worker -c "from pathlib import Path; from eval.acqpod.asr.dataset import load_qa, asr_questions; from collections import Counter; print(Counter(q['file_name'] for q in asr_questions(load_qa(Path('eval/datasets/acqpod/acquired-qa-evaluation.csv')))))"`
  Expected: `Counter({'qualcomm': 6, 'spacex': 5, 'enron': 5, 'bitcoin': 4})`

- [ ] **Step 13: Commit**

  ```bash
  git add eval/__init__.py eval/acqpod eval/requirements.txt tests/eval
  git commit -m "feat(eval): ASR scoring with frozen exclusion regions, proper-noun and keyword recall"
  ```

---

### Task 3: GPU 轉錄 CLI（含實驗 1 的提示詞變體）

**Files:**
- Create: `eval/acqpod/asr/glossary.py`（這個 task 只放 `build_glossary`、`build_prompt`）
- Create: `eval/acqpod/asr/transcribe.py`
- Create: `eval/acqpod/asr/run_gpu.sh`
- Test: `tests/eval/test_asr_glossary.py`

**Interfaces:**
- Consumes: `dataset.ASR_EPISODES`、`dataset.transcript_path`、`metrics.tokens`
- Produces（`glossary.py`）：
  - `build_glossary(metadata_rows: list[dict], other_transcripts: list[str], min_count: int = 3) -> list[str]`：metadata 的 `post_title`、`blog_title` 中首字母大寫的字，加上**其他集數**逐字稿中「非句首、首字母大寫、出現 ≥ `min_count` 次」的字，保留原本的大小寫，去重後排序。
  - `build_prompt(meta_row: dict, glossary: list[str], max_terms: int = 60) -> str`：集數標題加上 glossary 前 `max_terms` 個詞，用逗號串接。
- Produces（`transcribe.py` CLI）：
  `python -m eval.acqpod.asr.transcribe --audio-dir DIR --out-dir DIR --variant {baseline,prompt,hotwords} [--episodes qualcomm,spacex,enron,bitcoin]`
  每集寫 `<out-dir>/<variant>/<episode>.txt`，另寫 `<out-dir>/<variant>/timing.json`：`{episode: {"audio_s": float, "asr_s": float, "rtfx": float, "peak_vram_mib": int}}`。
  - `baseline`：Global Constraints 的 turbo 設定。
  - `prompt`：再加 `initial_prompt=build_prompt(...)`。
  - `hotwords`：再加 `hotwords=build_prompt(...)`。

- [ ] **Step 1: 寫防偷看答案的失敗測試**

  ```python
  def test_build_glossary_never_reads_the_four_eval_episodes():
      meta = [{"post_title": "Qualcomm", "blog_title": "The Qualcomm Story", "file_name": "qualcomm"}]
      others = ["we talked about Irwin and Irwin and Irwin today"]
      g = build_glossary(meta, others, min_count=3)
      assert "Irwin" in g and "Qualcomm" in g

  def test_build_glossary_rejects_eval_episode_transcripts():
      with pytest.raises(ValueError):
          build_glossary([], ["x"], min_count=3, source_names=["qualcomm"])

  def test_build_prompt_starts_with_title_and_caps_terms():
      p = build_prompt({"blog_title": "The Qualcomm Story"}, [f"T{i}" for i in range(100)], max_terms=3)
      assert p == "The Qualcomm Story. T0, T1, T2"
  ```

  `build_glossary` 多一個選填參數 `source_names: list[str] | None = None`：呼叫端要傳入逐字稿的集數名稱，任何一個在 `ASR_EPISODES` 就丟 `ValueError`。

- [ ] **Step 2: Run，確認失敗；實作；Run，確認通過**

  Run: `DTEST tests/eval/test_asr_glossary.py`
  Expected: 先 FAIL，實作後 PASS

- [ ] **Step 3: 寫 `transcribe.py` 與 `run_gpu.sh`**

  `transcribe.py` 用 `bench_common.PeakVram` 同樣的方式量 VRAM（背景執行緒每 0.2 秒呼叫 `torch.cuda.mem_get_info()`），段落文字用空白串接。模型載入時間不計入 `asr_s`。`run_gpu.sh`：安裝 `faster-whisper==1.2.1 nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"`，把 `site-packages/nvidia/{cublas,cudnn}/lib` 加進 `LD_LIBRARY_PATH`（見 `docs/environment-reference.md` 的「GPU in Docker」），再 `python -m eval.acqpod.asr.transcribe "$@"`。

- [ ] **Step 4: 用 smoke 片段試跑**

  Run: `docker run --rm --gpus all -v "${PWD}:/src" -w /src -v "${PWD}\eval\datasets\smoke:/a:ro" -v rag-demo_hf_cache:/root/.cache/huggingface --entrypoint bash rag-demo-worker -c "bash eval/acqpod/asr/run_gpu.sh --audio-dir /a --out-dir /tmp/o --variant baseline --episodes qualcomm_60s && cat /tmp/o/baseline/qualcomm_60s.txt /tmp/o/baseline/timing.json"`
  Expected: 印出的文字含 `1937` 和 `Paris`，`timing.json` 的 `rtfx` > 20。（`--episodes` 接受任意檔名主幹，找 `<audio-dir>/<name>.mp3`。輸出放在容器的 `/tmp`，不會留在 repo。）

- [ ] **Step 5: Commit**

  ```bash
  git add eval/acqpod/asr/glossary.py eval/acqpod/asr/transcribe.py eval/acqpod/asr/run_gpu.sh tests/eval/test_asr_glossary.py
  git commit -m "feat(eval): GPU transcription CLI for the ASR subset with prompt/hotword variants"
  ```

---

### Task 4: Baseline 轉錄、凍結排除區段與答案關鍵詞

**Files:**
- Create: `eval/acqpod/asr/score.py`（CLI）
- Create: `eval/acqpod/asr/freeze_regions.py`（CLI）
- Create（資料，使用者確認後凍結）：`eval/acqpod/asr/excluded_regions.json`、`eval/acqpod/asr/answer_keywords.json`
- Create（結果）：`eval/results/01-asr/baseline/{qualcomm,spacex,enron,bitcoin}.txt`、`timing.json`

**Interfaces:**
- Consumes: Task 2 的 `metrics`、`dataset`；Task 3 的 CLI。
- Produces:
  - `excluded_regions.json`：`{episode: [[start, end], ...]}`（參考稿字詞位置）
  - `answer_keywords.json`：`[{"question": str, "file_name": str, "keywords": [str, ...]}, ...]`，20 筆
  - `score.py` CLI：`python -m eval.acqpod.asr.score --variant NAME`，讀 `eval/results/01-asr/<NAME>/*.txt`，寫 `eval/results/01-asr/<NAME>/scores.json`：
    `{"per_episode": {ep: {"wer": float, "sub": int, "del": int, "ins": int, "ref_words": int, "pn_found": int, "pn_total": int, "pn_occ": float}}, "total": {"wer": float, "pn_found": int, "pn_total": int, "kw_found": int, "kw_total": int, "kw_found_in_reference": int, "missed_terms": {ep: [str]}}}`
    `total.wer` 是 4 集的 S+D+I 加總 ÷ ref_words 加總，不是 4 集 WER 的平均。

- [ ] **Step 1: 跑 baseline 轉錄（12 小時音檔，約 8 分鐘）**

  Run: `docker run --rm --gpus all -v "${PWD}:/src" -w /src -v "${PWD}\eval\datasets\acqpod\audio:/a:ro" -v rag-demo_hf_cache:/root/.cache/huggingface --entrypoint bash rag-demo-worker eval/acqpod/asr/run_gpu.sh --audio-dir /a --out-dir eval/results/01-asr --variant baseline`
  Expected: 4 個 txt 加 `timing.json`；4 集合計 RTFx 約 90（± 30%）。執行前確認 Ollama 沒有佔用顯卡。

- [ ] **Step 2: 寫 `freeze_regions.py`，產生排除區段草稿**

  對每集呼叫 `find_unmatched_regions(ref, baseline_hyp, min_len=30)`，把區段和每段的參考稿文字前 40 字、對應轉錄稿文字前 40 字，印成一份 Markdown 表 `eval/results/01-asr/regions_review.md`，並寫出 `excluded_regions.json` 草稿。

- [ ] **Step 3: 使用者確認排除區段**（人工關卡）

  把 `regions_review.md` 交給使用者，請他逐一確認每個區段是廣告（或片頭片尾），不是 ASR 自己的嚴重錯誤。不是廣告的區段從 `excluded_regions.json` 移除。確認後凍結，之後不再更動。

- [ ] **Step 4: 起草答案關鍵詞，交使用者確認**（人工關卡）

  執行的 agent 讀這 20 題的 `question` 和 `human_answer`，每題挑出 1–4 個能代表答案的關鍵詞或短語（數字、人名、專有名詞優先，略過虛詞），寫進 `answer_keywords.json`。**只用 `human_answer` 抽關鍵詞，不看逐字稿。** 交給使用者逐題確認或修改，確認後凍結。

- [ ] **Step 5: 寫 `score.py`，跑 baseline 計分**

  專有名詞用 `proper_noun_terms(ref, regions)`。關鍵詞召回率對每題都算兩次：在**原生逐字稿**中（`kw_found_in_reference`）和在 ASR 轉錄稿中（`kw_found`），兩者的差就是 ASR 造成的損失。

  Run: `docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q -r eval/requirements.txt; python -m eval.acqpod.asr.score --variant baseline"`
  Expected: `scores.json` 產生，Qualcomm 的 `wer` 落在 0.08–0.16（前 20 分鐘的實測是 0.118；整集的數字可以不同，但差太多代表正規化或排除區段出錯）。

- [ ] **Step 6: Commit**

  ```bash
  git add eval/acqpod/asr/score.py eval/acqpod/asr/freeze_regions.py eval/acqpod/asr/excluded_regions.json eval/acqpod/asr/answer_keywords.json eval/results/01-asr/baseline eval/results/01-asr/regions_review.md
  git commit -m "feat(eval): ASR baseline on the 4-episode subset with frozen ad regions and answer keywords"
  ```

---

### Task 5: 採用判斷函式與實驗 1（提示詞、hotwords）

**Files:**
- Create: `eval/acqpod/asr/decide.py`
- Test: `tests/eval/test_asr_decide.py`
- Create（結果）：`eval/results/01-asr/prompt/`、`eval/results/01-asr/hotwords/`

**Interfaces:**
- Consumes: `scores.json` 的 `total`（Task 4）
- Produces: `decide(baseline_total: dict, candidate_total: dict) -> Decision`，dataclass：`adopt: bool, reasons: list[str]`

- [ ] **Step 1: 寫採用規則的失敗測試**（數值來自 spec 第 1 步）

  ```python
  B = {"wer": 0.1200, "pn_found": 300, "kw_found": 40}

  def test_adopt_on_wer_drop_of_0_3_points():
      assert decide(B, {**B, "wer": 0.1170}).adopt is True

  def test_reject_wer_drop_below_0_3_points():
      assert decide(B, {**B, "wer": 0.1172}).adopt is False

  def test_adopt_on_two_more_proper_nouns():
      assert decide(B, {**B, "pn_found": 302}).adopt is True

  def test_reject_when_any_keyword_is_lost():
      assert decide(B, {"wer": 0.1100, "pn_found": 305, "kw_found": 39}).adopt is False

  def test_reject_when_wer_rises_0_2_points_even_with_proper_noun_gain():
      assert decide(B, {**B, "wer": 0.1220, "pn_found": 305}).adopt is False

  def test_allow_one_proper_noun_loss_when_wer_improves():
      assert decide(B, {**B, "wer": 0.1160, "pn_found": 299}).adopt is True

  def test_reject_two_proper_noun_losses():
      assert decide(B, {**B, "wer": 0.1160, "pn_found": 298}).adopt is False
  ```

- [ ] **Step 2: Run，確認失敗；實作 `decide`；Run，確認通過**

  用百分點比較時，先把差值四捨五入到小數第 4 位再比，避免浮點誤差讓 0.3 變成 0.29999。

  Run: `DTEST tests/eval/test_asr_decide.py`
  Expected: 先 FAIL，實作後 PASS

- [ ] **Step 3: 跑實驗 1 的兩個變體並計分**

  `build_glossary` 的輸入：`acquired_metadata.csv` 全部列，加上 `ASR_EPISODES` 以外 196 集的逐字稿。
  Run：Task 4 Step 1 的指令，`--variant` 分別換成 `prompt`、`hotwords`；再用 Task 4 Step 5 的計分指令，`--variant` 也換掉。
  Expected: 兩個資料夾各有 4 個 txt、`timing.json`、`scores.json`。

- [ ] **Step 4: Commit**

  ```bash
  git add eval/acqpod/asr/decide.py tests/eval/test_asr_decide.py eval/results/01-asr/prompt eval/results/01-asr/hotwords
  git commit -m "feat(eval): ASR adoption rule and experiment 1 (initial_prompt / hotwords)"
  ```

---

### Task 6: 實驗 2（專有名詞字典校正）與實驗 3（LLM 校正）

**Files:**
- Modify: `eval/acqpod/asr/glossary.py`（加 `correct_with_glossary`）
- Create: `eval/acqpod/asr/llm_correct.py`
- Create: `eval/acqpod/asr/postprocess.py`（CLI）
- Test: `tests/eval/test_asr_glossary.py`、`tests/eval/test_asr_llm_correct.py`
- Create（結果）：`eval/results/01-asr/glossary_fix/`、`eval/results/01-asr/llm_fix/`

**Interfaces:**
- Consumes: Task 3 的 `build_glossary`
- Produces:
  - `correct_with_glossary(text: str, glossary: list[str], min_ratio: float = 0.8) -> tuple[str, list[tuple[str, str]]]`：回傳校正後文字和 `(原字, 改成)` 清單。只改首字母大寫、本身不在 glossary 裡、而且和某個 glossary 詞的 `difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= min_ratio` 的字；有多個候選時取 ratio 最高的。
  - `correct_with_llm(text: str, glossary: list[str], llm: Callable[[str], str], chunk_words: int = 300, max_len_change: float = 0.05) -> tuple[str, int]`：切成約 `chunk_words` 字的段落逐段校正，回傳校正後文字和「退回原文的段落數」。
  - `postprocess.py` CLI：`python -m eval.acqpod.asr.postprocess --from baseline --to {glossary_fix,llm_fix}`，讀 `eval/results/01-asr/<from>/*.txt` 寫到 `<to>/`；`llm_fix` 透過 `langchain_ollama.OllamaLLM(model="qwen3:8b", base_url=OLLAMA_HOST, num_ctx=8192, reasoning=False, temperature=0)` 呼叫。

- [ ] **Step 1: 寫字典校正的失敗測試**

  ```python
  def test_correct_with_glossary_fixes_near_miss_capitalized_word():
      out, changes = correct_with_glossary("then Erwin Jacobs left", ["Irwin", "Jacobs"])
      assert out == "then Irwin Jacobs left" and changes == [("Erwin", "Irwin")]

  def test_correct_with_glossary_leaves_lowercase_and_far_words_alone():
      out, changes = correct_with_glossary("the center of Boston", ["Senra", "Boston"])
      assert out == "the center of Boston" and changes == []
  ```

  （"Erwin" 和 "Irwin" 的 ratio 是 0.8。）

- [ ] **Step 2: 寫 LLM 校正的失敗測試**

  ```python
  def test_llm_correction_applies_model_output():
      fixed, fallbacks = correct_with_llm("Erwin Jacobs founded it", ["Irwin"], llm=lambda p: "Irwin Jacobs founded it")
      assert fixed == "Irwin Jacobs founded it" and fallbacks == 0

  def test_llm_correction_falls_back_when_length_changes():
      text = " ".join(["word"] * 100)
      fixed, fallbacks = correct_with_llm(text, [], llm=lambda p: "word " * 80, chunk_words=100)
      assert fixed == text and fallbacks == 1

  def test_llm_prompt_contains_glossary_and_chunk():
      seen = []
      correct_with_llm("Erwin said", ["Irwin"], llm=lambda p: seen.append(p) or "Erwin said")
      assert "Irwin" in seen[0] and "Erwin said" in seen[0]
  ```

- [ ] **Step 3: Run，確認失敗；實作兩個函式；Run，確認通過**

  LLM 的 prompt：只修正專有名詞的拼字錯誤，不增刪、不改寫句子，只輸出校正後的段落；附上 glossary（最多 200 個詞）。

  Run: `DTEST tests/eval/test_asr_glossary.py tests/eval/test_asr_llm_correct.py`
  Expected: 先 FAIL，實作後 PASS

- [ ] **Step 4: 跑兩個後處理實驗並計分**

  `llm_fix` 會用到 Ollama 的 qwen3:8b，執行前確認沒有 ASR 工作在佔用顯卡。容器要加 `--add-host host.docker.internal:host-gateway -e OLLAMA_HOST=http://host.docker.internal:11434`。
  Run：`postprocess` 分別產生 `glossary_fix`、`llm_fix`，再各跑一次計分。
  Expected: 兩個資料夾各有 4 個 txt 和 `scores.json`；`llm_fix` 另記錄每集退回原文的段落數（寫進 `llm_fix/fallbacks.json`）。

- [ ] **Step 5: Commit**

  ```bash
  git add eval/acqpod/asr/glossary.py eval/acqpod/asr/llm_correct.py eval/acqpod/asr/postprocess.py tests/eval/test_asr_glossary.py tests/eval/test_asr_llm_correct.py eval/results/01-asr/glossary_fix eval/results/01-asr/llm_fix
  git commit -m "feat(eval): ASR experiments 2 and 3 (glossary and LLM post-correction)"
  ```

---

### Task 7: 第 1 步報告與採用決定

**Files:**
- Create: `eval/acqpod/asr/report.py`（CLI）
- Create: `eval/results/01-asr/README.md`

**Interfaces:**
- Consumes: 各變體的 `scores.json`、`timing.json`、`decide()`

- [ ] **Step 1: 寫 `report.py` 並產生 `eval/results/01-asr/README.md`**

  內容：
  - 一張總表：每個變體一列，欄位為 WER、專有名詞 unique、關鍵詞（ASR / 原生逐字稿）、RTFx、`decide()` 結果與理由。
  - 逐集數字表。
  - ASR 造成的答案關鍵詞損失（原生逐字稿 − baseline）。
  - 每個變體多對與少對的專有名詞清單，作為錯誤分析。
  - 註明只有 4 集、統計檢定力弱，以及採用標準是在實驗前固定的。

- [ ] **Step 2: 把報告交給使用者確認採用結果**（人工關卡）

  依 `decide()` 的結果列出建議採用的變體。若有變體被採用，和使用者確認它要不要進產品：實驗 1 的提示詞需要集數標題，而產品上傳的音檔沒有 metadata，可能要另外設計輸入方式。產品要接哪些處理，**以使用者的決定為準**，寫進 README 的結論段。

- [ ] **Step 3: Commit**

  ```bash
  git add eval/acqpod/asr/report.py eval/results/01-asr/README.md
  git commit -m "docs(eval): step 1 ASR validation report and adoption decision"
  ```

---

### Task 8: 產品 ASR 換成 faster-whisper turbo

**Files:**
- Modify: `app/config.py`（`WHISPER_MODEL` 預設改 `"large-v3-turbo"`，新增 `WHISPER_DEVICE: str = "cuda"`、`WHISPER_COMPUTE_TYPE: str = "float16"`、`WHISPER_BATCH_SIZE: int = 16`、`WHISPER_LANGUAGE: str = "en"`）
- Modify: `app/tasks/speech_tasks.py`
- Modify: `tests/conftest.py`（以假的 `faster_whisper` 模組取代假的 `whisper`）
- Modify: `tests/test_tasks.py`、`tests/test_config.py`
- Modify: `requirements.txt`（移除 `openai-whisper`；加 `faster-whisper==1.2.1`、`nvidia-cublas-cu12`、`nvidia-cudnn-cu12` 的實際版本）
- Modify: `Dockerfile`（`ENV LD_LIBRARY_PATH=/usr/local/lib/python3.11/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.11/site-packages/nvidia/cudnn/lib`）
- Modify: `docker-compose.yml`（worker 加 `deploy.resources.reservations.devices: [{driver: nvidia, count: all, capabilities: [gpu]}]`，記憶體上限 `2.5G` → `4G`）
- Modify: `.dockerignore`（加 `eval/datasets`）
- Modify: `docs/environment-reference.md`（「GPU in Docker」一節：worker 已經用 GPU、faster-whisper 已在 image 裡）

**Interfaces:**
- Consumes: Task 7 的採用決定（若有處理要接進產品，在本 task 照使用者的決定加入，用 Task 3、Task 6 的函式）。
- Produces: `speech_tasks.whisper_model`（`WhisperModel`）、`speech_tasks.pipeline`（`BatchedInferencePipeline`）、`speech_tasks.transcribe_audio(audio_path: str) -> str`。

- [ ] **Step 1: 改寫測試（先失敗）**

  `conftest.py` 把 `sys.modules["whisper"]` 換成 `sys.modules["faster_whisper"]`，其中 `WhisperModel` 和 `BatchedInferencePipeline` 都是 `MagicMock`。`test_tasks.py`：

  ```python
  def test_whisper_model_built_from_settings(monkeypatch):
      fw = sys.modules["faster_whisper"]
      monkeypatch.setattr(settings, "WHISPER_MODEL", "tiny")
      monkeypatch.setattr(settings, "WHISPER_DEVICE", "cpu")
      monkeypatch.setattr(settings, "WHISPER_COMPUTE_TYPE", "int8")
      fw.WhisperModel.reset_mock()
      try:
          importlib.reload(speech_tasks)
          fw.WhisperModel.assert_called_once_with("tiny", device="cpu", compute_type="int8")
      finally:
          monkeypatch.undo()
          importlib.reload(speech_tasks)

  def test_transcribe_audio_joins_segments_with_batch_size_and_language():
      seg = lambda t: SimpleNamespace(text=t)
      with patch.object(speech_tasks, "pipeline") as p:
          p.transcribe.return_value = (iter([seg(" Hello"), seg(" world. ")]), None)
          assert speech_tasks.transcribe_audio("a.mp3") == "Hello world."
          p.transcribe.assert_called_once_with("a.mp3", batch_size=16, language="en")

  def test_process_audio_task_handles_silent_audio():
      with patch.object(speech_tasks, "transcribe_audio", return_value=""), \
           patch("app.tasks.speech_tasks.vector_store") as vs, \
           patch("app.tasks.speech_tasks.update_status") as st, \
           patch("builtins.open", mock_open()):
          speech_tasks.process_audio_task.push_request(id="t_silent")
          try:
              res = speech_tasks.process_audio_task("s.wav", "s.wav", "s.txt")
          finally:
              speech_tasks.process_audio_task.pop_request()
      assert res == {"filename": "s.wav", "status": "completed"}
      vs.add_documents.assert_not_called()
      st.assert_called_once_with("s.wav", "t_silent", "completed")
  ```

  原本兩個 `process_audio_task` 測試改成 patch `transcribe_audio`（回傳文字或丟 `RuntimeError`），斷言不變。`test_config.py` 的預設值斷言改成 `"large-v3-turbo"`，覆寫測試不變。刪掉舊的 `test_whisper_model_name_comes_from_settings`。

- [ ] **Step 2: Run，確認失敗**

  Run: `DTEST tests/`
  Expected: 新測試 FAIL（例如 `module 'app.tasks.speech_tasks' has no attribute 'transcribe_audio'`）

- [ ] **Step 3: 改 `config.py` 和 `speech_tasks.py`**

  `transcribe_audio` 把段落文字 `strip()` 後用空白串接。`process_audio_task` 在沒有任何 chunk 時不呼叫 `add_documents`。

- [ ] **Step 4: Run，確認通過**

  Run: `DTEST tests/`
  Expected: 全部 PASS

- [ ] **Step 5: 改 `requirements.txt`、`Dockerfile`、`docker-compose.yml`、`.dockerignore`，重建 image**

  Run: `docker compose build worker web`
  Expected: build 成功，build context 小於 50 MB（看 build 輸出的 `transferring context`，確認沒有帶進 `eval/datasets`）。

- [ ] **Step 6: 跑 smoke test**

  依 `docs/environment-reference.md` 第 3 節，用 `eval/datasets/smoke/qualcomm_60s.mp3` 跑完整流程：上傳 → 等到 completed → 提問「In what year did she disguise herself as a maid and escape to Paris?」。
  Expected: 回答含 `1937`；worker log 顯示模型在 CUDA 上載入。

- [ ] **Step 7: 更新 `docs/environment-reference.md`，再跑一次全部測試**

  Run: `DTEST tests/`
  Expected: 全部 PASS

- [ ] **Step 8: Commit**

  ```bash
  git add app/config.py app/tasks/speech_tasks.py tests/conftest.py tests/test_tasks.py tests/test_config.py requirements.txt Dockerfile docker-compose.yml .dockerignore docs/environment-reference.md
  git commit -m "feat: switch product ASR to faster-whisper large-v3-turbo on GPU"
  ```

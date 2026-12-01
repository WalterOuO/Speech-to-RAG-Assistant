# acqpod 第 3 步：ASR 驗證與前處理、後處理優化 → data_opt Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用三個 ASR 指標量出 baseline turbo 稿的誤差；跑三個前處理、後處理實驗；依事先固定的規則（ASR 指標決定、RAG 指標當護欄）選出 data_opt。

**Architecture:**
- ASR 計分（`eval/acqpod/asr/`）改成吃任意逐字稿目錄，涵蓋 27 集。排除區段和答案關鍵詞經使用者確認後，凍結在 `eval/acqpod/frozen/`。
- 實驗 1（`initial_prompt`、`hotwords`）用現有的轉錄 CLI 重新轉錄。實驗 2、3 是新的後處理 CLI，讀一個逐字稿目錄、寫出另一個，所以也能疊在實驗 1 的輸出上做組合。
- 通過 ASR 規則的變體才建 collection、跑 RAG、用 RAGAS 評分，再和第 2 步的 baseline 做成對 bootstrap，當護欄。

**Tech Stack:** Python 3.11、faster-whisper turbo（產品的 `transcribe`）、Ollama `qwen3:8b`、jiwer、difflib、第 1 步的 RAGAS 工具、pytest、Docker。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`（第 3 步、5.1、5.2、5.4）。

## Global Constraints

- **WER 正規化**沿用 `eval/acqpod/asr/metrics.py:tokens`（小寫、去標點、去 um/uh 等口頭語、去講者標籤、去開頭免責聲明），**不改用 Whisper 的 `EnglishTextNormalizer`**。
- **排除區段**：用 baseline 找出「連續 ≥ 30 字對不上」的區段**一次**，以參考稿的字詞位置記錄。使用者確認後凍結，所有實驗共用。
- **專有名詞**：參考稿中「首字母大寫、不在句首」的詞，排除 I 系列詞和排除區段內的詞。報 unique 和 occurrence 兩種。
- **答案關鍵詞**：只從 80 題的 `human_answer` 抽，不看逐字稿。LLM 先起草，**使用者確認後凍結**。
- **防止偷看答案**：專有名詞清單和提示詞只能來自 `acquired_metadata.csv` 或 27 集以外 173 集的逐字稿，不能來自這 27 集的參考逐字稿或 `human_answer`。
- **規則 1（ASR 指標決定，27 集合計）**：WER 下降 ≥ 0.3 個百分點，**或**專有名詞 unique 多對 ≥ 2 個；**而且** WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
- **規則 2（RAG 護欄）**：Context Recall 和 Answer Correctness 都**不能比 baseline 顯著變差**（成對 bootstrap，CI 上限 < 0 才算變差）。沒通過規則 1 的變體不跑 RAG。
- **規則 3**：多個變體通過時可以組合，組合也要重新過規則 1、2。都不通過時 **data_opt = baseline**。
- **實驗 3**：qwen3:8b 參考專有名詞清單校正；字數變化超過 5% 的段落退回原文。
- **GPU**：ASR（約 5.3 GB）和 qwen3:8b 共用 8 GB 顯卡，要輪流用。GPU 工作前先 `ollama stop qwen3:8b`、`docker compose -p rag-demo stop worker`。
- **評分器一次只跑一個**（`eval/results/score.lock`）。
- **測試**一律在 Docker 裡跑，以下用 `DTEST <path>` 代表：`docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q pytest -r eval/requirements.txt; python -m pytest <path> -p no:cacheprovider -q"`。
- **結果位置**：
  - `eval/results/03-asr/`：每個變體的逐字稿在 `transcripts/<variant>/`、分數在 `scores/<variant>.json`，RAG 結果在 `rag/<variant>/`
  - baseline 的逐字稿是 `eval/results/02-baseline/transcripts/`，baseline 的 RAG 結果是 `eval/results/02-baseline/`
- `git add` 只加任務列出的路徑；commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- **🧑 人工關卡**（Task 2、3、11）：停下來等使用者，不自行代答。

## Review Focus

1. **關鍵詞起草時混進了逐字稿的內容**（偷看答案）：凍結時，每個關鍵詞都必須在該題的 `human_answer` 裡找得到（同一套正規化），找不到就拒絕。（Task 3：`test_freeze_rejects_keyword_not_in_human_answer`）
2. **LLM 校正回傳空字串、`<think>` 標記或整段改寫**：字數變化超過 5% 的段落一律退回原文，並計入退回數。（Task 5：`test_paragraph_reverted_when_word_count_changes_over_5_percent`）
3. **字典校正把一般英文字改成專有名詞**（例如 "great" 改成 "Grab"）：常見字要列為已知字、不替換。（Task 4：`test_known_words_are_never_replaced`）
4. **變體目錄少了某一集**：計分要直接報錯並列出缺哪幾集，不能少算一集還給出合計。（Task 1：`test_score_dir_rejects_missing_episode`）
5. **校正時改到講者標籤或開頭免責聲明**：計分正規化會依賴這些標記，校正必須原樣保留。（Task 4：`test_speaker_labels_and_punctuation_preserved`）

---

### Task 1: ASR 計分改成任意目錄、27 集

**Files:**
- Modify: `eval/acqpod/asr/score.py`、`eval/acqpod/asr/freeze_regions.py`、`eval/acqpod/asr/decide.py`（docstring 改成「27 集合計」）
- Test: `tests/eval/test_asr_score.py`（新增）

**Interfaces:**
- Produces：
  - `FROZEN_REGIONS = Path("eval/acqpod/frozen/asr_regions.json")`、`FROZEN_KEYWORDS = Path("eval/acqpod/frozen/answer_keywords.json")`（在 `score.py`）
  - `score_dir(transcripts: Path, regions: dict[str, list[list[int]]], keywords: list[dict], root: Path = DATA_ROOT) -> dict`：回傳 `{"per_episode", "total", "keywords"}`，格式同現有的 `score()`。`total` 多一個 `pn_occ`（occurrence 合計）。
    - `keywords` 每筆是 `{"qid", "file_name", "keywords": [str]}`。
    - 缺任何一集的 `.txt` 時丟出 `FileNotFoundError`，訊息列出缺的集數。
  - CLI：`python -m eval.acqpod.asr.score --transcripts DIR --out FILE`，讀兩個凍結檔，寫出 scores JSON，並印出逐集和合計。
  - `draft_regions(baseline: Path, root: Path = DATA_ROOT) -> tuple[dict, str]`（在 `freeze_regions.py`）：回傳（regions、審查用的 markdown）。CLI：`python -m eval.acqpod.asr.freeze_regions --baseline eval/results/02-baseline/transcripts`，寫出 `eval/results/03-asr/regions_draft.json` 和 `regions_review.md`。

- [ ] **Step 1: 寫失敗的測試**（用 `tmp_path` 造 2 集的假參考稿和逐字稿，並 monkeypatch `EPISODES`）。
  - `test_score_dir_totals_over_episodes`：兩集的 WER 合計等於（錯誤數合計 ÷ 參考字數合計），`pn_found`、`pn_total` 是兩集的和。
  - `test_score_dir_rejects_missing_episode`：刪掉其中一集的 `.txt`，丟出 `FileNotFoundError`，訊息裡有那一集的名稱。
  - `test_draft_regions_finds_30_word_gap`：參考稿中間插入 35 個逐字稿沒有的字，`draft_regions` 回傳那一段的位置；只插入 29 個字時回傳空的。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_asr_score.py`
- [ ] **Step 3: 實作。** 把 `score()` 的迴圈改成 `score_dir`；`freeze_regions.main` 改成呼叫 `draft_regions`；路徑全部改用參數。
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `feat(eval): ASR scoring over any transcript folder, 27 episodes`

### Task 2: 🧑 起草並凍結排除區段

**Consumes:** Task 1 的 `draft_regions`。

- [ ] **Step 1: 起草。** `.\eval\docker_eval.ps1 eval.acqpod.asr.freeze_regions --baseline eval/results/02-baseline/transcripts`，產生 `eval/results/03-asr/regions_draft.json` 和 `regions_review.md`（每段附參考稿和轉錄稿的開頭文字）。
- [ ] **Step 2: 🧑 停下來，交給使用者。** 請使用者讀 `regions_review.md`，判斷每一段是不是廣告或片頭片尾。不是的話，從 `regions_draft.json` 刪掉那一段。使用者改完前不往下做。
- [ ] **Step 3: 凍結。** 把 `regions_draft.json` 複製成 `eval/acqpod/frozen/asr_regions.json`。已經存在就停下來，不覆寫。
- [ ] **Step 4: Commit。** `eval/results/03-asr/regions_draft.json`、`regions_review.md`、`eval/acqpod/frozen/asr_regions.json`，訊息 `feat(eval): freeze user-confirmed ASR exclusion regions`。

### Task 3: 🧑 起草並凍結答案關鍵詞

**Files:**
- Create: `eval/acqpod/asr/keywords.py`、`tests/eval/test_asr_keywords.py`、`eval/results/03-asr/answer_keywords_draft.json`

**Interfaces:**
- Produces：
  - `validate_keywords(draft: list[dict], answers: dict[str, str]) -> list[str]`：回傳錯誤訊息清單，空的代表通過。每筆草稿是 `{"qid", "file_name", "keywords": [str]}`。錯誤包括：
    - qid 不存在
    - `keywords` 是空的
    - 關鍵詞經 `tokens` 正規化後，在該題 `human_answer` 的正規化結果裡找不到連續片段
  - CLI：`python -m eval.acqpod.asr.keywords freeze`。讀草稿並驗證，有錯就印出全部錯誤，不寫檔；通過就寫成 `eval/acqpod/frozen/answer_keywords.json`（和 Task 1 的 `FROZEN_KEYWORDS` 同一個路徑，但在 `keywords.py` 自己定義，不 import Task 1）。檔案已經存在時拒絕覆寫。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_freeze_rejects_keyword_not_in_human_answer`：`human_answer` 是 "December 9, 2020 at $68 per share"，關鍵詞 `["68", "IPO"]` 會因為 "IPO" 回報錯誤。
  - `test_keywords_match_after_normalization`：關鍵詞 `"december 9"` 和 `"$68"`（正規化後是 `68`）都通過。
  - `test_unknown_qid_and_empty_keywords_reported`
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_asr_keywords.py`
- [ ] **Step 3: 實作 `keywords.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: 起草。** 由實作者（session 裡的 LLM）**只讀** `load_questions()` 的 `qid`、`file_name`、`human_answer`，為 80 題各寫 1–4 個關鍵詞：數字、人名、公司名、專有名詞，必須是 `human_answer` 裡的原文片段。不開任何逐字稿。寫入 `eval/results/03-asr/answer_keywords_draft.json`，再用 `validate_keywords` 檢查到沒有錯誤。
- [ ] **Step 6: Commit 工具和草稿。** `feat(eval): answer keyword draft and freeze tool`
- [ ] **Step 7: 🧑 停下來，交給使用者。** 請使用者檢查草稿：每題的關鍵詞是不是答案的重點、有沒有漏掉。使用者改完前不往下做。
- [ ] **Step 8: 凍結並 commit。** `.\eval\docker_eval.ps1 eval.acqpod.asr.keywords freeze`。有錯時把訊息原文交給使用者。commit `eval/acqpod/frozen/answer_keywords.json`，訊息 `feat(eval): freeze user-confirmed answer keywords`。

### Task 4: 實驗 2：專有名詞字典校正

> **使用者在計分前修訂的規則（2026-11-29，取代下面的「已知字」和「候選字」條件）**：第一版替換了 1,260 處，大多是誤換，例如 Kmart→Kart、Audi→Saudi。修訂後的條件：
> 1. 已知字改用 `wordfreq` 的一般英文詞頻判斷（Zipf ≥ 2.0），不再用「173 集裡出現 ≥ 3 次」。
> 2. 只看 ASR 寫成大寫開頭、而且只有一個大寫字母的字，縮寫不換。
> 3. 替換詞必須和原字同一個字母開頭。
> 4. 替換詞不能只是把原字的尾巴砍掉。
>
> 修訂後共 39 處替換，規則就此固定。

**Files:**
- Create: `eval/acqpod/asr/dict_correct.py`、`tests/eval/test_asr_dict_correct.py`

**Interfaces:**
- Consumes：`eval.acqpod.asr.glossary.default_glossary`、`load_metadata`、`metrics.tokens`。
- Produces：
  - `known_vocabulary(other_transcripts: list[str], min_count: int = 3) -> set[str]`：173 集逐字稿裡出現 ≥ `min_count` 次的小寫字形。
  - `correct_text(text: str, glossary: list[str], known: set[str], threshold: float = 0.85) -> tuple[str, list[dict]]`：回傳（校正後的文字、變更清單）。變更清單每筆是 `{"from", "to", "count"}`。
    - 只看長度 ≥ 4 的單字，而且它的小寫形不在 `known`、也不在詞表的小寫形裡。
    - 替換成 `difflib.SequenceMatcher(None, w.lower(), term.lower()).ratio()` 最高、而且 ≥ `threshold` 的詞表詞。
    - 用 regex 以字為單位替換，保留原本的標點、空白、大小寫風格（全大寫的維持全大寫）。
  - CLI：`python -m eval.acqpod.asr.dict_correct --source DIR --out DIR`。對 27 集逐一校正，寫出 `<out>/<ep>.txt` 和 `<out>/changes.json`。詞表和已知字都用 `default_glossary`，以及同一批 173 集的逐字稿，遵守防偷看規則。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_close_misspelling_replaced_by_glossary_term`：詞表有 `Qualcomm`，"Qualcom" 被換掉，`changes == [{"from": "Qualcom", "to": "Qualcomm", "count": 1}]`。
  - `test_known_words_are_never_replaced`：`known` 有 `great`，詞表有 `Grab`，"great" 不會被換掉。
  - `test_below_threshold_left_alone`
  - `test_speaker_labels_and_punctuation_preserved`：`"Ben: Qualcom's chips, Qualcom."` 變成 `"Ben: Qualcomm's chips, Qualcomm."`。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_asr_dict_correct.py`
- [ ] **Step 3: 實作 `dict_correct.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `feat(eval): proper-noun dictionary correction (ASR experiment 2)`

### Task 5: 實驗 3：qwen3:8b 校正

**Files:**
- Create: `eval/acqpod/asr/llm_correct.py`、`tests/eval/test_asr_llm_correct.py`

**Interfaces:**
- Produces：
  - `PARAGRAPH_WORDS = 300`、`MAX_WORD_CHANGE = 0.05`
  - `split_paragraphs(text: str, size: int = PARAGRAPH_WORDS) -> list[str]`：在句末（`.?!`）附近切成約 `size` 個字的段落，`"".join(...)` 要能還原成原文。
  - `correct_paragraph(paragraph: str, terms: list[str], llm: Callable[[str], str]) -> tuple[str, bool]`：回傳（結果、是否退回）。
    - 送出的 prompt（版本 v1，原文照下）：
      ```
      Fix speech-recognition spelling errors in this podcast transcript excerpt, especially names of people, companies and products. Change only misspelled words. Do not rephrase, summarize, add or remove sentences, or change speaker labels. Return only the corrected excerpt.
      Known names: <terms 以逗號分隔>
      Excerpt:
      <paragraph>
      ```
    - 去掉回覆裡的 `<think>…</think>` 和前後空白。
    - 回覆的字數（`len(text.split())`）和原文相差超過 `MAX_WORD_CHANGE` 時，退回原文。
  - `correct_text(text: str, terms: list[str], llm) -> tuple[str, dict]`：逐段校正，回傳（全文、`{"paragraphs", "reverted"}`）。
  - CLI：`python -m eval.acqpod.asr.llm_correct --source DIR --out DIR [--episodes a,b]`。
    - `terms` 是 `build_prompt` 的同一批詞表詞（前 60 個）加上該集的 metadata 標題。
    - llm 用 `get_llm(temperature=0.0, seed=42)`。
    - 每集寫完就存檔，已經存在的 `.txt` 跳過，可以續跑。
    - 統計寫在 `<out>/stats.json`。

- [ ] **Step 1: 寫失敗的測試**（用假的 llm）。
  - `test_split_paragraphs_roundtrip_and_size`：900 字的文字切成約 3 段，`"".join(...)` 等於原文。
  - `test_paragraph_reverted_when_word_count_changes_over_5_percent`：
    - 100 字的段落，llm 回 94 個字 → 退回（`True`），回傳原文。
    - llm 回 96 個字 → 採用。
    - llm 回空字串 → 退回。
  - `test_think_tags_stripped`：回覆是 `"<think>x</think> fixed text"` 時採用 `"fixed text"`（字數相同的話）。
  - `test_prompt_contains_terms_and_excerpt`
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_asr_llm_correct.py`
- [ ] **Step 3: 實作 `llm_correct.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `feat(eval): qwen3:8b transcript correction with 5% word-change guard (ASR experiment 3)`

### Task 6: ASR 比較報告與規則 1

**Files:**
- Create: `eval/acqpod/asr/report.py`、`tests/eval/test_asr_report.py`

**Interfaces:**
- Consumes：Task 1 的 scores JSON 格式、`eval.acqpod.asr.decide.decide`。
- Produces：
  - `term_changes(baseline: dict, candidate: dict) -> dict[str, dict[str, list[str]]]`：逐集列出 `{"gained": [...], "lost": [...]}`，依 `total.missed_terms` 的差集計算。
  - `asr_report(name: str, baseline: dict, candidate: dict) -> tuple[Decision, str]`：回傳（規則 1 的判定、Markdown）。Markdown 內容：
    - 27 集合計的 WER、專有名詞 unique 和 occurrence、答案關鍵詞（ASR 稿和參考稿）
    - 逐集的 WER 和專有名詞
    - 多對和少對的專有名詞清單
    - 判定和理由，並註明「採用標準事先固定」
  - CLI：`python -m eval.acqpod.asr.report --baseline FILE --candidate FILE --name NAME --out FILE`，同時寫出 `.md` 和 `.json`（json 內含 `adopt` 和 `reasons`）。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_term_changes_lists_gained_and_lost`
  - `test_report_states_rule_1_decision`：WER 從 0.1000 降到 0.0960（降 0.4 點）時 `adopt` 為 True；關鍵詞少 1 個時為 False，理由裡有「答案關鍵詞少對 1 個」。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_asr_report.py`
- [ ] **Step 3: 實作 `report.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `feat(eval): ASR comparison report with the step 3 rule 1`

### Task 7: RAG 護欄規則（規則 2）

**Files:**
- Modify: `eval/acqpod/compare.py`
- Test: `tests/eval/test_compare.py`

**Interfaces:**
- Produces：
  - `guard(recall: str, correctness: str | None) -> Decision`：兩者都不是 `"worse"` 時回 `Decision("adopt", "guard")`；`correctness is None` 時回 `Decision("needs_answers", "guard")`；否則回 `Decision("keep", "guard")`。
  - CLI 多一個 `--rule retrieval|asr` 參數，預設 `retrieval`。用 `asr` 時改用 `guard`，報告標題寫「第 3 步 RAG 護欄」。

- [ ] **Step 1: 寫失敗的測試**（參數化）：
  - `("same","same")` → adopt
  - `("worse","same")` → keep
  - `("same","worse")` → keep
  - `("better", None)` → needs_answers
  - CLI 用 `--rule asr` 時，`comparison.json` 的 `decision.rule == "guard"`。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_compare.py`
- [ ] **Step 3: 實作。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `feat(eval): step 3 RAG guard rule in compare`

### Task 8: 跑實驗 1：initial_prompt、hotwords 重新轉錄（GPU）

**Consumes:** Task 1、2、3 的凍結檔。現有的 `eval.acqpod.asr.transcribe`。

- [ ] **Step 1: 釋放 GPU。** 執行 `ollama stop qwen3:8b`、`docker compose -p rag-demo stop worker`，並確認 `nvidia-smi` 裡沒有 Ollama。
- [ ] **Step 2: 轉錄。** `.\eval\docker_eval.ps1 -Gpu eval.acqpod.asr.transcribe --out-dir eval/results/03-asr/transcripts --variant prompt`，再對 `--variant hotwords` 跑一次。每個變體約 50 分鐘，中斷後重跑會從沒做完的那集接著做。
- [ ] **Step 3: 計分。** 對 `baseline`（`eval/results/02-baseline/transcripts`）、`prompt`、`hotwords` 各跑 `eval.acqpod.asr.score`，寫到 `eval/results/03-asr/scores/<variant>.json`。
- [ ] **Step 4: Commit。** 兩個變體的逐字稿、`timing.json`、三份 scores，訊息 `feat(eval): ASR experiment 1 transcripts and scores`。

### Task 9: 跑實驗 2、3（實驗 3 用 GPU）

**Consumes:** Task 4、5 的 CLI；Task 1、2、3 的凍結檔。

- [ ] **Step 1: 實驗 2。** `.\eval\docker_eval.ps1 eval.acqpod.asr.dict_correct --source eval/results/02-baseline/transcripts --out eval/results/03-asr/transcripts/dict`，再計分成 `scores/dict.json`。
- [ ] **Step 2: 實驗 3。** GPU 上不能有 ASR 在跑。stack 的 Ollama 開著時，執行 `.\eval\docker_eval.ps1 eval.acqpod.asr.llm_correct --source eval/results/02-baseline/transcripts --out eval/results/03-asr/transcripts/llm`，再計分成 `scores/llm.json`。27 集約 70 萬字，qwen3:8b 預計要數小時，可以續跑。
- [ ] **Step 3: Commit。** 兩個變體的逐字稿、`changes.json`、`stats.json`、scores，訊息 `feat(eval): ASR experiments 2 and 3 transcripts and scores`。

### Task 10: 規則 1、RAG 護欄、組合

**Consumes:** Task 6 的 `report` CLI；Task 7 的 `--rule asr`；第 1 步的 `build_index`、`rag.run`、`judge.score`；第 2 步的 `eval/results/02-baseline/`。

- [ ] **Step 1: 規則 1。** 對 `prompt`、`hotwords`、`dict`、`llm` 各跑 `eval.acqpod.asr.report`，以 baseline 為對照，寫到 `eval/results/03-asr/reports/<variant>.md`。
- [ ] **Step 2: 規則 2（只跑通過規則 1 的變體）。** 每個通過的變體依序做：
  1. `eval.acqpod.build_index --transcripts eval/results/03-asr/transcripts/<v> --collection acqpod_<v>`
  2. `eval.acqpod.rag.run --collection acqpod_<v> --out eval/results/03-asr/rag/<v>`（qwen3:8b，GPU）
  3. `eval.acqpod.judge.score eval/results/03-asr/rag/<v> --metrics all`（Groq；額度不夠時依 exit 3 的處理方式停下，回報使用者）
  4. `eval.acqpod.compare eval/results/02-baseline eval/results/03-asr/rag/<v> --rule asr --out eval/results/03-asr/reports/<v>-guard`
- [ ] **Step 3: 組合（規則 3）。** 有兩個以上變體通過規則 1 和 2 時，做組合：
  - 前處理一個（`prompt` 或 `hotwords`，取規則 1 結果較好的）
  - 後處理疊在它的輸出上（`dict_correct` 或 `llm_correct` 的 `--source` 指向前處理的目錄）

  組合也要重新跑 Step 1、2。只有一個通過時不做組合；都不通過時 **data_opt = baseline**。
- [ ] **Step 4: Commit。** reports、rag 結果、新的 scores，訊息 `feat(eval): step 3 rule 1, RAG guard and combinations`。

### Task 11: data_opt 結論與產品改動

- [ ] **Step 1: 寫 `eval/results/03-asr/README.md`。** 內容：
  - 每個實驗對照 baseline 的三個 ASR 指標，含 27 集合計、逐集數字、多對和少對的專有名詞
  - 通過規則 1 的變體的 RAG 護欄成對比較
  - 選定的 data_opt 和依據的規則，並註明「採用標準事先固定」
- [ ] **Step 2: 產品改動。**
  - data_opt 是 baseline：產品不改，跳到 Step 3。
  - data_opt 含實驗 2 或 3：把對應的處理接進 `app/tasks/speech_tasks.py` 的轉錄流程，轉錄之後、寫入之前執行，並用 TDD 加測試。
  - data_opt 含實驗 1：🧑 **停下來問使用者**產品上傳時集數標題要從哪裡來（spec：產品上傳的音檔沒有 metadata）。
- [ ] **Step 3: Commit 並回報使用者。** `feat(eval): step 3 data_opt decision`；回報選定的 data_opt、理由和各實驗的重點數字。

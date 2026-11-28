# acqpod 第 1c 步：RAGAS 評估管線 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 刪掉 span 評估；建好 RAGAS 評分（Groq `gpt-oss-120b` judge、三種快取、限流、分批、按 key 記額度）、成對 bootstrap 與採用規則；凍結題目排除名單；在 `acqpod_baseline` 上分批跑出第一份四指標 baseline。

**Architecture:**
- runner 用產品的 `retrieve` / `generate` 產生逐題的 contexts 和答案，寫成 `answers.jsonl`。
- scorer 讀 `answers.jsonl`，逐題查三種快取；沒命中的部分，用 RAGAS collections API 的 metric 依序 `await ascore()`，一次只送一個請求給 Groq judge。
- judge 的 `AsyncOpenAI` client 掛上 httpx 的 event hook：在 HTTP 層控制請求間隔、讀取每次回應的 token 用量。這不依賴 RAGAS 的內部實作。
- 每批開始前，用額度帳本（按 key 分開）確認當天的剩餘額度。
- 統計和採用規則是純函式，由 compare CLI 呼叫。
- 全部在 `rag-demo-worker` image 的一次性容器裡跑（`eval/docker_eval.ps1`）。

**Tech Stack:** Python 3.11、ragas（collections API，`==` 釘死，Task 4 決定版本）、openai（`AsyncOpenAI`，同上）、httpx、`BAAI/bge-small-en-v1.5`（透過 RAGAS 的 embeddings 介面）、numpy、pytest、Docker。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`：5.2、5.3、5.4、6 的 1c、9。白話說明：`docs/evaluation-statistics.md`。環境：`docs/environment-reference.md`。

## Global Constraints

- **測試和腳本都在 Docker 裡跑**（SAC 擋本機 Python）。以下用 `DTEST <path>` 代表：
  `docker run --rm -v "${PWD}:/src" -w /src --entrypoint bash rag-demo-worker -c "pip install -q pytest -r eval/requirements.txt; python -m pytest <path> -p no:cacheprovider"`
- **Judge**：`openai/gpt-oss-120b`，Groq 端點 `https://api.groq.com/openai/v1`。用 `openai.AsyncOpenAI` 加 `ragas.llms.llm_factory` 建立，**temperature 0**。key 從環境變數 `GROQ_API_KEY` 讀，絕不寫進檔案或 log。
- **RAGAS 用現行的 collections API**（`ragas.metrics.collections`、`ascore()`），不用 `ragas.evaluate()`、`RunConfig` 和 LangChain wrapper。
- **一次只送一個請求**：逐題、逐個 metric 依序 await，絕不用 `asyncio.gather` 並行。
- **免費版額度**：RPM 30、TPM 8,000、RPD 1,000、TPD 200,000。
- **Answer Correctness**：`weights=[0.75, 0.25]`（事實 F1、語意相似度）；語意相似度用 `BAAI/bge-small-en-v1.5`，固定不變。
- **Context Precision**：用有參考答案（`reference`）的版本，確切的類別名稱以釘死的版本為準。contexts 依名次排序。
- **快取 key 的組成**（spec 5.4）：

  | 快取 | key 的組成 |
  |---|---|
  | 檢索層 | 題目 + contexts + `human_answer` + judge id |
  | Faithfulness | 題目 + contexts + 答案 + judge id |
  | Answer Correctness | 題目 + 答案 + `human_answer` + judge id + embedding 名稱 |

  judge id = 模型名稱、RAGAS 版本、temperature、`reasoning_effort`。
- **bootstrap**：重抽 10,000 次、固定 seed、2.5/97.5 百分位。顯著進步是 CI 下限 > 0，顯著變差是 CI 上限 < 0。
- **答案生成**：qwen3:8b、temperature 0、seed 42（`get_llm(temperature=0.0, seed=42)`）。
- **不呼叫 Anthropic API。** 不要開 LangSmith tracing，容器裡不帶 `.env` 的其他變數。
- **`git add` 只加該任務列出的路徑。** 不加 `.agents/`、`.vscode/`、`CLAUDE.md`、`docs/agents/`、`skills-lock.json`、`eval/datasets/`。commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- **🧑 人工關卡**（Task 2、5、8）：停下來等使用者，不自行代答。

## Review Focus

1. **跑到一半被 429 或網路錯誤打斷**：不能把失敗寫成分數，也不能把 NaN 寫進快取。重跑時從快取接著做，已評的題目不再花額度。（Task 7：`test_error_stops_run_without_caching_and_rerun_resumes`）
2. **同一天換 key**：新 key 的額度從 0 算，舊 key 的紀錄保留；只存 key 的 hash。（Task 6：`test_ledger_tracks_keys_separately_and_never_stores_key`）
3. **排除名單裡的題目被送去評分**：會白花額度，摘要的 n 也會錯。（Task 7：`test_excluded_questions_are_never_sent`）
4. **contexts 順序或題目裡的非 ASCII 字元**（CSV 的 `‘` 引號）：同樣的輸入每次都要得到同一個 key；名次順序不同就是不同的 key。（Task 3：`test_keys_stable_for_unicode_and_sensitive_to_context_order`）
5. **生成的答案是空字串**：RAGAS 很可能回傳 NaN，要記成失敗、照常繼續下一題，不能讓整輪中斷。（Task 7：`test_nan_retried_once_then_recorded_as_failure`）

---

### Task 1: 刪除 span 評估，另存 12 題旗標

**Files:**
- Delete:
  - `eval/acqpod/evidence/`（`__init__.py`、`candidates.py`、`review.py`）
  - `eval/acqpod/rag/hit.py`
  - `tests/eval/test_evidence.py`、`tests/eval/test_evidence_review.py`、`tests/eval/test_hit.py`
  - `eval/results/01-setup/evidence/`
- Create: `eval/results/01-setup/exclusion_proposal.json`

**Interfaces:**
- Produces：`exclusion_proposal.json` 是一個 list，依 qid 排序，每筆格式如下：

  ```json
  {"qid": "q11", "question": "...", "human_answer": "...", "flags": ["ambiguous_wording"], "reason": "<草稿的 note>", "exclude": null}
  ```

- [ ] **Step 1: 刪除前先產生提案檔。** 用一次性指令從 `eval/results/01-setup/evidence/evidence_draft.json` 取出 `flags` 非空的題目，`note` 存成 `reason`，`exclude` 設 `null`，寫成 UTF-8、`ensure_ascii=False`、indent 2。這段指令不 commit。預期剛好 12 筆，qid 是 q11、q12、q15、q32、q37、q54、q57、q61、q62、q63、q69、q72。
- [ ] **Step 2: 刪除上面列的檔案**（用 `git rm -r`）。`eval/acqpod/rag/__init__.py` 先留著，Task 9 會用到。
- [ ] **Step 3: 確認沒有殘留的引用。** 在 `eval/`、`tests/`、`app/` 裡搜尋 `evidence`、`hit`，結果應該為空，只允許 Task 9 以後才會出現的新檔案。
- [ ] **Step 4: 跑測試。** `DTEST tests/`，預期全部 passed，測試數比 92 少掉被刪除的那幾個。
- [ ] **Step 5: Commit。**
  `git add -A eval/acqpod/evidence eval/acqpod/rag/hit.py tests/eval eval/results/01-setup`
  `git commit -m "refactor(eval): drop span-based evidence and hit scoring; keep the 12 flags as an exclusion proposal"`

### Task 2: 🧑 人工關卡：確認排除名單並凍結

**Files:**
- Create: `eval/acqpod/exclusions.py`、`tests/eval/test_exclusions.py`、`eval/acqpod/frozen/excluded.json`

**Interfaces:**
- Produces：
  - `freeze(proposal: list[dict]) -> list[dict]`：回傳 `exclude is True` 的題目，每筆含 `qid`、`flags`、`reason`。只要有任何一題的 `exclude` 不是 bool，就丟出 `ValueError`，訊息列出所有這樣的 qid。
  - `load_excluded(path: Path = FROZEN) -> frozenset[str]`，其中 `FROZEN = Path("eval/acqpod/frozen/excluded.json")`。
  - CLI：`python -m eval.acqpod.exclusions freeze`。讀提案檔，寫出 `FROZEN`。`FROZEN` 已存在時拒絕覆寫並報錯。

- [ ] **Step 1: 寫失敗的測試。**

  ```python
  def test_freeze_keeps_only_confirmed_exclusions():
      p = [{"qid": "q11", "flags": ["ambiguous_wording"], "reason": "r1", "exclude": True, "question": "", "human_answer": ""},
           {"qid": "q12", "flags": ["answer_not_unique"], "reason": "r2", "exclude": False, "question": "", "human_answer": ""}]
      assert freeze(p) == [{"qid": "q11", "flags": ["ambiguous_wording"], "reason": "r1"}]

  def test_freeze_rejects_undecided_and_names_them():
      p = [{"qid": "q11", "flags": [], "reason": "", "exclude": None},
           {"qid": "q15", "flags": [], "reason": "", "exclude": "yes"}]
      with pytest.raises(ValueError, match="q11.*q15"):
          freeze(p)

  def test_load_excluded_returns_qids(tmp_path): ...  # 寫 2 筆，讀回 frozenset({"q11", "q54"})
  ```

- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_exclusions.py`，預期 `ModuleNotFoundError`。
- [ ] **Step 3: 實作 `eval/acqpod/exclusions.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/eval/test_exclusions.py`
- [ ] **Step 5: Commit 工具。** `git add eval/acqpod/exclusions.py tests/eval/test_exclusions.py`，訊息 `feat(eval): exclusion freeze tool`。
- [ ] **Step 6: 🧑 停下來，交給使用者。** 告訴使用者打開 `eval/results/01-setup/exclusion_proposal.json`，逐題看 `question`、`human_answer`、`reason`，判斷旗標合不合理：合理的填 `"exclude": true`，不合理的填 `false`。不需要讀逐字稿，也不新增其他題目。使用者改完之前不往下做。
- [ ] **Step 7: 凍結。** `.\eval\docker_eval.ps1 eval.acqpod.exclusions freeze`。報錯時，把訊息原文交給使用者，不自己替使用者改內容。
- [ ] **Step 8: Commit。** `git add eval/results/01-setup/exclusion_proposal.json eval/acqpod/frozen/excluded.json`，訊息 `feat(eval): freeze user-confirmed question exclusions`。

### Task 3: 三種評分快取

**Files:**
- Create: `eval/acqpod/judge/__init__.py`、`eval/acqpod/judge/cache.py`、`tests/eval/test_judge_cache.py`

**Interfaces:**
- Produces：
  - `@dataclass(frozen=True) class JudgeId: model: str; ragas_version: str; temperature: float; reasoning_effort: str`
  - 三個 key 函式：
    - `retrieval_key(question: str, contexts: list[str], reference: str, judge: JudgeId) -> str`
    - `faithfulness_key(question: str, contexts: list[str], answer: str, judge: JudgeId) -> str`
    - `correctness_key(question: str, answer: str, reference: str, judge: JudgeId, embedding_model: str) -> str`
  - 每個 key 是 `sha256` 的 hex，輸入是 `json.dumps([kind, ...inputs, asdict(judge), ...], ensure_ascii=False)` 的 UTF-8 bytes。用 JSON 陣列是為了不會因為分隔符號而混淆欄位；`kind` 是 `"retrieval"`、`"faithfulness"` 或 `"correctness"`。
  - `class EvalCache`：
    - `__init__(self, path: Path = Path("eval/results/eval_cache.json"))`：檔案不存在就當成空的。
    - `get(self, key: str) -> dict[str, float] | None`
    - `put(self, key: str, scores: dict[str, float]) -> None`：任何分數是 NaN 就丟出 `ValueError`。寫入時先寫暫存檔，再 `os.replace`。
    - 存檔格式：`{key: {"scores": {...}, "scored_at": "<UTC ISO>"}}`。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_keys_stable_for_unicode_and_sensitive_to_context_order`：
    - 題目含 `‘` 時，同樣的輸入算兩次，key 相同。
    - contexts 從 `["a", "b"]` 改成 `["b", "a"]` 時，key 不同。
  - `test_each_key_changes_with_its_own_inputs`：
    - `JudgeId` 的 `ragas_version` 或 `reasoning_effort` 改變時，三種 key 都會變。
    - 答案改變時，`retrieval_key` 不變，另外兩種會變。
    - `embedding_model` 改變時，只有 `correctness_key` 會變。
  - `test_kinds_do_not_collide`：同樣的字串放進 `retrieval_key` 和 `faithfulness_key`，得到的 key 不同。
  - `test_cache_roundtrip_and_rejects_nan(tmp_path)`：
    - `put` 之後換一個新的 `EvalCache` 實例去 `get`，讀到同樣的分數。
    - `put` 的分數裡有 `float("nan")` 時，丟出 `ValueError`。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_judge_cache.py`
- [ ] **Step 3: 實作 `cache.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/eval/test_judge_cache.py`
- [ ] **Step 5: Commit。** `git add eval/acqpod/judge/__init__.py eval/acqpod/judge/cache.py tests/eval/test_judge_cache.py`，訊息 `feat(eval): three-key RAGAS score cache`。

### Task 4: 串接 Groq 與 RAGAS 設定（collections API）

**Files:**
- Create: `eval/acqpod/judge/groq.py`、`tests/eval/test_judge_groq.py`
- Modify:
  - `eval/requirements.txt`：加入 `ragas==<X>`、`openai==<Y>`
  - `.env.example`：加一行 `GROQ_API_KEY=`
  - `eval/docker_eval.ps1`：傳 `GROQ_API_KEY`、拿掉 `/judge` 掛載

**Interfaces:**
- Produces（全部在 `groq.py`）：
  - 常數：
    - `JUDGE_MODEL = "openai/gpt-oss-120b"`
    - `GROQ_BASE_URL = "https://api.groq.com/openai/v1"`
    - `REASONING_EFFORT = "low"`
    - `EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"`
  - `judge_id() -> JudgeId`：`ragas_version` 讀 `ragas.__version__`，temperature 是 0.0。
  - `key_fingerprint(api_key: str) -> str`：`sha256(api_key)` 的前 12 個 hex 字元。
  - `make_client(api_key: str, event_hooks: dict | None = None, transport: httpx.AsyncBaseTransport | None = None) -> AsyncOpenAI`
    - 設定是 `base_url=GROQ_BASE_URL`、`max_retries=6`（交給 openai client 依 `retry-after` 退避）、`http_client=httpx.AsyncClient(event_hooks=..., transport=...)`。
    - `transport` 只給測試用。
  - `make_judge(client: AsyncOpenAI)`：呼叫 `llm_factory(JUDGE_MODEL, client=client, ...)`，讓每個請求都帶 `temperature=0` 和 `reasoning_effort=REASONING_EFFORT`。參數怎麼傳以釘死的版本為準，由下面的測試驗證。
  - `make_embeddings()`：用 RAGAS collections API 接受的 embeddings 介面，包本機的 `EMBEDDING_MODEL`。
  - `make_metrics(judge, embeddings) -> dict[str, metric]`：key 是 `context_precision`、`context_recall`、`faithfulness`、`answer_correctness`。
    - Context Precision 用有 `reference` 的版本。
    - Answer Correctness 設 `weights=[0.75, 0.25]` 並傳入 embeddings。
  - CLI：`python -m eval.acqpod.judge.groq ping`。
    - 透過 `make_client` 送一個最小請求（`"Reply with OK"`），印出 model、token 用量和 key fingerprint。
    - 沒有 `GROQ_API_KEY` 時回傳 exit code 2，訊息請使用者去 `.env` 填入 key。

- [ ] **Step 1: 決定並釘死版本。**
  - 在 worker image 的一次性容器裡試裝最新的 `ragas` 和 `openai`，用 `dir(ragas.metrics.collections)` 和各 metric 的 `ascore` 簽名確認 API。
  - 選出同時符合這三個條件的最新版本：
    1. collections API 有 Context Precision（帶 `reference`）、Context Recall、Faithfulness、Answer Correctness，而且 Answer Correctness 可以設權重和 embeddings。
    2. `llm_factory` 能接 `AsyncOpenAI` client。
    3. `pip check` 沒有衝突，產品 image 裡的 `langchain-core==1.8.5` 沒有被升級或降級。
  - 任何一條做不到時，停下來回報使用者，不要改用舊的 `evaluate()` API。
  - 用 `==` 把版本寫進 `eval/requirements.txt`。在本 task 的 commit 訊息裡記下確切的類別名稱和 `ascore` 參數名稱。
- [ ] **Step 2: 寫失敗的測試**（不連網，用 `httpx.MockTransport` 攔下請求，回一個合法的 chat completion JSON）。
  - `test_every_request_carries_temperature_zero_and_reasoning_effort`：
    - 用 `make_client("k", transport=mock)` 加 `make_judge` 建 judge，呼叫一次 Faithfulness 的 `ascore`（參數照 Step 1 確認的名稱）。
    - mock 收到的每一個請求，JSON body 都要符合 `model == "openai/gpt-oss-120b"`、`temperature == 0`、`reasoning_effort == "low"`。
    - mock 的回應內容依該 metric 預期的格式給，能讓它解析成功就好，分數不檢查。
  - `test_requests_go_to_groq_base_url`：mock 收到的 URL 以 `https://api.groq.com/openai/v1/` 開頭。
  - `test_make_metrics_names_and_weights`：四個 key 都在，`answer_correctness` 的權重是 `[0.75, 0.25]`（屬性名稱以 Step 1 確認的為準）。
  - `test_fingerprint_hides_key`：`len(key_fingerprint("gsk_abc")) == 12`，而且 `"gsk_abc"` 不在結果裡。
  - `test_judge_id_uses_installed_ragas`：`judge_id().ragas_version == ragas.__version__`。
- [ ] **Step 3: 確認失敗。** `DTEST tests/eval/test_judge_groq.py`
- [ ] **Step 4: 實作 `groq.py`。** 如果 `llm_factory` 在這個版本會自己改 temperature，蓋掉 temperature 0，要找出它實際用來決定 temperature 的參數或方法，讓第一個測試通過。不能只在 client 上設值。
- [ ] **Step 5: 修改 `eval/docker_eval.ps1`。**
  - 從 repo 根目錄的 `.env` 只讀出 `GROQ_API_KEY=` 那一行，設成 `$env:GROQ_API_KEY`，再用 `-e GROQ_API_KEY` 傳進容器（只傳名稱，值不會出現在命令列）。
  - `.env` 沒有這行時不報錯，交給 `ping` 處理。
  - 拿掉 `$judge` 和 `-v ${judge}:/judge`。
  - 註解改成說明 Groq key 的傳法。
- [ ] **Step 6: 確認通過。** `DTEST tests/`，預期全部 passed。
- [ ] **Step 7: Commit。** `git add eval/acqpod/judge/groq.py tests/eval/test_judge_groq.py eval/requirements.txt .env.example eval/docker_eval.ps1`，訊息 `feat(eval): Groq gpt-oss-120b judge via RAGAS collections API (temperature 0)`，訊息內附上 Step 1 確認的 API 名稱。

### Task 5: 🧑 人工關卡：使用者填入 Groq API key

- [ ] **Step 1: 🧑 停下來，交給使用者。** 請使用者在 repo 根目錄的 `.env` 加上 `GROQ_API_KEY=<key>`，並提醒：
  - 不要 commit `.env`（它已在 `.gitignore`）。
  - `.env` 裡的 `LANGSMITH_TRACING` 不會被帶進評估容器。
- [ ] **Step 2: Ping。** 使用者回覆後，跑 `.\eval\docker_eval.ps1 eval.acqpod.judge.groq ping`。預期印出 `openai/gpt-oss-120b`、token 用量和 12 字元的 fingerprint。失敗時，把錯誤原文交給使用者。
- [ ] **Step 3: 更新 `docs/environment-reference.md` 第 5 節。** 拿掉「planned」，寫入實測的事實：ragas 和 openai 的版本、collections API 的確切類別名稱、key 怎麼進容器、ping 的指令與輸出範例。
- [ ] **Step 4: Commit。** `git add docs/environment-reference.md`，訊息 `docs(env): Groq judge verified`。

### Task 6: 額度帳本與限流

**Files:**
- Create: `eval/acqpod/judge/budget.py`、`tests/eval/test_judge_budget.py`

**Interfaces:**
- Consumes：Task 4 的 `make_client(api_key, event_hooks=...)`。
- Produces：
  - `@dataclass(frozen=True) class Limits: rpm: int = 30; tpm: int = 8000; rpd: int = 1000; tpd: int = 200000`
  - `class UsageLedger`：
    - `__init__(self, path: Path = Path("eval/results/groq_usage.json"), limits: Limits = Limits())`
    - `record(self, fp: str, tokens: int, now: datetime) -> None`：記一次請求。同時寫入當天合計（依 UTC 日期，存檔）和 60 秒滑動窗（只在記憶體）。
    - `used_today(self, fp: str, now: datetime) -> tuple[int, int]`：回傳（請求數、tokens）。
    - `can_start_batch(self, fp: str, est_requests: int, est_tokens: int, now: datetime, margin: float = 0.2) -> bool`：已用量加上預估量乘以 `(1 + margin)`，兩項都不超過每日上限才回 True。
    - `wait_seconds(self, fp: str, now: datetime, next_tokens: int) -> float`：取以下兩個等待時間的較大值；兩個都不會超過時回 0。
      - TPM：最近 60 秒的 tokens 加上 `next_tokens`，超過 `tpm` 的 90% 時，等到最舊的紀錄移出窗外。
      - RPM：最近 60 秒的請求數到達 `rpm` 的 80%（24 次）時，同樣等到最舊的紀錄移出窗外。
  - 存檔格式：`{fp: {"YYYY-MM-DD": {"requests": n, "tokens": n}}}`，不存 key 本身。
  - `class GroqMeter`：掛在 httpx 上的 event hook。
    - `__init__(self, ledger: UsageLedger, fp: str, clock: Callable[[], datetime], sleep: Callable[[float], Awaitable[None]] = asyncio.sleep)`
    - `async on_request(self, request)`：`await sleep(ledger.wait_seconds(fp, clock(), self.last_tokens))`，用上一次請求的用量當預估。
    - `async on_response(self, response)`：先 `await response.aread()`，從 JSON 的 `usage.total_tokens` 讀用量（429 或沒有 usage 的回應記 0 tokens，但請求數照記）。呼叫 `ledger.record`，再累加 `self.tokens`、`self.requests`，給 scorer 算每題的用量。
    - `hooks(self) -> dict`：回傳 `{"request": [self.on_request], "response": [self.on_response]}`。

- [ ] **Step 1: 寫失敗的測試**（時間都用固定的 `datetime`）。
  - `test_can_start_batch_respects_daily_tokens_with_margin`：
    - 已用 150,000 tokens 時，預估 40,000 會回 False，因為 40,000 × 1.2 = 48,000，加起來超過 200,000。
    - 預估 40,000 改成 `margin=0` 時，會回 True（剛好等於 190,000）。
  - `test_can_start_batch_respects_daily_requests`：已用 950 次時，預估 50 次會回 False。
  - `test_day_rolls_over_at_utc_midnight`：23:59 UTC 記 1 筆，隔天 00:01 的 `used_today` 是 `(0, 0)`。
  - `test_wait_for_tpm_and_rpm`：
    - 過去 60 秒記了 6,000 tokens，`next_tokens=2,000` 時，會回一個正數（會超過 7,200）。
    - 過去 60 秒有 24 次請求、tokens 很少時，也會回正數。
    - 等過了那段時間後，再查就回 0。
  - `test_ledger_tracks_keys_separately_and_never_stores_key(tmp_path)`：
    - 記錄 fp `"aaa"` 和 `"bbb"`，兩者的 `used_today` 各自獨立。
    - 重新載入後數字不變。
    - 存檔的文字只有 fp，沒有任何以 `gsk_` 開頭的字串。
  - `test_meter_records_usage_through_client(tmp_path)`：
    - 用 `make_client("k", event_hooks=meter.hooks(), transport=mock)` 送 2 個請求，mock 回應帶 `usage.total_tokens` 100 和 250。
    - 預期 `meter.tokens == 350`、`meter.requests == 2`、帳本當天是 `(2, 350)`。
    - 第二個請求之前，假的 `sleep` 收到的參數是 `wait_seconds` 的結果。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_judge_budget.py`
- [ ] **Step 3: 實作 `budget.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/eval/test_judge_budget.py`
- [ ] **Step 5: Commit。** `git add eval/acqpod/judge/budget.py tests/eval/test_judge_budget.py`，訊息 `feat(eval): per-key Groq usage ledger and request pacing via httpx hooks`。

### Task 7: RAGAS 評分器（分批、快取、續跑）

**Files:**
- Create: `eval/acqpod/judge/score.py`、`tests/eval/test_judge_score.py`

**Interfaces:**
- Consumes：
  - Task 3 的 `EvalCache` 和三個 key 函式
  - Task 4 的 `make_client`、`make_judge`、`make_embeddings`、`make_metrics`、`judge_id`、`key_fingerprint`、`EMBEDDING_MODEL`
  - Task 6 的 `UsageLedger`、`GroqMeter`
  - Task 2 的 `load_excluded`
  - Task 9 的 `answers.jsonl` 格式：每行 `{"qid", "question", "contexts": [{"rank", "source", "chunk_id", "text"}], "answer": str | null}`
- Produces：
  - 指標分組：
    - `RETRIEVAL = ("context_precision", "context_recall")`
    - `GENERATION = ("faithfulness", "answer_correctness")`
  - `EvaluateFn = Callable[[dict, tuple[str, ...]], tuple[dict[str, float], int, int]]`：輸入一題的 sample 和要算的指標，回傳（分數、tokens、請求數）。
    - sample 的欄位是 `user_input`、`retrieved_contexts`、`response`、`reference`。
    - 正式版 `ragas_evaluate_fn(api_key, ledger, fp)`：
      - 建一個 `GroqMeter`，用 `make_client(api_key, event_hooks=meter.hooks())` 加 `make_judge`、`make_metrics` 準備好四個 metric，整輪共用。
      - 每次呼叫時，對要算的指標**依序** `await metric.ascore(...)`，參數依 Task 4 Step 1 確認的名稱，從 sample 的欄位對應過去。
      - 用呼叫前後 `meter.tokens` 和 `meter.requests` 的差，當作這次的用量。
      - 同步的 `score_run` 用 `asyncio.run` 驅動它，或在整輪外面包一個 event loop，由實作者決定，但絕不並行。
  - `score_run(run_dir: Path, *, metrics: str, evaluate_fn: EvaluateFn, cache: EvalCache, ledger: UsageLedger, fp: str, judge: JudgeId, excluded: frozenset[str], references: dict[str, str], batch_size: int = 5, est_tokens_per_question: int = 15000, est_requests_per_question: int = 10, limit: int | None = None, now: Callable[[], datetime]) -> ScoreReport`
    - `metrics` 是 `"retrieval"` 或 `"all"`。
    - 依 qid 順序處理，`excluded` 裡的題目不處理。
    - 每批開始前呼叫 `ledger.can_start_batch`；不能開始就停下，`report.stopped_for_budget = True`。
    - 每題依三種 key 查快取，只對沒命中的分組呼叫 `evaluate_fn`。
      - 分組方式：檢索層一組；Faithfulness 和 Answer Correctness 各自一組。三組 key 不同，所以分開呼叫、分開快取。
      - 得到 NaN 就重試 1 次；仍是 NaN，就記進 `report.failures`（qid、指標），不寫入快取，繼續下一題。
      - `evaluate_fn` 丟出例外時，整輪立刻停止並把例外往外拋。已經寫進快取的題目保留。
    - 每題做完就 `cache.put`，並把該題的分數寫進 `run_dir/ragas.jsonl`（每次重寫整份檔案，內容是目前所有已評的題目）。
    - `est_tokens_per_question` 在這一輪量到至少 1 題後，改用實測平均值。
  - `@dataclass class ScoreReport: scored: list[str]; failures: list[tuple[str, str]]; stopped_for_budget: bool; tokens: int; requests: int; per_question_tokens: dict[str, int]`
  - `summarize(run_dir: Path, excluded: frozenset[str]) -> dict`：寫出 `ragas.json` 和 `ragas.md`。內容有：每個指標的平均值和 n、失敗清單、排除名單、judge id、embedding、weights、日期。
  - CLI：`python -m eval.acqpod.judge.score <run_dir> --metrics retrieval|all [--limit N] [--batch-size N]`
    - 從環境變數讀 key；缺少時回 exit code 2。
    - 因為額度停下時，印出已用和剩餘的 tokens 與請求數，exit code 3。
    - 跑完時呼叫 `summarize`。

- [ ] **Step 1: 寫失敗的測試**（用假的 `evaluate_fn` 和 `tmp_path`，不連網）。
  - `test_cache_hit_skips_evaluate`：同一份 `answers.jsonl` 跑兩次，第二次 `evaluate_fn` 被呼叫 0 次，`ragas.jsonl` 內容相同。
  - `test_retrieval_only_never_scores_generation`：`metrics="retrieval"` 時，`evaluate_fn` 收到的指標只有 `RETRIEVAL`。
  - `test_excluded_questions_are_never_sent`：`excluded={"q02"}` 時，`evaluate_fn` 從沒收到 q02 的 sample；`summarize` 的 n 少 1，排除名單裡列出 q02。
  - `test_nan_retried_once_then_recorded_as_failure`：
    - 答案是 `""`，假 fn 對 faithfulness 一直回 NaN。
    - 預期呼叫 2 次、`failures == [("q01", "faithfulness")]`、快取裡沒有 faithfulness 的 key、q02 照常評完。
  - `test_error_stops_run_without_caching_and_rerun_resumes`：
    - 假 fn 第 2 題丟出 `RuntimeError("429")`，`score_run` 拋出例外；快取裡只有第 1 題。
    - 換成正常的 fn 重跑，只會對第 2 題以後的題目呼叫。
  - `test_stops_before_batch_when_budget_short`：
    - 帳本已用 195,000 tokens、`est_tokens_per_question=15000`、`batch_size=5`。
    - 預期 `stopped_for_budget is True`、沒有呼叫 `evaluate_fn`。
  - `test_estimate_switches_to_measured_average`：
    - 假 fn 每題回報 1,000 tokens、`batch_size=1`、帳本已用 196,000。
    - 第 1 題評完後，預估改用 1,000，所以還能繼續開下一批。
  - `test_limit_scores_first_n`：`limit=2` 時只評 q01、q02。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_judge_score.py`
- [ ] **Step 3: 實作 `score.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`，預期全部 passed。
- [ ] **Step 5: Commit。** `git add eval/acqpod/judge/score.py tests/eval/test_judge_score.py`，訊息 `feat(eval): batched, cached, resumable RAGAS scorer`。

### Task 8: 成對 bootstrap、採用規則、比較 CLI

**Files:**
- Create: `eval/acqpod/stats.py`、`eval/acqpod/compare.py`
- Test: `tests/eval/test_stats.py`、`tests/eval/test_compare.py`

**Interfaces:**
- Consumes：Task 7 的 `ragas.jsonl`，每行 `{"qid", "context_precision", "context_recall", "faithfulness"?, "answer_correctness"?}`，缺少或 NaN 代表沒有分數。
- Produces：
  - `stats.py`：
    - `paired(old: dict[str, float], new: dict[str, float]) -> tuple[list[str], list[float], list[float], list[str]]`：只保留兩邊都有、而且不是 NaN 的 qid，依 qid 排序。最後一項是被丟掉的 qid。
    - `paired_bootstrap(old: list[float], new: list[float], n_resamples: int = 10_000, seed: int = 0) -> tuple[float, float, float]`：回傳（平均差、CI 下限、CI 上限）。長度不同或是空的就丟出 `ValueError`。
    - `verdict(lo: float, hi: float) -> str`：回 `"better"`（lo > 0）、`"worse"`（hi < 0）或 `"same"`。
  - `compare.py`：
    - `@dataclass class Decision: action: str; rule: str`，`action` 是 `"adopt"`、`"keep"` 或 `"needs_answers"`。
    - `decide(recall: str, precision: str, correctness: str | None) -> Decision`：參數是三個指標的 verdict，依 spec 5.2：
      1. recall 是 better，或 recall 是 same 而 precision 是 better，才可能採用。
      2. 這時 `correctness is None` 就回 `needs_answers`；correctness 是 worse 就回 `keep`（rule `"3"`）；其他情況回 `adopt`，rule 是 `"1"` 或 `"2"`。
      3. 都不成立時回 `keep`，rule `"4"`。
    - CLI：`python -m eval.acqpod.compare <old_run_dir> <new_run_dir> --out <dir>`。
      - 對每個指標算 `paired` 加 `paired_bootstrap` 加 `verdict`，再呼叫 `decide`。
      - 寫出 `comparison.json` 和 `comparison.md`。md 的內容有：每個指標的平均差、95% CI、CI 寬度、n、被丟掉的 qid、進步最多和退步最多的各 5 題、Decision 和依據的條號。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_bootstrap_constant_shift`：new = old + 0.1（20 題）時，平均差 ≈ 0.1，lo 和 hi 都 ≈ 0.1（誤差 1e-9 以內）。
  - `test_bootstrap_deterministic_by_seed`：同樣的 seed，結果完全相同。
  - `test_bootstrap_rejects_mismatched_or_empty`
  - `test_verdict_thresholds`：
    - `(0.01, 0.05)` → better
    - `(-0.05, -0.01)` → worse
    - `(-0.01, 0.05)` → same
    - `(0.0, 0.05)` → same（要嚴格 > 0 才算 better）
  - `test_paired_drops_missing_and_nan`：一邊缺 q03、另一邊 q04 是 NaN，兩題都被丟掉，並列在最後一項。
  - `test_decide_rules`（參數化）：

    | recall | precision | correctness | 預期 |
    |---|---|---|---|
    | better | same | None | `needs_answers` |
    | better | same | same | `adopt`，rule `"1"` |
    | same | better | same | `adopt`，rule `"2"` |
    | same | better | worse | `keep`，rule `"3"` |
    | worse | better | None | `keep`，rule `"4"` |
    | same | same | None | `keep`，rule `"4"` |

  - `test_compare_cli_writes_report(tmp_path)`：用兩份假的 `ragas.jsonl` 跑 CLI，`comparison.json` 含 `decision.action`，每個指標都有 `ci`，而且有 `dropped`。
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_stats.py tests/eval/test_compare.py`
- [ ] **Step 3: 實作。** bootstrap 用 `numpy.random.default_rng(seed)`，對差值陣列抽 `(n_resamples, n)` 的 index，算每列的平均，再取 2.5 和 97.5 的 `np.percentile`。
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `git add eval/acqpod/stats.py eval/acqpod/compare.py tests/eval/test_stats.py tests/eval/test_compare.py`，訊息 `feat(eval): paired bootstrap, adoption rule and comparison report`。

### Task 9: RAG runner（產生 contexts 和答案）

**Files:**
- Create: `eval/acqpod/rag/run.py`、`tests/eval/test_rag_run.py`

**Interfaces:**
- Consumes：
  - `app.services.rag_service.retrieve(question, k, collection_name)`、`generate(question, docs, llm)`
  - `app.db.vector_store.get_client`、`get_llm(temperature=0.0, seed=42)`
  - `eval.acqpod.dataset.load_questions`
- Produces：
  - `require_collection(client, name: str) -> int`：回傳點數。collection 不存在或點數是 0 時丟出 `ValueError`。不能透過 `get_vector_store` 檢查，因為它會自動建出空的 collection。
  - `run_questions(questions, retrieve_fn, generate_fn | None, k: int) -> list[dict]`：每題一筆，格式是 Task 7 的 `answers.jsonl`。
    - `source` 是集數名，取 metadata 的 `source_audio` 或 `source`，去掉副檔名。
    - `generate_fn is None` 時，`answer` 是 `null`。
  - CLI：`python -m eval.acqpod.rag.run --collection acqpod_baseline --out eval/results/<stage>/<run> [--no-generate]`
    - 寫出 `answers.jsonl` 和 `run.json`。`run.json` 記錄 collection、k、embedding、LLM、取樣參數、UTC 時間、git HEAD（取不到時是 null）。
    - 跑全部 80 題，排除名單由 scorer 處理。

- [ ] **Step 1: 寫失敗的測試。**
  - `test_require_collection_rejects_missing_and_empty`：假 client 有三種情況。
    - 不存在 → `ValueError`
    - 0 點 → `ValueError`
    - 1 點 → 回傳 1
  - `test_run_questions_records_ranked_contexts_and_answer`：
    - 用假的 retrieve 回兩個 `Document`，`metadata={"source_audio": "airbnb.mp3", "chunk_id": 3}`。
    - 預期 `contexts[0] == {"rank": 1, "source": "airbnb", "chunk_id": 3, "text": ...}`，`answer` 是假 generate 回傳的字串。
  - `test_no_generate_leaves_answer_null`
- [ ] **Step 2: 確認失敗。** `DTEST tests/eval/test_rag_run.py`
- [ ] **Step 3: 實作 `run.py`。**
- [ ] **Step 4: 確認通過。** `DTEST tests/`
- [ ] **Step 5: Commit。** `git add eval/acqpod/rag/run.py tests/eval/test_rag_run.py`，訊息 `feat(eval): RAG runner recording ranked contexts and fixed-sampling answers`。

### Task 10: 🧑 試跑 2 題，回報用量

- [ ] **Step 1: 產生 baseline 的答案。** 確認 stack 和 host 上的 Ollama 都在跑，接著執行 `.\eval\docker_eval.ps1 eval.acqpod.rag.run --collection acqpod_baseline --out eval/results/01-setup/baseline_run1`。預期有 80 行 `answers.jsonl`，每題 5 個 contexts。
- [ ] **Step 2: 試評 2 題。** 執行 `.\eval\docker_eval.ps1 eval.acqpod.judge.score eval/results/01-setup/baseline_run1 --metrics all --limit 2`。
- [ ] **Step 3: 🧑 回報使用者後停下。** 回報的內容：
  - 每題實際的請求數和 tokens，分成檢索層、Faithfulness、Answer Correctness 三種。
  - 這 2 題的四個分數，用來看結果合不合理。
  - 有沒有遇到 429。
  - 以這次的實測估算：
    - 一輪排除後的題目要多少 tokens、多少次請求
    - 用免費額度要幾天，或要幾把 key
    - 合理的 `--batch-size`

  使用者決定要繼續、換 key 或升級付費之前，不往下做。

### Task 11: 第 2 步：分批跑完 baseline，寫結論

- [ ] **Step 1: 分批評分。** 重複執行 `.\eval\docker_eval.ps1 eval.acqpod.judge.score eval/results/01-setup/baseline_run1 --metrics all --batch-size <Task 10 定的值>`。
  - exit code 3（額度不夠）時，把印出的已用和剩餘額度交給使用者，等使用者換 key 或等到隔天，再用同樣的指令續跑。
  - 其他錯誤時，把訊息原文交給使用者。
- [ ] **Step 1b: 移到第 2 步的目錄。** 評分跑完後，用 `git mv`（或還沒追蹤時直接移動）把 `eval/results/01-setup/baseline_run1` 移到 `eval/results/02-baseline/`（spec 第 2 步）。快取的 key 只看內容，不受路徑影響。以下步驟的路徑都改用新目錄，README 寫在 `eval/results/02-baseline/README.md`，1a–1c 的結論仍寫在 `eval/results/01-setup/README.md`。
- [ ] **Step 2: 確認完整。** `ragas.json` 涵蓋所有沒被排除的題目；有失敗的話，列出 qid 和指標。
- [ ] **Step 3: 寫 `eval/results/01-setup/README.md`。**
  - 1a、1b 的結論：turbo 上線、27 集轉錄 49.5 分鐘、4445 個 chunk。
  - 1c 的結論：
    - 四個指標的 baseline 平均值和 n
    - 排除名單和理由
    - RAGAS 和 openai 的版本、judge 設定（model、temperature 0、`reasoning_effort`）、embedding、權重
    - 這一輪實際花了多少 Groq 用量
  - 已知限制（spec 5.2、5.4）：
    - judge 沒有驗證、沒有做穩定性檢查（temperature 0 仍可能不完全一樣）
    - 沒有保留測試集
    - 索引只有 27 集
- [ ] **Step 4: Commit。**
  - `git add eval/results/01-setup/baseline_run1 eval/results/01-setup/README.md eval/results/eval_cache.json eval/results/groq_usage.json`
  - 訊息 `feat(eval): RAGAS baseline on acqpod_baseline`
  - 這些檔案含 Kaggle 的題目和逐字稿內容，push 到公開 remote 前要先問使用者。

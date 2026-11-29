# acqpod Speech RAG 評估與優化：設計文件

日期：2026-11-28
狀態：**已核准（2026-11-28，RAGAS 修訂版）**。評估指標改成 RAGAS（第 4b 節），影響 5.2–5.4、1c、第 2 步、第 3 步和第 7 步。1d（模型選型）已由使用者取消。前一版是 2026-11-28 核准的 span 版，見 git 歷史（commit `69ebea7`）；更早的 `2026-11-28-acqpod-rag-eval-design.md` 已刪除。

統計方法的白話說明見 [docs/evaluation-statistics.md](../../evaluation-statistics.md)，這份要依本次修訂同步更新，見第 9 節。環境問題一律以 `docs/environment-reference.md` 為準。

## 1. 目的

這個 repo 是一個 speech RAG 系統：音檔經 ASR 轉成逐字稿，切段後建成 Qdrant 混合索引，再由 LLM 回答問題。

這個專案用 Acquired Podcast 資料集，以**可信的指標**呈現一系列優化的成效。80 題 QA 對應的 27 集音檔全部經過產品的 ASR 才進索引。從 baseline 開始，依序做 ASR 優化、retrieval 優化，最後做 generation 優化。

題目只有 80 題，誤差不小，所以每一步都逐題成對比較並做統計檢定，**避免把運氣當成改善**。

## 2. 目標、非目標、反目標

**目標**
- 完成 baseline → data_opt → retrieval_opt → generation 的優化鏈，每一步都有成對比較和檢定。
- 量化 ASR 帶來的誤差（WER、專有名詞、答案關鍵詞），並用 3 個前處理與後處理實驗改善。

**非目標**
- 不做文字匯入端口。產品只能上傳音檔，評估也只用 ASR 產生的逐字稿建索引。
- 不用 200 集原生逐字稿建索引。原生逐字稿只當 ASR 的 ground truth（算 WER 等）。
- 不追求排行榜分數，也不和 GPT-4 參考成績做嚴格比較（它的評分方式不明）。
- 不做人工證據標註（span），也不驗證 judge，理由見第 4b 節和 5.4。

**反目標**（技術上可行，但會讓這個專案失敗）
- 看完結果才剔除題目、調整門檻、改主指標或改 RAGAS 權重。
- 用評分的標準答案（27 集的參考逐字稿、`human_answer`）去建構優化本身，例如從參考稿抽專有名詞字典。這等於偷看答案。`human_answer` 只能進評分，不能進 RAG 的任何一個環節。
- 結果不顯著卻宣稱有改善。

## 3. 事實與限制

**資料**（位於 `eval/datasets/`，依 Kaggle 授權不公開；git 只追蹤 `eval/datasets/acqpod/README.md`，資料說明寫在其中）
- `acquired-qa-evaluation.csv`：80 題、27 集，**編碼是 Mac Roman**。欄位有：
  - `question`、`human_answer`
  - GPT-4 無逐字稿與有逐字稿的答案各一組，各自帶 `CORRECT`/`INCORRECT` 標籤
  - `quality_rating_for_answer_with_transcript`（1–5）、`post_url`、`file_name`

  題目和 `human_answer` 由學生撰寫，標籤由誰評定不明（[資料集說明](https://www.harrywang.me/blog/acquired)）。
- `acquired-individual-transcripts/…/`：200 集原生逐字稿，每集一個 txt，UTF-8。
- `acquired_metadata.csv`：集數 metadata。部分集數的 `blog_title` 是爬蟲留下的 "Related Episodes"，這種情況改用 `post_title`。
- `audio/<file_name>.mp3`：27 集都已下載，檔名是小寫的 QA `file_name`，共 75.5 小時、4.1 GB。由 `eval/acqpod/download_audio.py` 從 Acquired RSS feed 取得。
- 下載的音檔裡的贊助廣告和參考逐字稿裡的不同，所以 ASR 稿會有對不上參考稿的區段。

**硬體與環境**
- RTX 5060 8 GB、32 GB RAM、Windows 11。SAC 會擋本機 Python 的 GPU 和部分 .pyd，所以**測試、benchmark 和計分腳本一律在 Docker 裡跑**（worker image）。
- qwen3:8b（Ollama，在 host）和 ASR 共用同一張 8 GB 顯卡，評估時要輪流用，不能同時跑。
- turbo ASR 實測：27 集 75.5 小時，轉錄 49.5 分鐘（`eval/results/01-setup/`）。

**Judge（外部 API）**
- Groq 上的 `openai/gpt-oss-120b`，API key 放在 `.env` 的 `GROQ_API_KEY`，不 commit。
- 題目、`human_answer`、ASR 稿 chunk 和生成的答案都會送到 Groq。這個做法是使用者決定的，Kaggle 授權由使用者自行確認。
- Groq 免費額度（官方表，[rate limits](https://console.groq.com/docs/rate-limits)）：每分鐘 30 次請求、8K tokens；每天 1K 次請求、200K tokens。實際額度以帳號 console 為準。粗估 RAGAS 每題要 8–10 次呼叫，所以免費額度跑一輪 80 題要好幾天。runner 必須單執行緒、限流、分批、續跑（見 5.4）。使用者可以換 key 繼續跑；要不要升級付費版由使用者決定。
- **不呼叫 Anthropic API。**

**現有 RAG**（`app/`）
- 檢索：Qdrant 混合檢索（`bge-small-en-v1.5` dense 加 BM25 sparse，RRF 融合），`RAG_TOP_K=5`。
- 切段：`RecursiveCharacterTextSplitter`，`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20`，可從 `.env` 調整。
- 生成：Ollama 上的 `qwen3:8b`，`num_ctx=8192`，`reasoning=False`。
- 匯入：上傳音檔後由 Celery task（`app/tasks/speech_tasks.py`）做轉錄，再呼叫寫入函式切段並寫入 collection。ASR 已換成 GPU 上的 faster-whisper turbo（1a 已完成）。

**已有的評估程式**（`eval/acqpod/`）
- 保留：
  - `dataset.py`：27 集、q01–q80、讀參考稿
  - `build_index.py`、`asr/transcribe.py`：轉錄與建索引
  - `asr/metrics.py`、`asr/glossary.py`、`asr/decide.py`、`asr/freeze_regions.py`、`asr/score.py`：第 3 步用，後兩個要擴充成 27 集
- **刪除**：`evidence/`（candidates、review）、`rag/hit.py`，以及對應的測試 `test_evidence.py`、`test_evidence_review.py`、`test_hit.py`。見第 9 節。

## 4. 做法：評估怎麼接上產品

| 做法 | 說明 | 取捨 |
|---|---|---|
| **A. 直接呼叫 app 程式碼（採用）** | 把 `speech_tasks` 拆成「轉錄」和「逐字稿 → 切段 → 寫入指定 collection」兩個函式，Celery task 依序呼叫兩者。評估腳本 import 同樣的函式：每個 ASR 變體轉錄一次、逐字稿存檔，再建成該變體專屬的 collection。retrieval 實驗重複使用存好的逐字稿 | 測的就是產品，優化成功直接就是產品的改進；ASR 不用為每個 retrieval 設定重跑。測不到 API 和 Celery 外層的延遲 |
| B. 黑箱上傳 mp3 給運行中的 API | 用 HTTP 上傳音檔 | 最接近使用者操作，但每換一個設定都要重跑 27 集 ASR（約 50 分鐘），第 4 步大量比較會太慢 |
| C. 另寫獨立的 pipeline | 不依賴 app 的程式碼 | 實驗自由，但測的不是產品，結果還要移植回 app |

**使用者選 A。** 拆出來的「寫入」函式只是程式內部的介面，不對外開放成文字上傳端口。第 7 步以後量延遲和 cache 時，再加上 B 的黑箱測試。

## 4b. 做法：評估指標

| 做法 | 說明 | 取捨 |
|---|---|---|
| **甲. RAGAS + 外部 judge（採用）** | 用 RAGAS 評四個指標：Context Precision、Context Recall、Faithfulness、Answer Correctness，judge 是 Groq 上的 `gpt-oss-120b`。參考答案用 `human_answer` | 不需要人工標證據，也不會因為漏標而低估分數；四個指標涵蓋檢索和生成。代價是每輪都要付 API 用量，分數是連續值，judge 本身有雜訊而且沒有經過驗證 |
| 乙. 原生逐字稿上的證據 span 加 token 覆蓋率（前一版，廢除） | LLM 起草 span，使用者確認後凍結，用 hit@k、MRR 加 McNemar | 確定、免費，但使用者沒讀過逐字稿，沒辦法確認「有沒有漏掉的替代位置」。漏標會讓命中被低估，而且完全沒有 Precision |
| 丙. span 加 pooling | 前 5 名裡沒涵蓋任何 span 的 chunk 交給 judge 判斷，有答案的補成新 span | 判斷量比甲少，但標註會一直變，和「先凍結再比較」衝突 |

**使用者選甲**，span、candidates 和相關的指標一律廢除。

## 5. 跨步驟的規則

### 5.1 檔案與 commit
- 評估程式放 `eval/`，每步的結果（逐題 JSONL、摘要 JSON、摘要 Markdown 表）放 `eval/results/<stage>/`。
- 資料集說明寫在 `eval/datasets/acqpod/README.md`，環境問題寫在 `docs/environment-reference.md`，不要混寫。
- ASR 逐字稿（每個變體 27 個 txt）是後續步驟的輸入，commit 進結果目錄，之後不用重跑 ASR。
- **每一步做完都 commit**，包含程式、結果和結論。工作在 git worktree 裡進行，commit 到該 worktree 的分支（目前是 `speech-rag-start-plan`）。

### 5.2 統計方法與採用規則
- **成對比較**：每一步都用同一組題目逐題比較前後兩版。每個指標逐題算「新版減舊版」，列出差距最大的進步題和退步題。
- **檢定**：四個 RAGAS 指標都是 0–1 的連續分數，一律用**成對 bootstrap**。對題目重抽 10,000 次（放回抽樣、固定 seed），每次算逐題差的平均，取 2.5 和 97.5 百分位當 95% 信賴區間。**顯著水準 5%**，實驗前定好。
  - 「顯著進步」是 CI 下限 > 0；「顯著變差」是 CI 上限 < 0。
  - McNemar 不再使用。
- **採用規則**（原為第 4 步的 retrieval 優化而定；2026-11-29 第 4 步改用第 4 步一節的規則，不要求顯著。這組規則保留給之後需要顯著的比較）：
  1. **Context Recall** 顯著進步 → 採用。
  2. Context Recall 沒有顯著差異，但 **Context Precision** 顯著進步 → 也採用。
  3. 以上兩種都要求 **Answer Correctness 沒有顯著變差**。
  4. 都不成立時，**選比較簡單的版本**（例如打平就保留原版）。
  - 報告要寫明是依哪一條採用的。
  - 第 3 條只在第 1 或 2 條成立時才要檢查，所以只有過了第 1 或 2 條的候選，才需要產生答案並跑生成端指標。
  - 第 3 步（ASR）另有混合規則，見第 3 步。
  - Faithfulness 每次有產生答案都會計算並報告，但不進採用規則。
- 每份比較報告都寫出各指標差的 CI 寬度，提醒「不顯著不代表沒效」。
- **評分失敗的題目**：RAGAS 解析失敗時會回傳 NaN。runner 先重試；仍是 NaN 時，該題在這次比較中兩版都不計，並把題號和指標列在報告裡。
- **已知限制**（報告要寫明）：
  - 所有選擇都用同一組題目，沒有保留測試集，最終數字會稍微樂觀。
  - 索引只有 27 集，干擾比 200 集少，Context Recall 的絕對數字可能偏高。
  - Judge 沒有經過驗證，也沒做穩定性檢查（見 5.4）。

### 5.3 題目篩選（第 1 步完成，第 2 步之前凍結）
- 起點是前一版證據草稿裡的 **12 題旗標**。這些旗標由 LLM 起草，每題附理由：
  - `ambiguous_wording`：q11、q32、q57、q63、q72
  - `answer_not_unique`：q12、q37、q61、q69
  - `answer_not_in_transcript`：q15、q54、q62
- 旗標和理由先另存成 `eval/acqpod/frozen/excluded.json`（qid、旗標、理由），再刪除證據草稿。
- **使用者逐題看理由**，判斷這個旗標合不合理。合理的排除，不合理的移出名單、留下計分。使用者不必讀逐字稿，也不新增其他旗標。
- 確認後凍結。排除的題目不改寫，在每份報告裡分開列出（名單和理由）。**排除名單在第 2 步開始前凍結，之後不再動**。
- 前一版的「重複 3 次量 judge 穩定性、不穩定的題目也排除」**取消**（見 5.4）。

### 5.4 RAGAS 評分
- **框架**：RAGAS，版本用 `==` 釘死在 requirements 裡，記錄在每份結果中。
  - 用 RAGAS **現行建議的 collections API**：metric 從 `ragas.metrics.collections` 匯入，judge 用 `llm_factory` 建立，逐題呼叫 metric 的 `ascore()`。
  - 不用舊的 `ragas.evaluate()`、`RunConfig` 和 LangChain wrapper，它們在 0.4 版標為棄用（[文件](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/answer_correctness/)）。
  - 釘的版本裡，collections API 必須有本節的四個 metric，而且 Answer Correctness 要能設定權重。做不到時停下來回報使用者。
- **Judge LLM**：Groq 的 `openai/gpt-oss-120b`，**temperature 0**，`reasoning_effort` 固定一個值（由實作者決定、寫明）。
  - 如果 RAGAS 某些指標會在內部自己改 temperature 或做多次取樣，實作者要查證並鎖定，讓所有呼叫都用 temperature 0。
- **四個指標的輸入**（contexts 是該題檢索到的前 `RAG_TOP_K` 個 chunk 文字，依名次排序）：

  | 指標 | 誰算 | 輸入 |
  |---|---|---|
  | Context Precision（用參考答案的版本） | judge | 題目、contexts、`human_answer` |
  | Context Recall | judge | 題目、contexts、`human_answer` |
  | Faithfulness | judge | 題目、contexts、生成的答案 |
  | Answer Correctness | judge 算事實 F1，embedding 算語意相似度 | 題目、生成的答案、`human_answer` |

- **Answer Correctness**：等於 0.75 × 事實 F1 + 0.25 × 語意相似度（RAGAS 預設權重，實驗前固定）。
  - **事實 F1**：judge 把答案和 `human_answer` 拆成陳述，分成 TP、FP、FN，F1 = TP / (TP + 0.5 × (FP + FN))。
  - **回答拆不出陳述時，事實分數算 0**（只在參考答案有陳述時適用）。
    - RAGAS 0.4.4 原本在這種情況把事實分數設成 1.0（「assume perfect match」）。qwen 的拒答常常拆不出陳述，所以同一句拒答有時拿約 0.87、有時拿約 0.12。
    - 修正後的分數等於 RAGAS 分數減 0.75，只剩語意相似度的部分，不必再呼叫 judge。快取存 RAGAS 原始分數，`ragas.jsonl` 另外記在 `answer_correctness_ragas`（`eval/acqpod/judge/refusal_fix.py`）。
    - **事後修訂（2026-11-29，使用者決定）**：這是看到第 3 步護欄的分數後才加的，套用到 baseline 和所有變體。
  - **語意相似度**：用本機的 `bge-small-en-v1.5` 算。這個模型**固定不變**，就算第 4 步換了檢索用的 embedding 也一樣，評分標準才不會跟著被比較的東西變。
- **只有檢索端的比較**（例如第 1、2 條還沒過的 retrieval 候選）只跑 Context Precision 和 Context Recall，不產生答案。
- **快取**：存在本地的 `eval_cache.json`，分三種 key：

  | 快取 | 涵蓋的指標 | Hash 的輸入 |
  |---|---|---|
  | 檢索層 | Context Recall、Context Precision | 題目 + contexts 列表（依名次） + `human_answer` + judge 模型名稱 |
  | 生成層 Faithfulness | Faithfulness | 題目 + contexts 列表（依名次） + 生成的答案 + judge 模型名稱 |
  | 生成層 Answer Correctness | Answer Correctness | 題目 + 生成的答案 + `human_answer` + judge 模型名稱 + embedding 模型名稱 |

  - 以上三種 key 由使用者定義。**實作者的提議**：三種 key 都再加上 RAGAS 版本、temperature、`reasoning_effort`，因為升級 RAGAS 會改變評分 prompt，舊分數不該被沿用。
  - Hash 命中就直接沿用分數，不再呼叫 Groq。
- **串接 Groq**：
  - 用 `openai` 套件的 `AsyncOpenAI` client，指向 Groq 的 OpenAI 相容端點（`https://api.groq.com/openai/v1`），key 從 `.env` 的 `GROQ_API_KEY` 讀。
  - 再用 RAGAS 的 `llm_factory` 建成 judge，model 設 `openai/gpt-oss-120b`。
  - temperature 0 和 `reasoning_effort` 要真的出現在送給 Groq 的每個請求裡，實作時要驗證。
- **速率限制**：依 Groq 免費版設計（RPM 30、RPD 1K、TPM 8K、TPD 200K）。
  - **一次只送一個請求**：逐題、逐個 metric 依序 await，不並行。RAGAS 舊的 `evaluate()` 預設會開 16 個並行請求，在免費版上會在一秒內撞到 8K TPM 上限，所以不用它。
  - 請求之間依 RPM 和 TPM 控制間隔。遇到 429 時，依 Groq 回傳的等待時間退避後重試。
- **分批執行**：80 題分成多批，一次跑一批。目的是**絕不在跑的過程中撞上單日 200K tokens 或 1K 次請求的上限**。
  - runner 從 Groq 回應的 usage 累計當天已用的 tokens 和請求數，按 key 分開記錄。只存 key 的 hash，不存 key 本身。
  - 每批開始前，用已量到的每題平均用量加上安全餘裕，估算這批要花多少。剩餘額度不夠就不開始，先停下來告訴使用者已用和剩餘的額度。
  - 使用者可以換一把 key（改 `.env`）再續跑，也可以等隔天額度重置。
- **續跑**：每題評完就寫入快取，中斷、換 key 或隔天重跑，都會從快取接著做，不重複花費額度。
- **紀錄**：每次評分記錄日期、RAGAS 版本、judge 模型與參數、embedding 模型、權重。逐題分數存進結果目錄。
- **不做 judge 驗證**（使用者決定）：不和資料集的 GPT-4 標籤比對，直接相信 RAGAS 和 `gpt-oss-120b`。
- **不做穩定性檢查**（使用者決定）：judge 設 temperature 0，不重複評分。
  - 已知風險：temperature 0 在 Groq 上不保證每次結果完全一樣。
  - 快取讓相同的輸入不會被重評，所以雜訊只出現在輸入真的改變的題目上。報告要列為已知限制。
- **答案生成固定化**：評估產生答案時，生成 LLM 設 temperature 0、固定 seed，讓前後版本的差異只來自被改動的部分。產品本身的取樣設定不變。

## 6. 執行步驟

### 第 0 步：ASR 模型選型（已完成）
在 Qualcomm 前 20 分鐘比較三個模型，選定 **openai/whisper-large-v3-turbo**（WER 11.78%、專有名詞 105/111、RTFx 92.3、峰值 VRAM 5335 MiB，三項都最好或足夠）。

執行方式：faster-whisper 1.2.1 的 `BatchedInferencePipeline`，模型 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，batch size 16、fp16、`language="en"`。完整比較與指標定義在 `eval/results/00-asr-selection/README.md`。

### 第 1 步：產品 ASR 換 turbo、評估指標

**1a. 產品 ASR 換成 turbo，並拆出評估要用的函式**（已完成）
- `speech_tasks.py` 改用第 0 步的 turbo 設定，在 GPU 上跑。Celery task 拆成兩個函式，依序呼叫（第 4 節做法 A）：
  - **轉錄**：接受選填的 `initial_prompt` / `hotwords`
  - **寫入**：寫入指定的 collection
- 已知限制：worker 的 turbo 和 host 上的 qwen3:8b 共用 8 GB 顯卡，見 `docs/environment-reference.md`。

**1b. 27 集 baseline 逐字稿與索引**（已完成）
- 27 集的 baseline turbo 逐字稿已存進結果目錄，也已建成 `acqpod_baseline` collection（4445 個 chunk）。

**1c. 評估管線（RAGAS）**
1. **串接 Groq**：依 5.4 用 `AsyncOpenAI` 加 `llm_factory` 寫好 Groq judge 的設定，在 `.env.example` 加上 `GROQ_API_KEY=` 的空白欄位。
2. 🧑 **人工關卡：使用者在 `.env` 填入 Groq API key**。填好前不往下做。填好後，送一個最小請求確認 key 和 model 可用。
3. 建立 5.4 其餘的部分：`bge-small-en-v1.5` 語意相似度、三種快取、一次一個請求、限流、分批、按 key 記錄額度、續跑。
4. **用 1–2 題試跑**，量出每題實際的請求數和 token 數，回報給使用者，並估算一輪要幾批、幾天（或幾把 key）。
- 完成 5.2 的成對 bootstrap 工具。
- 完成 5.3 的題目篩選並凍結。

### 第 2 步：speech RAG baseline
- 用 1b 的逐字稿（**不做任何修飾**）、現有模型（`bge-small-en-v1.5`、`qwen3:8b`，使用者決定不另做模型選型）和現有預設參數跑完整個 RAG，得到 **baseline**。
- 用 1c 的 runner 產生 80 題的 contexts 和答案，再用 5.4 的 RAGAS 評分分批算四個指標，排除 5.3 凍結的題目。
- 結果放 `eval/results/02-baseline/`，是第 3、4 步所有比較的起點。

### 第 3 步：ASR 驗證與前處理、後處理優化 → data_opt
- **ASR 指標**（ground truth 是 27 集的原生逐字稿）：
  1. **WER**：沿用現有正規化（小寫、去標點、去 um/uh 等口頭語、去講者標籤、去開頭免責聲明），**不改用 Whisper 的 `EnglishTextNormalizer`**。
     - **排除區段固定化**：用 baseline 找出「連續 ≥ 30 字對不上」的區段**一次**，以參考稿的字詞位置記錄，使用者確認是廣告或片頭片尾後凍結，所有實驗共用。審查表每段附參考稿和轉錄稿的開頭文字。
  2. **專有名詞召回**：參考稿中「首字母大寫、不在句首」的詞，排除 I 系列詞和排除區段內的詞，看 ASR 稿有沒有出現；報 unique 和 occurrence 兩種。
  3. **答案關鍵詞召回**：從 80 題的 `human_answer` 抽關鍵詞（只看 `human_answer`，不看逐字稿），LLM 先起草、**使用者確認後凍結**。分別算關鍵詞在原生逐字稿和 ASR 稿中的出現比例，差距就是 ASR 造成的損失。
     - **比對方式**：
       - 數字寫法統一：英文數字轉成阿拉伯數字，去掉千分位和尾巴的 .00。凍結前就加上了。
       - 忽略字與字之間的空格，例如 `Mac OS` 和 `macOS` 視為同一個詞。
       - WER 和專有名詞的正規化不受影響。
     - **事後修訂（2026-11-29，使用者決定）**：「忽略空格」是看到第一輪規則 1 結果後才加的。
       - 起因：實驗 1 的兩種給法都只因為 q51 的 `Mac OS` 被寫成 `macOS`，就被判定少對 1 個關鍵詞。
       - 修訂套用到所有變體。
       - 同時修正了數字正規化會誤改一般字的問題（`OS` 被改成 `0`）。
       - 第 3 步的報告要同時列出修訂前和修訂後的判定。
- **3 個優化實驗**：
  1. 前處理：faster-whisper 的 `initial_prompt`、`hotwords` 兩種給法，提示該集標題和常見專有名詞；各重新轉錄 27 集一次。
  2. 後處理：專有名詞字典校正（字形相近比對替換）。
  3. 後處理：qwen3:8b 參考專有名詞清單校正轉錄稿；字數變化超過 5% 的段落退回原文。
- **防止偷看答案**：專有名詞清單和提示詞只能來自 `acquired_metadata.csv` 或 27 集以外 173 集的逐字稿，不能來自這 27 集的參考逐字稿或 `human_answer`。
- **採用規則**（實驗前固定）：
  1. **ASR 指標決定**，以 27 集合計判斷：WER 下降 ≥ 0.3 個百分點，**或**專有名詞 unique 多對 ≥ 2 個；**而且**沒有變差：WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
  2. **RAG 指標當護欄**：通過第 1 條的變體，用它的逐字稿建 collection 跑 RAG，**Context Recall 和 Answer Correctness 都不能比 baseline 顯著變差**（成對 bootstrap）。沒通過第 1 條的不用跑 RAG。
  3. 多個變體通過時可以組合（例如前處理加後處理），組合也要重新過第 1、2 條。都不通過時 **data_opt = baseline**。
  - 理由：ASR 的小改善在 80 題上幾乎不可能讓 RAG 指標顯著變好，只看 RAG 會把所有實驗判成沒效；只看 ASR 又不保證 RAG 沒變差。
- **報告**：每個實驗對照 baseline 報三個 ASR 指標（27 集合計、逐集數字、多對與少對的專有名詞清單）。通過第 1 條的再加 RAG 護欄的成對比較。註明採用標準是事先固定的。
- **產品改動**：被採用的處理接進產品的轉錄流程。實驗 1 需要集數標題，但產品上傳的音檔沒有 metadata；若實驗 1 被採用，輸入方式另外和使用者決定。

### 第 4 步：retrieval 策略優化 → retrieval_opt

**修訂（2026-11-29，使用者決定）**：策略清單、變體和採用規則都已定案。不再要求統計上顯著進步，取代 5.2 對第 4 步的採用規則。問題分析和策略的取捨記錄在 `docs/acqpod-experiment-findings.md` 的 retrieval_opt。

- **目標**：Context Recall（CR）和 Context Precision（CP）提升，同時保持 Answer Correctness（AC）。只做邏輯上合理的策略實驗，不追求顯著。
- **限制**：
  - 策略最後要放進產品，所以只試產品負擔得起的策略。上傳時不能每個 chunk 都呼叫 LLM，提問時也不能多呼叫一次 LLM。
  - 策略寫進產品程式（`app/` 的切段和檢索函式），用設定開關控制。評估呼叫同一套函式（第 4 節做法 A）。
- **起點**：data_opt 的逐字稿。第 3 步還沒選出 data_opt 之前，第 4 步不開始跑。

- **策略**

  | # | 策略 | 產品端成本 |
  |---|---|---|
  | ① | 句子邊界切段，並加大 chunk 之間的重疊 | 零 |
  | ② | 在每個 chunk 開頭注入集數名稱。產品只有上傳的檔名，所以集名取自檔名 | 零 |
  | ③ | 每集一段摘要，加在該集每個 chunk 開頭（Contextual Retrieval 輕量版）。一集逐字稿超過 qwen 的 context，所以分段摘要再合併 | 每集約 10 多次 qwen 呼叫 |
  | ④ | Cross-Encoder Reranker 在 CPU 上跑：先取 20 名，重排後留 5 名 | 每次提問多花的時間要實測，目標 ≤ 2 秒 |
  | ⑤ | Parent-Child 輕量版：用小 chunk 檢索，回傳時連前後段一起帶出 | 零 |

  - ② 和 ③ 加上的開頭文字，會一起做 embedding 和 BM25，也會一起交給 qwen 和 judge。
  - 不做的點子：完整版 Contextual Retrieval、HyDE、query 改寫、Metadata Pre-filtering、MMR。理由見 findings。

- **變體與比較對象**

  | 變體 | 組成 | 比較對象 | 什麼時候做 |
  |---|---|---|---|
  | V1 | ① + ② + ⑤ | data_opt | 一定做 |
  | V2 | V1 + ④ | V1 | 一定做 |
  | V3 | V1 + ③ | V1 | 一定做 |
  | V4 | ①～⑤ 全部 | V2、V3 中結果較好的一個 | V3 比 V1 有提升才做 |

  「V3 比 V1 有提升」用下面的採用規則判斷。

- **採用規則**（實驗前固定）：一個變體要同時滿足以下兩點，才算比它的比較對象好：
  1. CR 或 CP 的平均提升，而且另一個指標的平均下降不超過 **0.025**（2.5 個百分點）。
  2. AC 沒有顯著變差，也就是成對 bootstrap 的 95% 信賴區間上限不小於 0。

  平均差和信賴區間照 5.2 計算。報告照樣列出 CR、CP 的信賴區間，並寫明「沒有要求顯著」。

- **最終的 retrieval_opt**：最後一個被採用的變體。如果連 V1 都沒有被採用，retrieval_opt 就等於 data_opt。
  - 「最後一個被採用」的具體判法：V1 沒被採用，就是 data_opt。V1 被採用後，V2、V3 裡有被採用（相對 V1）的，取較好的一個；兩個都沒被採用就是 V1。V4 被採用（相對它的比較對象）時，就是 V4。
  - 「較好的一個」照 V4 比較對象的判法：V2 和 V3 互相比較時，依採用規則被採用的那一個；兩個都沒被採用時，取 CR、CP 平均差總和較大的一個。

- **交叉驗證（修訂 2026-11-29，使用者決定）**
  - **為什麼**：原本所有判斷都用同一組 70 題，沒有保留測試題，最後的數字會偏樂觀。70 題太少，固定切一次會讓開發集和測試集都不夠用，所以改用依集數分組的交叉驗證。
  - **分組**（`eval/acqpod/frozen/cv_folds.json`，在看任何第 4 步結果之前凍結）：
    - 27 集分成 3 組，每組 9 集。同一集的題目只會在同一組。
    - 每組的計分題數要平均（70 題分成 24、23、23）。做法：用固定 seed 把集數隨機排序，再依每集題數由多到少，逐集放進目前題數最少、而且還不滿 9 集的那一組。
    - 分組只看每集有幾題，不看任何分數。
  - **每一輪**（共 3 輪，第 i 組當測試集，另外兩組當開發集）：
    1. 只用開發集的題目，照上面的變體順序和採用規則，選出這一輪的 retrieval_opt。
    2. 在測試集的題目上，比較這一輪的 retrieval_opt 和 data_opt，得到每題的差值。
  - **交叉驗證的估計**：3 輪測試集的逐題差值合起來，每題剛好一次，共 70 題，照 5.2 算平均差和 95% 信賴區間。這是「這套選擇流程在沒看過的集數上效果如何」的估計。
  - **上產品的 retrieval_opt**：用全部 70 題照同樣的規則選一次。它在 70 題上的比較數字會偏樂觀，報告以交叉驗證的估計為準。
  - **報告**：每一輪選出的變體、交叉驗證的估計、全部 70 題的選擇。交叉驗證的估計同時列出以題目重抽和以集數重抽的 95% 信賴區間，判斷顯著以集數重抽的為準（`docs/evaluation-statistics.md`）。三輪選出同一個變體時，要寫明三輪的開發集互相重疊，不是三個獨立的證據。
  - **V4 一律要建索引、跑回答和評分**：每一輪、每個題目子集都可能需要 V4，所以先全部評完。但 V4 只在 V3 被採用（相對 V1）的那一輪才納入選擇，照原本「V3 有提升才做 V4」的規則。
  - **第 3 步不重做**：data_opt 是在決定交叉驗證之前，用 70 題選的。選的是 baseline，也就是不換，所以沒有挑選造成的樂觀偏差。另外，data_opt 階段已經逐題看過 70 題的結果，這些題目都沒有被拿來挑第 4 步的任何東西。

- **評分**：
  - 每個變體都評四個指標，Faithfulness 照 5.2 只報告、不進規則。
  - 使用付費 key，4 個變體估計約 450 萬 tokens。
  - 報告寫出一共比較了幾組。

### 第 5 步：回顧檢討
- 整理第 3、4 步的結果；ASR 或 retrieval 若還有值得做的優化，和使用者討論是否追加。

### 第 6 步：凍結 retrieval 輸出
- 存下最終設定下每題檢索到的 chunk（文字、來源、名次、分數），給 generation 優化當固定輸入。之後的 generation 實驗都讀這份檔案，不重新檢索。

### 第 7 到 10 步：generation 優化（大綱，開始前另寫 spec）
- 第 7 步：設計其餘的 generation 指標（延遲、token 數、cache 命中率）。Faithfulness 和 Answer Correctness 已在 5.4 定好，沿用。80 題都不同，直接算 cache 命中率幾乎是 0，要另外設計有重複或換句話說的查詢。延遲和 cache 用做法 B 的黑箱測試。
- 第 8 步：用第 6 步凍結的輸出跑 generation，作為 baseline。
- 第 9 步：prompt engineering 優化 → inference_opt。
- 第 10 步：更多 generation 優化策略，待討論。

## 7. 留給實作者決定的事
- `eval/` 底下的目錄結構、模組切分、結果檔案格式（5.1 的最低要求除外）、各變體的 collection 命名。
- RAGAS 的確切版本（`==` 釘死，連同 `openai`）、`reasoning_effort` 的值，要寫明並在使用前固定。
- 限流間隔、每批題數、安全餘裕的大小、`eval_cache.json` 與額度紀錄的位置與格式。
- 第 4 步的策略清單（提出後交使用者確認）。

## 8. 參考
- 統計說明：`docs/evaluation-statistics.md`。
- 環境：`docs/environment-reference.md`。
- 第 0 步結果：`eval/results/00-asr-selection/README.md`。
- RAGAS 指標：<https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/>。

## 9. 本次修訂要同步的地方（spec 核准後才動）
- **刪除**：
  - 程式：`eval/acqpod/evidence/`、`eval/acqpod/rag/hit.py`
  - 測試：`tests/eval/test_evidence.py`、`test_evidence_review.py`、`test_hit.py`
  - 結果：`eval/results/01-setup/evidence/`（刪除前先另存 12 題旗標，見 5.3）
  - 文件：`docs/evidence-and-retrieval-metrics.md`
- **更新**：
  - `docs/evaluation-statistics.md`：拿掉 McNemar，改寫成成對 bootstrap
  - `docs/environment-reference.md`：加入 `GROQ_API_KEY` 和 Groq 限流
  - 計畫 `docs/superpowers/plans/2026-11-28-acqpod-step1-setup.md`
- **票**（`.scratch/acqpod-step1-setup/issues/`）：
  - 10–12 已完成，程式會被刪掉，票標記為「廢除」
  - 13–27 依新的 1c、5.2–5.4 重寫，例如 13、14、16 號改成 RAGAS 管線、快取、題目篩選，22 號改成 bootstrap，17–21 號（judge 評分包、驗證）廢除

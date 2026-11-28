# acqpod Speech RAG 評估與優化：設計文件

日期：2026-11-28
狀態：已核准（2026-11-28），取代舊版 `2026-11-28-acqpod-rag-eval-design.md`（已刪除，見 git 歷史）

統計方法與門檻的白話說明見 [docs/evaluation-statistics.md](../../evaluation-statistics.md)。環境問題一律以 `docs/environment-reference.md` 為準。

## 1. 目的

這個 repo 是一個 speech RAG 系統：音檔經 ASR 轉成逐字稿，切段後建成 Qdrant 混合索引，再由 LLM 回答問題。

這個專案用 Acquired Podcast 資料集，以**可信的指標**呈現一系列優化的成效。80 題 QA 對應的 27 集音檔全部經過產品的 ASR 才進索引，從 baseline 開始，依序做 ASR 優化、retrieval 優化，最後做 generation 優化。

80 題的誤差大約是 ±10 個百分點，所以每一步都逐題成對比較並做統計檢定，**避免把運氣當成改善**。

## 2. 目標、非目標、反目標

**目標**
- 完成 baseline → data_opt → retrieval_opt → generation 的優化鏈，每一步都有成對比較和檢定。
- 量化 ASR 帶來的誤差（WER、專有名詞、答案關鍵詞），並用 3 個前處理與後處理實驗改善。

**非目標**
- 不做文字匯入端口。產品只能上傳音檔；評估也只用 ASR 產生的逐字稿建索引。
- 不用 200 集原生逐字稿建索引。原生逐字稿只當 ground truth：算 WER、標證據片段。
- 不追求排行榜分數，也不和 GPT-4 參考成績做嚴格比較（它的評分方式不明）。

**反目標**（技術上可行，但會讓這個專案失敗）
- 看完結果才剔除題目、調整門檻或改主指標。
- 用評分的標準答案（27 集的參考逐字稿、`human_answer`）去建構優化本身，例如從參考稿抽專有名詞字典。這等於偷看答案。
- 結果不顯著卻宣稱有改善。

## 3. 事實與限制

**資料**（位於 `eval/datasets/`，依 Kaggle 授權不公開，git 只追蹤 `eval/datasets/acqpod/README.md`，資料說明寫在其中）
- `acquired-qa-evaluation.csv`：80 題、27 集，**編碼是 Mac Roman**。欄位：`question`、`human_answer`、GPT-4 無逐字稿與有逐字稿的答案各一組（各有 `CORRECT`/`INCORRECT` 標籤）、`quality_rating_for_answer_with_transcript`（1–5）、`post_url`、`file_name`。題目和 `human_answer` 由學生撰寫，標籤由誰評定不明（[資料集說明](https://www.harrywang.me/blog/acquired)）。
- `acquired-individual-transcripts/…/`：200 集原生逐字稿，每集一個 txt，UTF-8。
- `acquired_metadata.csv`：集數 metadata。部分集數的 `blog_title` 是爬蟲留下的 "Related Episodes"，這種情況改用 `post_title`。
- `audio/<file_name>.mp3`：27 集都已下載，檔名是小寫的 QA `file_name`，共 75.5 小時、4.1 GB。由 `eval/acqpod/download_audio.py` 從 Acquired RSS feed 取得。
- 下載的音檔裡的贊助廣告和參考逐字稿裡的不同，所以 ASR 稿會有對不上參考稿的區段。

**硬體與環境**
- RTX 5060 8 GB、32 GB RAM、Windows 11。SAC 會擋本機 Python 的 GPU 和部分 .pyd，所以**測試、benchmark 和計分腳本一律在 Docker 裡跑**（worker image）。
- qwen3:8b（Ollama，在 host）和 ASR 共用同一張 8 GB 顯卡，評估時要輪流用，不能同時跑。
- turbo ASR 實測 RTFx 約 88，轉錄 27 集一次約 51 分鐘（不含模型載入）。

**現有 RAG**（`app/`）
- 檢索：Qdrant 混合檢索（`bge-small-en-v1.5` dense 加 BM25 sparse，RRF 融合），`RAG_TOP_K=5`。
- 切段：`RecursiveCharacterTextSplitter`，`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20`，可從 `.env` 調整。
- 生成：Ollama 上的 `qwen3:8b`，`num_ctx=8192`，`reasoning=False`。
- 匯入：上傳音檔後由 Celery task（`app/tasks/speech_tasks.py`）一次做完轉錄、切段、寫入設定中唯一的 collection。ASR 目前仍是 CPU 上的 openai-whisper `base`。

**已有的評估程式**（`eval/acqpod/`，第 0 步留下，後面沿用）
- `asr/metrics.py`：正規化、WER（扣固定排除區段）、專有名詞召回、關鍵詞召回。`asr/dataset.py`：讀 QA。`asr/glossary.py`：建專有名詞清單與提示詞（含防偷看檢查）。`asr/decide.py`：第 3 步的 ASR 採用判斷。以上都有測試。
- `asr/transcribe.py` 加 `asr/run_gpu.sh`：GPU 轉錄 CLI（baseline / prompt / hotwords）。`asr/freeze_regions.py`、`asr/score.py`：排除區段草稿與 ASR 計分，目前寫死 4 集，要擴充成 27 集與 80 題關鍵詞。

## 4. 做法：評估怎麼接上產品

| 做法 | 說明 | 取捨 |
|---|---|---|
| **A. 直接呼叫 app 程式碼（採用）** | 把 `speech_tasks` 拆成「轉錄」和「逐字稿 → 切段 → 寫入指定 collection」兩個函式，Celery task 依序呼叫兩者。評估腳本 import 同樣的函式：每個 ASR 變體轉錄一次、逐字稿存檔，再建成該變體專屬的 collection；retrieval 實驗重複使用存好的逐字稿 | 測的就是產品，優化成功直接就是產品的改進；ASR 不用為每個 retrieval 設定重跑。測不到 API 和 Celery 外層的延遲 |
| B. 黑箱上傳 mp3 給運行中的 API | 用 HTTP 上傳音檔 | 最接近使用者操作，但每換一個設定都要重跑 27 集 ASR（約 51 分鐘），第 4 步大量比較會太慢 |
| C. 另寫獨立的 pipeline | 不依賴 app 的程式碼 | 實驗自由，但測的不是產品，結果還要移植回 app |

**使用者選 A。** 拆出來的「寫入」函式只是程式內部的介面，不對外開放成文字上傳端口。第 7 步以後量延遲和 cache 時，再加上 B 的黑箱測試。

## 5. 跨步驟的規則

### 5.1 檔案與 commit
- 評估程式放 `eval/`，每步的結果（逐題 JSONL、摘要 JSON、摘要 Markdown 表）放 `eval/results/<stage>/`。
- 資料集說明寫在 `eval/datasets/acqpod/README.md`，環境問題寫在 `docs/environment-reference.md`，不要混寫。
- ASR 逐字稿（每個變體 27 個 txt）是後續步驟的輸入，commit 進結果目錄，之後不用重跑 ASR。
- **每一步做完都 commit**，包含程式、結果和結論。工作在 git worktree 裡進行，commit 到該 worktree 的分支（目前是 `speech-rag-start-plan`）。

### 5.2 統計方法與採用規則
- **成對比較**：每一步都對同一組題目逐題比較前後兩版，列出翻盤的題目（舊錯新對、舊對新錯）。
- **檢定**：二元指標（hit@k、答案是否正確）用雙尾 exact McNemar；連續指標（MRR）用成對 bootstrap，重抽 10,000 次，報 95% 信賴區間。**顯著水準 5%**，實驗前定好。
- **採用規則**（第 1 步的 embedding 選型、第 4 步的 retrieval 優化）：
  1. hit@5 顯著進步（McNemar p < 0.05）→ 採用。
  2. hit@5 沒有顯著差異，但 MRR 顯著進步（95% 信賴區間 > 0）→ 也採用。
  3. 以上兩種都要求答案正確性**沒有顯著變差**（McNemar）。
  4. 都不成立時，**選比較簡單的版本**（例如打平就保留原版）。
  - 報告要寫明是依哪一條採用的。第 3 條只在第 1 或 2 條成立時才要檢查，所以只有 hit@5 或 MRR 先過關的候選，才需要產生答案並送評分。
  - 第 3 步（ASR）另有混合規則，見第 3 步。LLM 選型看答案正確性，見 1d。
- 每份比較報告都寫出「80 題能偵測的最小差距」，提醒不顯著不代表沒效。
- **已知限制**：所有選擇都用同一組 80 題，沒有保留測試集，最終數字會稍微樂觀；索引只有 27 集，干擾比 200 集少，hit@k 的絕對數字會偏高。報告要寫明。

### 5.3 題目品質把關（第 1 步完成，任何選型之前凍結）
1. LLM 在原生逐字稿裡找出每題的候選證據片段（範圍見 1c），**使用者逐題確認或修改**。
2. 確認時依固定標準檢查題目：逐字稿裡找得到答案、答案唯一、問題用詞不會誤解。不符合的標記。
3. **重複執行 3 次**：用現有模型（bge-small 加 qwen3:8b）在 baseline 索引上，把 baseline 原封不動跑 3 次，3 次的答案各在不同的新 session 評分、不用快取（見 5.4）。檢索和生成都已固定，所以這主要量的是 judge 的不穩定。
   - **不穩定**：答案正確性的判定 3 次不一致的題目。hit@5 理應 3 次相同；若不同，先查原因再繼續。
   - 不穩定的題目超過 8 題（80 題的 10%）時，之後所有比較的評分都改成每個答案評 3 次（3 個 session）取多數決。
4. 標記為有問題或不穩定的題目**排除並分開報告**（名單和理由），不改寫題目。**排除名單在 1d 開始前凍結，之後不再動**。

### 5.4 答案正確性的評分（judge）
- **Judge 是 Claude Code（Opus 5.5），在使用者另開的全新 session 裡評分**。不呼叫 Anthropic API，也不在做實驗的 session 裡評分。Judge 和產生答案的 qwen3:8b 不同家族，避開自評偏差，也不佔顯卡。
- **流程**：
  1. 評估腳本產生答案後停下來，把待評的 pairs 打包成**評分包**：一個 repo 以外的資料夾，只放評分指示（版本化的評分 prompt）和待評檔（JSONL：匿名 id、`question`、`human_answer`、待評答案）。
  2. 使用者在評分包資料夾裡開新的 Claude Code session（看不到 repo 的程式、CLAUDE.md、結果和實驗 session 的記憶），請它照評分指示評分。評分指示要求 judge 只讀待評檔、只寫輸出檔、不讀其他檔案、不上網。
  3. Judge 寫出輸出檔（JSONL：id、`CORRECT`/`INCORRECT`、簡短理由）。
  4. 評估腳本讀回輸出檔，檢查每個 id 都有且只有一個合法判定，缺漏的再打包補評，然後計分。
- **盲評**：待評檔不帶版本或設定資訊；同一次比較的各版本答案混在同一個包裡、順序打亂。id 與版本的對照表留在 repo，不放進評分包。同一輪要評的多個候選可以放同一個包，減少 session 數。
- **相同答案不重評**：以（題目、答案文字）的雜湊快取判定，兩版答出一模一樣的文字時直接沿用。5.3 的重複執行例外，刻意不用快取。
- 一個評分包最多約 200 筆。
- **紀錄**：每個評分包記錄評分日期、模型、評分 prompt 版本；評分包和輸出檔都存進結果目錄。
- **Judge 驗證**（第 1 步）：用同樣流程評資料集裡兩組 GPT-4 答案（80 個 `ai_answer_with_the_transcript` 加 80 個 `ai_answer_without_the_transcript`，共 160 個，打亂、不標示組別），和既有標籤比對。兩組合用是因為有逐字稿那組約 63/80 是 CORRECT，一個永遠回答 CORRECT 的 judge 也有約 79% 一致率；加上無逐字稿那組（約 33/80 CORRECT）正反比較平衡。
  - **門檻**（實驗前固定）：整體一致率 **≥ 80%**、Cohen's kappa **≥ 0.6**、CORRECT 和 INCORRECT 兩類各自一致率都 **≥ 70%**。
  - 未達門檻就調整評分 prompt（最多 3 版，每版記錄），仍不行就回報使用者。
  - 這是「和資料集標籤的一致率」，標籤由誰評定不明，不保證等同人工判斷。
- **答案生成固定化**：評估產生答案時，生成 LLM 設 temperature 0、固定 seed，讓前後版本的差異只來自被改動的部分。產品本身的取樣設定不變。

## 6. 執行步驟

### 第 0 步：ASR 模型選型（已完成）
在 Qualcomm 前 20 分鐘比較三個模型，選定 **openai/whisper-large-v3-turbo**（WER 11.78%、專有名詞 105/111、RTFx 92.3、峰值 VRAM 5335 MiB，三項都最好或足夠）。執行方式：faster-whisper 1.2.1 的 `BatchedInferencePipeline`，模型 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，batch size 16、fp16、`language="en"`。完整比較與指標定義在 `eval/results/00-asr-selection/README.md`。

### 第 1 步：產品 ASR 換 turbo、評估指標設計、剩餘模型選型

**1a. 產品 ASR 換成 turbo，並拆出評估要用的函式**（最先做：baseline 必須用產品的 ASR）
- `speech_tasks.py` 改用第 0 步的 turbo 設定，在 GPU 上跑。compose 的 worker 加 GPU reservation、調高記憶體上限；`.dockerignore` 排除 `eval/datasets/acqpod/audio/`，避免重建 image 時帶入 4 GB 音檔。
- `speech_tasks.py` 的 Celery task 拆成兩個函式，task 依序呼叫兩者（第 4 節做法 A）：
  - **轉錄**：音檔 → 逐字稿文字；接受選填的 `initial_prompt` / `hotwords`，讓第 3 步實驗 1 用同一個產品函式，評估和產品只有一套轉錄程式碼。
  - **寫入**：逐字稿文字 + 來源檔名 + 目標 collection → 切段並寫入。產品寫入設定中的 collection，評估寫入各變體自己的 collection。
- 沒有任何語音的音檔轉錄為空字串，任務仍標為 completed，不寫入任何 chunk。
- **已知限制，不處理**：worker 的 turbo（約 5.3 GB）和 host 上 Ollama 的 qwen3:8b 共用 8 GB 顯卡，同時轉錄和回答可能記憶體不足。這是單人使用的 demo，產品不強制輪流；寫進 `docs/environment-reference.md` 的「GPU in Docker」一節。
- smoke test：用 `eval/datasets/smoke/qualcomm_60s.mp3` 跑完整上傳流程，提問「In what year did she disguise herself as a maid and escape to Paris?」，回答含 `1937`。

**1b. 27 集 baseline 逐字稿與索引**
- 用 1a 的轉錄函式轉錄 27 集（不加任何提示），逐字稿存進結果目錄。這份是 baseline 的資料，也是第 3 步的 ASR baseline。
- 用 1a 的寫入函式和現有設定建成 baseline collection。

**1c. Retrieval 評估指標**
- **證據標註**：每題標出能回答問題的原文片段，存原文文字，不存集數或 chunk id。
  - 證據標在**原生逐字稿**上，這樣換 ASR 變體或切段後同一份標註都能用。
  - **搜尋範圍**：先在題目自己那一集找候選片段；再用答案裡的關鍵字（數字、人名、專有名詞）在其他 26 集搜尋，找到的也列為候選，一起交使用者確認。
  - 存檔欄位至少有：題目 id、集數檔名、片段原文、片段在原生逐字稿中的字元起訖位置、群組編號。
  - **多片段規則**：同一群組的片段互為替代（找到任一個就算這個群組命中）；答案需要兩個以上分散事實的題目，每個事實一個群組。**每個群組都至少命中一個片段，該題才算命中**。
- **命中判定**：檢索到的 ASR chunk 涵蓋證據片段足夠比例的 token 就算命中。兩邊先做 ASR 計分用的同一套正規化再比對，不依賴 chunk 邊界。門檻由實作者決定並寫明，建議證據片段 ≥ 50% 的 token 出現在 chunk 中。
  - ASR 錯字會讓重疊度變低。凍結門檻前，先看證據片段在 baseline ASR 稿中的重疊度分布；若門檻會誤殺明顯找得到的片段，調整並寫明。
- **指標**：hit@1、hit@3、hit@5、MRR、答案正確性。
  - **主指標 hit@5，用 McNemar**：LLM 讀前 5 名，證據在裡面就答得出來；二元結果可以用 McNemar，也容易解讀。`RAG_TOP_K` 不是 5 時，主指標改成 hit@`RAG_TOP_K`。
  - MRR 是輔助指標，看排序的細微改善；答案正確性是護欄，不能顯著變差。
- 本步也完成 5.3 的題目品質把關和 5.4 的 judge 驗證。

**1d. 剩餘模型選型（embedding、LLM）**
- 現在是 `bge-small-en-v1.5` 和 `qwen3:8b`。候選先研究現在的本地開源選項，限制是英文、放得進 8 GB（LLM 要和 ASR 輪流用顯卡）。在 baseline 逐字稿上用 1c 的指標比較 80 題。
  - embedding：依 5.2 的採用規則。換 embedding 要重建 collection，不用重跑 ASR。
  - LLM：比較答案正確性（McNemar），每個候選都要評；不顯著時保留 `qwen3:8b`。
- **候選名單和比較方式在這一步開始時另外和使用者確認**。

### 第 2 步：speech RAG baseline
- 用 1b 的逐字稿（**不做任何修飾**）、1d 選定的模型和現有預設參數跑完整個 RAG，得到 **baseline**。
- 排除名單用 5.3 凍結的版本。

### 第 3 步：ASR 驗證與前處理、後處理優化 → data_opt
- **ASR 指標**（ground truth 是 27 集的原生逐字稿）：
  1. **WER**：沿用現有正規化（小寫、去標點、去 um/uh 等口頭語、去講者標籤、去開頭免責聲明），**不改用 Whisper 的 `EnglishTextNormalizer`**。
     - **排除區段固定化**：用 baseline 找出「連續 ≥ 30 字對不上」的區段**一次**，以參考稿的字詞位置記錄，使用者確認是廣告或片頭片尾後凍結，所有實驗共用。審查表每段附參考稿和轉錄稿的開頭文字。
  2. **專有名詞召回**：參考稿中「首字母大寫、不在句首」的詞，排除 I 系列詞和排除區段內的詞，看 ASR 稿有沒有出現；報 unique 和 occurrence 兩種。
  3. **答案關鍵詞召回**：從 80 題的 `human_answer` 抽關鍵詞（只看 `human_answer`，不看逐字稿），LLM 先起草、**使用者確認後凍結**。分別算關鍵詞在原生逐字稿和 ASR 稿中的出現比例，差距就是 ASR 造成的損失。
- **3 個優化實驗**：
  1. 前處理：faster-whisper 的 `initial_prompt`、`hotwords` 兩種給法，提示該集標題和常見專有名詞；各重新轉錄 27 集一次。
  2. 後處理：專有名詞字典校正（字形相近比對替換）。
  3. 後處理：qwen3:8b 參考專有名詞清單校正轉錄稿；字數變化超過 5% 的段落退回原文。
- **防止偷看答案**：專有名詞清單和提示詞只能來自 `acquired_metadata.csv` 或 27 集以外 173 集的逐字稿，不能來自這 27 集的參考逐字稿或 `human_answer`。
- **採用規則**（實驗前固定）：
  1. **ASR 指標決定**，以 27 集合計判斷：WER 下降 ≥ 0.3 個百分點，**或**專有名詞 unique 多對 ≥ 2 個；**而且**沒有變差：WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
  2. **RAG 指標當護欄**：通過第 1 條的變體，用它的逐字稿建 collection 跑 80 題，hit@5 和答案正確性都**不能比 baseline 顯著變差**（McNemar）。沒通過第 1 條的不用跑 RAG。
  3. 多個變體通過時可以組合（例如前處理加後處理），組合也要重新過第 1、2 條。都不通過時 **data_opt = baseline**。
  - 理由：ASR 的小改善在 80 題上幾乎不可能讓 hit@5 顯著變好，只看 RAG 會把所有實驗判成沒效；只看 ASR 又不保證 RAG 沒變差。
- **報告**：每個實驗對照 baseline 報三個 ASR 指標（27 集合計、逐集數字、多對與少對的專有名詞清單），通過第 1 條的再加 RAG 護欄的成對比較；註明採用標準是事先固定的。
- **產品改動**：被採用的處理接進產品的轉錄流程。實驗 1 需要集數標題，但產品上傳的音檔沒有 metadata；若實驗 1 被採用，輸入方式另外和使用者決定。

### 第 4 步：retrieval 策略優化 → retrieval_opt
- 從 data_opt 出發，做 chunking、search、reranking 策略優化。每個策略和目前最佳版本成對比較，依 5.2 的規則決定。
- 要試的策略和參數範圍由實作者在計畫中提出，使用者確認後再執行。
- 報告寫出一共比較了幾組（多重比較）。

### 第 5 步：回顧檢討
- 整理第 3、4 步的結果；ASR 或 retrieval 若還有值得做的優化，和使用者討論是否追加。

### 第 6 步：凍結 retrieval 輸出
- 存下最終設定下每題檢索到的 chunk（文字、來源、名次、分數），給 generation 優化當固定輸入；之後的 generation 實驗都讀這份檔案，不重新檢索。

### 第 7 到 10 步：generation 優化（大綱，開始前另寫 spec）
- 第 7 步：設計 generation 指標（faithfulness、延遲、token 數、cache 命中率）。80 題都不同，直接算 cache 命中率幾乎是 0，要另外設計有重複或換句話說的查詢；延遲和 cache 用做法 B 的黑箱測試。
- 第 8 步：用第 6 步凍結的輸出跑 generation，作為 baseline。
- 第 9 步：prompt engineering 優化 → inference_opt。
- 第 10 步：更多 generation 優化策略，待討論。

## 7. 留給實作者決定的事
- `eval/` 底下的目錄結構、模組切分、結果檔案格式（5.1 的最低要求除外）、各變體的 collection 命名。
- 命中判定的重疊度門檻與正規化細節（1c），要寫明並在使用前固定。
- 評分 prompt 的措辭（5.4），要版本化。
- 第 4 步的策略清單（提出後交使用者確認）。

## 8. 參考
- 統計說明：`docs/evaluation-statistics.md`。
- 環境：`docs/environment-reference.md`。
- 第 0 步結果：`eval/results/00-asr-selection/README.md`。

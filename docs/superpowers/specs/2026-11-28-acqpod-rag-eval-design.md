# acqpod Speech RAG 評估與優化：設計文件

日期：2026-11-28（同日改版：範圍從「4 集 ASR + 200 集文字 RAG」改成「27 集純 speech RAG」）
狀態：已核准（2026-11-28 改版）

統計方法與門檻的白話說明見 [docs/evaluation-statistics.md](../../evaluation-statistics.md)。

## 1. 目的與動機

這個 repo 是一個 speech RAG 系統：音檔經 ASR 轉成逐字稿，切段後建成 Qdrant 混合索引，再由 LLM 回答問題。
目標是用 Acquired Podcast 資料集，以**可信的指標**呈現一系列優化的成效：

- 以 **speech RAG 的端到端評估**為主軸：80 題 QA 對應的 27 集音檔全部經過產品的 ASR 才進索引。從 baseline 開始，依序完成 ASR 優化、retrieval 優化，最後做 generation 優化。
- 量化 ASR 會帶來多少誤差，並用少量前處理與後處理實驗改善。

一切建立在「指標正確、比較公平」上。80 題的誤差大約是 ±10 個百分點，所以每一步都要逐題成對比較並做統計檢定，**避免把運氣當成改善**。

## 2. 目標、非目標、反目標

**目標**
- Speech RAG 評估：用 80 題 QA 加 27 集音檔的 ASR 逐字稿，完成 baseline → data_opt → retrieval_opt → … 的優化鏈，每一步都有成對比較和檢定。
- ASR 驗證：在 27 集上算出 WER、專有名詞錯誤率、答案關鍵詞召回率，再做 3 個優化實驗。
- Generation 優化：用最佳 retrieval 的凍結輸出當 baseline，另外設計指標（細節之後再討論，見第 7 步以後）。

**非目標**
- **不做文字匯入端口**。產品仍然只能上傳音檔；評估也只用 ASR 產生的逐字稿建索引。（使用者決定）
- 不用 200 集的原生逐字稿建索引。原生逐字稿只當 ground truth：算 WER、標證據片段。
- 不追求排行榜分數，也不和 GPT-4 參考成績做嚴格比較（它的評分方式不明）。

**反目標**（技術上可行，但會讓這個專案失敗）
- 看完結果才剔除題目、調整門檻或改主指標。
- 用評分的標準答案（acqpod 參考逐字稿、`human_answer`）去建構優化本身，例如從參考稿抽專有名詞字典。這等於偷看答案。
- 結果不顯著卻宣稱有改善。

## 3. 已有的事實與限制

- **資料**：`eval/datasets/acqpod/`，git 不追蹤。
  - `acquired-qa-evaluation.csv`：80 題，對應 27 集，**編碼是 Mac Roman**。欄位有 `question`、`human_answer`，GPT-4 無逐字稿和有逐字稿的答案各一組，兩組各有 `CORRECT`/`INCORRECT` 標籤，有逐字稿那組另有 1–5 分的 `quality_rating_for_answer_with_transcript`，還有 `post_url`、`file_name`。
  - `acquired-individual-transcripts/…/`：200 集的原生逐字稿，每集一個 txt。
  - `acquired_metadata.csv`：集數的 metadata。部分集數的 `blog_title` 是爬蟲留下的 "Related Episodes"，要改用 `post_title`。
  - `audio/<file_name>.mp3`：27 集。檔名一律是小寫的 QA `file_name`；Qualcomm、SpaceX、Enron、Bitcoin（12 小時）是手動下載後改名，其餘 23 集由 `eval/acqpod/download_audio.py` 從 Acquired 的 RSS feed 下載。
- **資料集來源**：Harry Wang 的課程資料（[A Dataset for Teaching and Evaluating RAG](https://www.harrywang.me/blog/acquired)）。題目和 `human_answer` 由學生撰寫，GPT-4 產生兩組 AI 答案。CORRECT/INCORRECT 和 1–5 分由誰評定，原文沒有說明。
- **硬體**：RTX 5060 8 GB、32 GB RAM、Windows 11。SAC 會擋本機 GPU 和部分 .pyd，所以 **benchmark 和計分腳本一律在 Docker 裡跑**，詳見 `docs/environment-reference.md`。環境問題一律以`docs/environment-reference.md`這份文件為準。
- **ASR 速度**：turbo 在 4 集 12 小時上實測 RTFx 88.4（轉錄 488.6 秒，不含模型載入）。27 集若平均每集 2–3 小時，轉錄一次約 40–55 分鐘。
- **現有 RAG**（`app/`）：
  - 檢索：Qdrant 混合檢索（`bge-small-en-v1.5` dense 加 BM25 sparse，RRF 融合），`RAG_TOP_K=5`。
  - 切段：`RecursiveCharacterTextSplitter`，`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20`，可從 `.env` 調整。
  - 生成：Ollama 上的 `qwen3:8b`，`num_ctx=8192`，`reasoning=False`。
  - 匯入：只能上傳音檔，經 Celery 跑 ASR 後寫入（`app/tasks/speech_tasks.py`）。轉錄、切段、寫入目前寫在同一個 Celery task 裡，寫入的是設定中唯一的 collection。ASR 目前仍是 CPU 上的 openai-whisper（`settings.WHISPER_MODEL`，預設 `base`）。
- **顯卡共用**：qwen3:8b 和 ASR 都要用到同一張 8 GB 顯卡，要輪流使用，不能同時跑。評分不用本地顯卡（5.4）。

## 4. 做法（Approaches）

考慮過三種方式，讓評估程式接上 speech pipeline：

| 做法 | 說明 | 取捨 |
|---|---|---|
| **A. 直接呼叫 app 程式碼（採用）** | 把 `speech_tasks` 拆成「轉錄」和「逐字稿 → 切段 → 寫入指定 collection」兩個函式，Celery task 依序呼叫兩者。評估腳本 import 同樣的函式：每個 ASR 變體轉錄一次、逐字稿存檔，再建成該變體專屬的 collection；retrieval 實驗重複使用存好的逐字稿 | 測的就是產品，優化成功直接就是產品的改進；ASR 不用為每個 retrieval 設定重跑。測不到 API 和 Celery 這些外層的延遲 |
| B. 黑箱上傳 mp3 給運行中的 API | 用 HTTP 上傳音檔 | 最接近使用者操作，但每換一個設定都要重跑 27 集 ASR（約 45 分鐘）並經過 Celery，第 4 步大量比較會太慢 |
| C. 另寫獨立的 pipeline | 不依賴 app 的程式碼 | 實驗最自由，但測的不是產品，優化成功還要移植回 app |

**使用者選 A。** 拆出來的「寫入」函式只是程式內部的介面，不對外開放成文字上傳端口。第 7 步以後量延遲和 cache 命中率時，再加上 B 的黑箱測試。

## 5. 整體決定（跨階段）

### 5.1 檔案位置與 commit
- `.gitignore` 只排除 `eval/datasets/` 的內容，但追蹤 `eval/datasets/acqpod/README.md`（資料集說明）。已在第 0 步 commit。
- 資料集的說明寫在 `eval/datasets/acqpod/README.md`，環境問題寫在 `docs/environment-reference.md`，兩者不要混寫。
- 評估程式放在 `eval/` 底下（例如 `eval/acqpod/`），每階段的結果（逐題 JSONL、摘要 JSON、摘要 Markdown 表）放 `eval/results/<stage>/`。（目錄名稱由實作者決定）
- **每個階段做完都要 commit**，內容包含程式、結果和結論。（使用者決定）使用者習慣直接 commit 到 `main`。
- ASR 逐字稿（每個變體 27 個 txt）是評估的輸入，也 commit 進結果目錄，讓之後的步驟不用重跑 ASR。

### 5.2 統計方法
白話說明、例子與嚴苛程度分析：[docs/evaluation-statistics.md](../../evaluation-statistics.md)。

- **成對比較**：每一步都對同一組題目逐題比較前後兩版，列出翻盤的題目（舊錯新對、舊對新錯）。（使用者決定）
- **檢定**：
  - 二元指標（hit@k、答案是否正確）：雙尾 exact McNemar。
  - 連續指標（MRR、分數）：成對 bootstrap，重抽 10,000 次，報 95% 信賴區間。
- **顯著水準 5%**，實驗前就定好，不能看結果再調整。
- **採用規則**（使用者選 B：主指標加備援），用於第 1 步的模型選型和第 4 步以後的 retrieval 優化：
  1. 主指標 hit@5 顯著進步（McNemar p < 0.05）→ 採用。
  2. hit@5 沒有顯著差異，但 MRR 顯著進步（成對 bootstrap 95% 信賴區間 > 0）→ 也採用。
  3. 以上兩種都要求答案正確性**沒有顯著變差**（McNemar）。
  4. 都不成立時，**選比較簡單的版本**，例如 data_opt 和 baseline 打平就選 baseline。（使用者決定）
  - 代價：多了一次檢定的機會，把運氣誤判成改善的風險略增。報告要寫明是依哪一條規則採用的。
  - 第 3 步的 ASR 優化另有混合規則，見第 3 步。
  - **只有需要的時候才評答案正確性**：第 3 條只在第 1 或第 2 條成立時才需要檢查，所以 retrieval 候選只有 hit@5 或 MRR 先過關，才要產生答案並送去評分。LLM 選型（1d）本來就是比較答案正確性，每個 LLM 候選都要評。同一輪要評的多個候選可以放進同一個評分包，減少要開的 session 數。
- 每份比較報告都要寫出「80 題能偵測的最小差距」，提醒讀者不顯著不代表沒效。
- **已知限制**：所有選擇都用同一組 80 題，沒有另外保留測試集，所以最終數字會稍微樂觀。報告裡要寫明這點。

### 5.3 題目品質把關（第 1 步，任何優化之前做完）
1. LLM 先在**原生逐字稿**裡找出每題的候選證據片段，**使用者逐題確認或修改**。（使用者決定）
2. 確認時依固定標準檢查題目：逐字稿裡找得到答案、答案唯一、問題用詞不會誤解。不符合的先標記。
3. baseline 原封不動**重複跑 3 到 5 次**，結果每次都變的題目標為不穩定。（使用者決定兩種都做）這個重複執行**在第 1 步的模型比較之前**，用現有模型（bge-small 加 qwen3:8b）在 27 集 turbo baseline 逐字稿的索引上做。（理由是排除名單必須在任何選擇之前凍結）答案生成已固定化，所以重複執行主要量的是 judge 的不穩定，評分要照 5.4 不用快取、分在不同 session。
   - **不穩定的定義**（我的決定，實驗前固定）：重複 3 次（3 個 session），答案正確性的判定**不是 3 次一致**的題目，或 hit@5 不是 3 次一致的題目，標為不穩定。
   - **改用多數決的門檻**（我的決定）：不穩定的題目超過 80 題的 10%（> 8 題）時，judge 改成每個 pair 評 3 次取多數決，之後所有比較都照這個做法。
4. 被標記的題目**排除並分開報告**，列出名單和理由，不改寫題目。**排除名單在第 1 步的模型比較開始前凍結，之後不能再動**，之後所有比較都用同一份名單。

### 5.4 答案正確性的評分（LLM judge）
- **評分模型：Claude Code（Opus 5.5），在使用者另開的全新 session 裡評分。**（使用者決定）不呼叫 Anthropic API，也不在做實驗的 session 裡評分，模擬真正 judge LLM 只看得到評分材料的情境。它和產生答案的 qwen3:8b 不同家族，可以避開自評偏差，也不佔顯卡。
- **流程**：
  1. 評估腳本把待評的 pairs 打包成一個**評分包**：一個資料夾，裡面只有評分指示（版本化的評分 prompt）和待評檔（JSONL，每筆有匿名 id、`question`、`human_answer`、待評答案）。
  2. 使用者在**評分包資料夾**裡開新的 Claude Code session（不在 repo 裡開，這樣看不到 repo 的程式、CLAUDE.md、結果和這個 session 的記憶），請它照評分指示評分。
  3. Judge 把結果寫成同資料夾的輸出檔（JSONL，每筆有 id、`CORRECT`/`INCORRECT`、簡短理由）。評分指示要求 judge 只讀待評檔、只寫輸出檔，不讀其他檔案、不上網。
  4. 評估腳本讀回輸出檔，檢查每個 id 都有、而且只有一個合法判定，缺漏的再打包補評。
- **防止偏差**（我的決定）：
  - **盲評**：待評檔不帶任何版本、設定、集數以外的來源資訊；一次比較的兩個版本混在同一個包裡、順序打亂，judge 不知道哪個答案來自哪一版。id 和版本的對照表留在 repo，不放進評分包。
  - **相同答案不重評**：以（題目、答案文字）的雜湊快取判定。兩個版本產生一模一樣的答案時直接沿用，比較才公平，也減少每次要評的量。
  - 一個評分包最多約 200 筆，避免單一 session 的 context 太長。
- **無法固定 temperature 和 seed**：這是 Claude Code session 的限制，同一題評兩次可能不一樣。所以 5.3 的重複執行要**刻意不用快取**：同一批 pairs 打亂後在 2–3 個不同的新 session 各評一次，量出 judge 自己的翻盤率，判定每次都變的題目列為不穩定。若翻盤率高，改成每個 pair 評 3 次（3 個 session）取多數決。
- **紀錄**：每個評分包記錄評分日期、模型（Opus 5.5）、評分 prompt 版本；評分包和輸出檔都存進結果目錄。
- **評分方式**：對照 `human_answer` 判定 CORRECT/INCORRECT，附上簡短理由。評分 prompt 版本化，存進 repo。
- **評分模型驗證（第 1 步）**：用同樣的流程讓 judge 評資料集裡**兩組** GPT-4 答案：80 個 `ai_answer_with_the_transcript` 加 80 個 `ai_answer_without_the_transcript`，共 160 個，和既有的 CORRECT/INCORRECT 標籤比對。（理由：只用有逐字稿那組時，約 63/80 是 CORRECT，一個永遠回答 CORRECT 的評分模型就有約 79% 的一致率；加上無逐字稿那組（約 33/80 CORRECT），正反兩類比較平衡。）
  - **採用門檻**（實驗前固定）：160 個的整體一致率 **≥ 80%**，**而且** Cohen's kappa **≥ 0.6**，**而且** CORRECT 和 INCORRECT 兩類各自的一致率都 **≥ 70%**。
  - 未達門檻就先調整評分 prompt（最多 3 版，每版都記錄），仍不行就回報使用者。
  - 注意：資料集標籤是誰評的不明，所以這是「和資料集標籤的一致率」，不保證等同人工判斷。
  - 待評檔的 160 個答案打亂順序、不標示來自哪一組。
- **代價**：每次比較都需要使用者手動開一個 session 評分，評分是整個流程中唯一的人工步驟。評估腳本要把「產生答案」和「計分」分成兩段，中間停下來等評分結果。
- **評估時的答案生成固定化**：評估腳本產生答案時，把生成 LLM 設成 temperature 0、固定 seed，讓前後版本的差異只來自被改動的部分。產品本身的預設取樣不變。

## 6. 執行階段

### 第 0 步：ASR 模型選型（已完成並 commit）
結果與選型理由在 `eval/results/00-asr-selection/README.md`。

#### 測試條件
- **音檔**：Qualcomm 那集的前 20 分鐘（1200 秒）。
- **ground truth**：acqpod 的原生參考逐字稿，排除廣告段落（下載的音檔廣告和參考稿裡的不同）。
- **切段**：三個模型吃同一批段落，都是用 VAD 在停頓處切、每段最多 30 秒（faster-whisper 1.2.1 batched 模式的切法：Silero VAD，`min_silence_duration_ms=160`）。
- **執行環境**：Docker 裡的 RTX 5060 8 GB。

#### 比較結果

| 模型 | WER | RTFx | 專有名詞（111） | Peak VRAM |
|---|---|---|---|---|
| openai/whisper-large-v3-turbo | **11.78%** | 92.3 | **105（94.6%）** | **5335 MiB** |
| TheStageAI/thewhisper-large-v3-turbo | 13.94% | 34.1 | 104（93.7%） | 6676 MiB |
| nvidia/parakeet-tdt-0.6b-v3 | 14.95% | **292.7** | 103（92.8%） | 7746 MiB |

turbo 的執行方式：faster-whisper 的 `BatchedInferencePipeline`，模型是 CTranslate2 轉換版 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，batch size 16、fp16、`language="en"`。產品 ASR 沿用這組設定。

#### 指標的意思與計算方式
- **WER（字詞錯誤率）**：轉錄稿和參考稿逐字比對，算出需要多少次替換（S）、刪除（D）、插入（I）才能把轉錄稿變成參考稿，再除以參考稿的字數（N）：WER =（S + D + I）÷ N。越低越好。
  - 比對前，兩邊都做相同的正規化：轉小寫、去標點、去 um/uh 等口頭語、去講者標籤。
  - 連續 30 字以上兩邊對不上的區段（主要是廣告）先排除，不計入。
  - 例：turbo 是（130 + 14 + 206）÷ 2970 = 11.78%。
- **RTFx（即時倍率）**：音檔長度 ÷ 處理時間。數字越大越快；92.3 代表一秒能處理 92.3 秒的音檔。處理時間不含載入模型。
- **專有名詞（召回率）**：從參考稿挑出「首字母大寫、而且不在句首」的詞，統一轉小寫後去重，排除 I 系列詞和廣告段落才有的詞；每個詞只要在轉錄稿裡出現至少一次就算轉對。首字母大寫是粗略判斷，適合模型之間的相對比較，不是精確的專有名詞準確率。
- **Peak VRAM**：轉錄期間整張顯卡的最大記憶體用量，包含 Windows 桌面佔用的約 0.4–1.6 GB。

#### 結論
**使用 openai/whisper-large-v3-turbo 模型作為 ASR 模型。**

### 第 1 步：產品 ASR 換 turbo、RAG 剩餘模型選型與評估指標設計
**執行順序**（我的決定）：其餘 23 集音檔到齊之前，先做不需要 ASR 的部分：1a、1c 的證據標註（標在原生逐字稿上）和 5.4 的 judge 驗證。音檔到齊後再做 1b、5.3 的重複執行和 1d。
**1a. 產品 ASR 換成 turbo，並拆出評估要用的函式**（這一步最先做，因為 baseline 必須用產品的 ASR）
- `speech_tasks.py` 改用 faster-whisper turbo（batched，bs16，fp16，`language="en"`，GPU）。compose 的 worker 加 GPU reservation，記憶體上限調高；重建 image 時不帶入 `eval/datasets/`。
- 拆成兩個函式（第 4 節做法 A）：
  - 轉錄：音檔 → 逐字稿文字。接受選填的 `initial_prompt` / `hotwords`，讓第 3 步的實驗 1 用的是同一個產品函式。（我的決定：只有一套轉錄程式碼，評估和產品不會走岔）
  - 寫入：逐字稿文字 + 來源檔名 + 目標 collection → 切段並寫入。產品寫入設定中的 collection，評估寫入每個變體自己的 collection。
- 沒有任何語音的音檔轉錄為空字串，任務仍標為 completed，不寫入任何 chunk。
- **已知限制，不處理**（使用者決定）：worker 的 turbo（約 5.3 GB）和 host 上 Ollama 的 qwen3:8b 共用同一張 8 GB 顯卡，同時轉錄和回答問題可能顯卡記憶體不足。這是單人使用的 demo，產品不強制輪流；寫進 `docs/environment-reference.md` 的「GPU in Docker」一節。評估腳本自己會讓兩者輪流使用。
- smoke test：用 `eval/datasets/smoke/qualcomm_60s.mp3` 跑完整上傳流程，回答含 `1937`。

**1b. 27 集 turbo baseline 逐字稿與索引**
- 用 1a 的轉錄函式轉錄 27 集，逐字稿存進結果目錄（這份就是 baseline 的資料，也是第 3 步的 ASR baseline）。
- 用 1a 的寫入函式和現有設定建成 baseline collection。

**1c. 80 題 retrieval 評估指標**
- **索引範圍**：27 集的 ASR 逐字稿，從 baseline 到所有優化都用同一組 27 集。干擾集數比 200 集少，hit@k 的絕對數字會比較高，報告要寫明。
- **證據標註**：每題標出能回答問題的原文片段，存成原文文字，不是集數也不是 chunk id。（使用者決定）
  - 證據標在**原生逐字稿**上（ground truth），不標在 ASR 稿上，這樣 ASR 變體改變時同一份標註都能用。
  - 一題可以標多個證據片段，處理答案在其他集數也出現的情況。
  - **候選證據的搜尋範圍**（我的決定）：LLM 先在題目自己的那一集（`file_name`）找候選片段；再用答案裡的關鍵字（數字、人名、專有名詞）在其他 26 集的原生逐字稿裡搜尋，有找到的也列為候選，一起交給使用者確認。
  - 存檔格式至少要有：題目 id、集數檔名、片段原文、片段在原生逐字稿中的字元起訖位置，以及**群組編號**。
  - **多片段的命中規則**：同一群組內的片段互為替代（找到任一個就算這個群組命中）；答案需要兩個以上分散事實的題目，每個事實各自一個群組。**每個群組都至少命中一個片段，該題才算命中**。大多數題目只有一個群組。
- **命中判定**：檢索到的 ASR chunk 涵蓋足夠比例的證據片段原文，就算命中。重疊度在**兩邊都做 ASR 計分用的同一套正規化**後用 token 比對算，**不依賴 chunk 邊界**，這樣第 3 步換 ASR 變體、第 4 步改變切段後，同一份標註都能用。門檻由實作者決定並寫明，建議是證據片段 ≥ 50% 的 token 出現在 chunk 中。
  - 已知風險：ASR 錯字會讓重疊度變低，少數題目可能被誤判成沒命中。1c 要用 baseline 檢查：證據片段在 baseline ASR 稿中對應位置的重疊度分布，若門檻會誤殺明顯找得到的片段，在凍結前調整門檻並寫明。
- **指標**：hit@1、hit@3、hit@5、MRR、答案正確性。
  - **主指標：hit@5，用 McNemar 檢定**。（使用者決定）理由：LLM 會讀前 5 名，證據在裡面就答得出來；二元結果可以用 McNemar；也比較容易解讀。
  - MRR 當輔助指標，看排序的細微改善。
  - 答案正確性當護欄：不能顯著變差。
  - top-k 不是 5 時，主指標跟著改成 hit@`RAG_TOP_K`。
- **本步也要完成** 5.3 的題目品質把關（含重複執行與凍結排除名單）和 5.4 的評分模型驗證。

**1d. RAG 剩餘模型選型（embedding、LLM）**
- 現在用的是 `bge-small-en-v1.5` 和 `qwen3:8b`。ASR 已在第 0 步選定。
- **候選要先研究**：現在的本地開源選項，限制是英文、放得進 8 GB（LLM 要和其他模型輪流用顯卡）。用 1c 的指標，在 baseline 索引的 80 題上比較。
  - embedding：依 5.2 的採用規則（hit@5，備援 MRR）。換 embedding 要重建 collection，但不用重跑 ASR。
  - LLM：看答案正確性的 McNemar，不顯著時保留 `qwen3:8b`。
- 候選名單和比較方式**在這一步開始時另外和使用者確認**。本文件不先決定。

### 第 2 步：speech RAG baseline
- 用 1b 的 turbo 逐字稿（**不做任何修飾**）加第 1 步選定的模型和現有預設參數，跑完整個 RAG，得到 **baseline**。
- 排除名單沿用第 1 步凍結的版本，不再更動。

### 第 3 步：ASR 驗證與前處理、後處理優化 → data_opt
- **範圍**：27 集音檔，用 turbo baseline（1b 的逐字稿）。
- **ground truth**：dataset 的原生逐字稿。
- **指標**：
  1. **WER**：直接對照 acqpod 參考逐字稿，用現有的正規化方式（小寫、去標點、去 um/uh 等口頭語、去講者標籤）和廣告段落排除規則。**不改用 Whisper 的 `EnglishTextNormalizer`**。（使用者明確指示）
     - **排除區段固定化**：用 turbo baseline 找出「30 字以上對不上」的區段一次，以**參考逐字稿的字詞位置**記錄下來，人工確認確實是廣告後凍結，所有實驗共用。27 集的審查量較大，審查表每段附參考稿和轉錄稿的開頭文字，方便快速判斷。
  2. **專有名詞錯誤率**：= 1 − 召回率。從參考稿選出「首字母大寫、不在句首」的詞，排除 I 系列和廣告詞，看 ASR 稿裡有沒有出現。報 unique 和 occurrence 兩種。
  3. **答案關鍵詞召回率**：從 80 題的 `human_answer` 抽出關鍵詞，LLM 先抽、**使用者確認後凍結**。分別算關鍵詞在原生逐字稿和 ASR 逐字稿中出現的比例，**兩者的差距就是 ASR 造成的損失**。
- **3 個優化實驗**（使用者決定都做）：
  1. 前處理：用 faster-whisper 的 `initial_prompt` 或 `hotwords`，提示該集的標題、公司名、人名。兩種給法各要重新轉錄 27 集一次。
  2. 後處理：專有名詞字典校正，用發音或字形相近比對替換。
  3. 後處理：用 qwen3:8b 參考專有名詞清單，校正轉錄稿。
- **防止偷看答案**：專有名詞清單和提示詞**只能**來自 `acquired_metadata.csv`（集數標題、描述等）或「27 集以外」173 集的逐字稿，**不能**來自這 27 集的參考逐字稿或 `human_answer`。
- **採用標準**（使用者選混合規則，實驗前固定）：
  1. **ASR 指標決定是否採用**，以 27 集**合計**判斷：WER 下降 ≥ 0.3 個百分點，**或**專有名詞 unique 多對 ≥ 2 個；**而且** ASR 指標沒有變差：WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
  2. **RAG 指標當護欄**：通過第 1 條的變體，用它的逐字稿建 collection 跑 80 題，hit@5 和答案正確性都**不能比 baseline 顯著變差**（McNemar，p < 0.05）。沒通過第 1 條的變體不用跑 RAG。
  3. 多個變體都通過時，可以組合（例如前處理加後處理），組合也要重新過第 1、2 條。都不通過時 **data_opt = baseline**。
  - 理由：ASR 的小改善在 80 題上幾乎不可能讓 hit@5 顯著變好，只用 RAG 指標會把所有實驗都判成沒效；只用 ASR 指標又不保證 RAG 沒變差。
- **報告方式**：每個實驗都對照 turbo baseline 報三個 ASR 指標（27 集合計、逐集數字、錯誤分析），通過第 1 條的再加 RAG 護欄的成對比較。
- **產品改動**：被採用的前處理或後處理接進產品的轉錄流程。實驗 1 需要集數標題，產品上傳的音檔沒有 metadata，若被採用要和使用者另外決定輸入方式。

### 第 4 步：retrieval 策略優化 → retrieval_opt
- 從 data_opt 出發，做 chunking、search、reranking 策略優化。
- 每個策略都和目前最佳版本成對比較，依 5.2 的規則決定是否採用。
- 具體要試哪些策略和參數範圍，由實作者在計畫中提出，經使用者確認後再執行。
- **多重比較要注意**：這一步可能比較很多組，報告時要寫出比較了幾組。

### 第 5 步：回顧檢討
- 整理第 3、第 4 步的結果。若 ASR 或 retrieval 端還有其他值得做的優化，和使用者討論是否追加。

### 第 6 步：凍結 retrieval 輸出
- 存下最終 retrieval 設定下，每題檢索到的 chunk（含文字、來源、名次、分數），給 generation 優化當固定輸入。之後的 generation 實驗都讀這份檔案，不重新檢索。

### 第 7 到第 10 步：generation 優化（只列大綱，細節之後再討論）
- **第 7 步**：設計 generation 指標，包含 faithfulness、延遲、token 數、cache 命中率。注意：80 題都是不同的問題，直接算 Redis cache 命中率幾乎是 0，要另外設計一組有重複或換句話說的查詢。延遲和 cache 要用 B 做法的黑箱測試。
- **第 8 步**：用第 6 步凍結的輸出跑 generation，當作 baseline。
- **第 9 步**：prompt engineering 優化，結果為 inference_opt。
- **第 10 步**：更多 generation 優化策略，待討論。

這幾步開始前，要再和使用者 brainstorm 一次，另寫 spec。

## 7. 留給實作者決定的事
- `eval/` 底下的目錄結構、模組切分、結果檔案格式（第 5.1 節的最低要求除外）。
- 命中判定的重疊度門檻與正規化細節（1c），但要寫明並固定。
- 評分 prompt 的措辭（第 5.4 節），但要版本化。
- 第 4 步要試的具體策略清單（提出後交使用者確認）。
- 每個 ASR 變體的 collection 命名。

## 8. 與前一版的差異（2026-11-28 改版）
- 範圍從「4 集 20 題 ASR 驗證 + 200 集原生逐字稿的 text RAG」改成「27 集 80 題的純 speech RAG」。（使用者決定）
- 刪除文字匯入功能（原第 2 步）和原第 5 步的資料清理（免責聲明、講者標籤是原生逐字稿才有的問題，ASR 輸出沒有）。
- 步驟重排：原第 2、3 步合併為新第 1 步，新第 2 步是 speech RAG baseline，原第 1 步變成新第 3 步（data_opt），原第 6 步以後往前兩號。
- 產品 ASR 換 turbo 從原第 1 步的最後移到新第 1 步的最前面。
- ASR 優化的採用規則改成混合規則（ASR 指標決定、RAG 指標護欄）。
- 評分模型從本地 `gpt-oss-20b` 改成 Claude Code（Opus 5.5），在使用者另開的新 session 裡盲評；不呼叫 Anthropic API。（使用者決定）
- 已完成的工作仍然有效：第 0 步 commit、ASR 計分模組、GPU 轉錄 CLI、4 集 turbo 轉錄（可當 27 集轉錄的一部分，但 1b 要改用產品的轉錄函式重跑，確保來源一致）。
- 舊計畫中還沒 commit 的部分（我的決定）：採用判斷函式和測試、排除區段草稿腳本都可以沿用，先 commit。20 題答案關鍵詞草稿已刪除，第 3 步直接起草 80 題、交使用者確認。舊的 ticket 04–08b 由新計畫的 ticket 取代，標成 superseded。

## 9. 參考
- 環境問題：`docs/environment-reference.md`（唯一的環境參考文件）。
- ASR 選型的實測數據已整理在第 0 步與 `eval/results/00-asr-selection/README.md`。

# acqpod RAG 評估與優化：設計文件

日期：2026-11-28
狀態：已核准（2026-11-28）

統計方法與門檻的白話說明見 [docs/evaluation-statistics.md](../../evaluation-statistics.md)。

## 1. 目的與動機

這個 repo 是一個 speech RAG 系統：音檔經 ASR 轉成逐字稿，切段後建成 Qdrant 混合索引，再由 LLM 回答問題。
目標是用 Acquired Podcast 資料集，以**可信的指標**呈現一系列優化的成效：

- 量化 ASR 會帶來多少誤差，並用少量前處理與後處理實驗改善。
- 以純文字 RAG 的端到端評估為主軸，從 baseline 開始，依序完成資料清理、retrieval 優化，最後做 generation 優化。

一切建立在「指標正確、比較公平」上。80 題的誤差大約是 ±10 個百分點，所以每一步都要逐題成對比較並做統計檢定，**避免把運氣當成改善**。

## 2. 目標、非目標、反目標

**目標**
- ASR 驗證：在 20 題 QA 對應的音檔上算出 WER、專有名詞錯誤率、答案關鍵詞召回率，再做 3 個優化實驗。
- Text RAG 評估：用 80 題 QA 加原生逐字稿，完成 baseline → data_1 → retrieval_1 → … 的優化鏈，每一步都有成對比較和檢定。
- Generation 優化：用最佳 retrieval 的凍結輸出當 baseline，另外設計指標（細節之後再討論，見第 9 節）。

**非目標**
- 20 題 ASR 子集**不往下做 retrieval 或 generation 評估**。speech RAG 的端到端評估不在範圍內。
- 不追求排行榜分數，也不和 GPT-4 參考成績做嚴格比較（它的評分方式不明）。

**反目標**（技術上可行，但會讓這個專案失敗）
- 看完結果才剔除題目、調整門檻或改主指標。
- 用評分的標準答案（acqpod 參考逐字稿、`human_answer`）去建構優化本身，例如從參考稿抽專有名詞字典。這等於偷看答案。
- 結果不顯著卻宣稱有改善。

## 3. 已有的事實與限制

- **資料**：`eval/datasets/acqpod/`，git 不追蹤。
  - `acquired-qa-evaluation.csv`：80 題，**編碼是 Mac Roman**。欄位有 `question`、`human_answer`，GPT-4 無逐字稿和有逐字稿的答案各一組，兩組各有 `CORRECT`/`INCORRECT` 標籤，有逐字稿那組另有 1–5 分的 `quality_rating_for_answer_with_transcript`，還有 `post_url`、`file_name`。
  - `acquired-individual-transcripts/…/`：200 集的原生逐字稿，每集一個 txt。
  - `acquired_metadata.csv`：集數的 metadata。
  - `audio/{Qualcomm,SpaceX,Enron,Bitcoin}.mp3`：ASR 子集，4 集、20 題，共 12 小時。
- **資料集來源**：Harry Wang 的課程資料（[A Dataset for Teaching and Evaluating RAG](https://www.harrywang.me/blog/acquired)）。題目和 `human_answer` 由學生撰寫，GPT-4 產生兩組 AI 答案。CORRECT/INCORRECT 和 1–5 分由誰評定，原文沒有說明。
- **硬體**：RTX 5060 8 GB、32 GB RAM、Windows 11。SAC 會擋本機 GPU 和部分 .pyd，所以 **benchmark 和計分腳本一律在 Docker 裡跑**，詳見 `docs/environment-reference.md`。環境問題一律以`docs/environment-reference.md`這份文件為準。
- **現有 RAG**（`app/`）：
  - 檢索：Qdrant 混合檢索（`bge-small-en-v1.5` dense 加 BM25 sparse，RRF 融合），`RAG_TOP_K=5`。
  - 切段：`RecursiveCharacterTextSplitter`，`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20`，可從 `.env` 調整。
  - 生成：Ollama 上的 `qwen3:8b`，`num_ctx=8192`，`reasoning=False`。
  - 匯入：只能上傳音檔，經 Celery 跑 ASR 後寫入（`app/tasks/speech_tasks.py`）。**沒有文字匯入途徑**。ASR 用 openai-whisper，模型名稱由 `settings.WHISPER_MODEL` 控制（預設 `base`，2026-11-28 從寫死改成讀設定）。
- **顯卡共用**：qwen3:8b、評分模型、ASR 都要用到同一張 8 GB 顯卡，要輪流使用，不能同時跑。

## 4. 做法（Approaches）

考慮過三種方式，讓評估程式接上 RAG：

| 做法 | 說明 | 取捨 |
|---|---|---|
| **A. 直接呼叫 app 程式碼（採用）** | 補一個文字匯入功能到 app。評估腳本 import app 的切段、建索引、檢索、prompt 函式來跑；每種設定建一個獨立的 Qdrant collection | 測的就是產品，優化成功直接就是產品的改進，換參數也快。測不到 API 和 Celery 這些外層的延遲 |
| B. 黑箱呼叫運行中的 API | 用 HTTP 呼叫 Docker 裡的 web 服務 | 延遲和 cache 的數字最真實，但每換一個設定都要重啟、重建索引，大量比較會很慢 |
| C. 另寫獨立的 pipeline | 不依賴 app 的程式碼 | 實驗最自由，但測的不是產品，優化成功還要移植回 app |

**使用者選 A。** 第 9 步以後量延遲和 cache 命中率時，再加上 B 的黑箱測試。

## 5. 整體決定（跨階段）

### 5.1 檔案位置與 commit
- `.gitignore` 從排除 `eval/` 改成只排除 `eval/datasets/` 的內容，但追蹤 `eval/datasets/acqpod/README.md`（資料集說明）。已於 2026-11-28 改好，在第 0 步一起 commit。（使用者決定）
- 資料集的說明寫在 `eval/datasets/acqpod/README.md`，環境問題寫在 `docs/environment-reference.md`，兩者不要混寫。
- 評估程式放在 `eval/` 底下（例如 `eval/acqpod/`），每階段的結果（逐題 JSONL、摘要 JSON、摘要 Markdown 表）放 `eval/results/<stage>/`。（目錄名稱由實作者決定）
- **每個階段做完都要 commit**，內容包含程式、結果和結論。（使用者決定）使用者習慣直接 commit 到 `main`。

### 5.2 統計方法
白話說明、例子與嚴苛程度分析：[docs/evaluation-statistics.md](../../evaluation-statistics.md)。

- **成對比較**：每一步都對同一組題目逐題比較前後兩版，列出翻盤的題目（舊錯新對、舊對新錯）。（使用者決定）
- **檢定**：
  - 二元指標（hit@k、答案是否正確）：雙尾 exact McNemar。
  - 連續指標（MRR、分數）：成對 bootstrap，重抽 10,000 次，報 95% 信賴區間。
- **顯著水準 5%**，實驗前就定好，不能看結果再調整。
- **採用規則**（使用者選 B：主指標加備援）：
  1. 主指標 hit@5 顯著進步（McNemar p < 0.05）→ 採用。
  2. hit@5 沒有顯著差異，但 MRR 顯著進步（成對 bootstrap 95% 信賴區間 > 0）→ 也採用。
  3. 以上兩種都要求答案正確性**沒有顯著變差**（McNemar）。
  4. 都不成立時，**選比較簡單的版本**，例如 data_1 和 baseline 打平就選 baseline。（使用者決定）
  - 代價：多了一次檢定的機會，把運氣誤判成改善的風險略增。報告要寫明是依哪一條規則採用的。
- 每份比較報告都要寫出「80 題能偵測的最小差距」，提醒讀者不顯著不代表沒效。
- **已知限制**：所有選擇都用同一組 80 題，沒有另外保留測試集，所以最終數字會稍微樂觀。報告裡要寫明這點。

### 5.3 題目品質把關（第 2 步，任何優化之前做完）
1. LLM 先在逐字稿裡找出每題的候選證據片段，**使用者逐題確認或修改**。（使用者決定）
2. 確認時依固定標準檢查題目：逐字稿裡找得到答案、答案唯一、問題用詞不會誤解。不符合的先標記。
3. baseline 原封不動**重複跑 3 到 5 次**，結果每次都變的題目標為不穩定。（使用者決定兩種都做）這個重複執行**在第 3 步的模型比較之前**，用現有模型（bge-small 加 qwen3:8b）在 200 集索引上做。（我的決定，理由是排除名單必須在任何選擇之前凍結）
4. 被標記的題目**排除並分開報告**，列出名單和理由，不改寫題目。**排除名單在第 3 步開始前凍結，之後不能再動**，第 3 步以後的所有比較都用同一份名單。

### 5.4 答案正確性的評分（LLM judge）
- **評分模型**：`gpt-oss-20b`，在本地用 Ollama 跑，不用外部 API。（使用者決定）它比 qwen3:8b 強，又不同家族，可以避開自評偏差。模型大約 13 GB，有一部分會放到系統記憶體；如果 Ollama 跑在 Docker／WSL2 裡，可能要調高 WSL2 的記憶體上限。
- **評分方式**：對照 `human_answer` 判定 CORRECT/INCORRECT，附上簡短理由。temperature 設 0、固定 seed。如果第 2 步發現評分不穩定，改成評 3 次取多數決。評分 prompt 版本化，存進 repo。
- **評分模型驗證（第 2 步）**：讓評分模型評資料集裡**兩組** GPT-4 答案：80 個 `ai_answer_with_the_transcript` 加 80 個 `ai_answer_without_the_transcript`，共 160 個，和既有的 CORRECT/INCORRECT 標籤比對。（我的決定，理由是只用有逐字稿那組時，約 63/80 是 CORRECT，一個永遠回答 CORRECT 的評分模型就有約 79% 的一致率；加上無逐字稿那組（約 33/80 CORRECT），正反兩類比較平衡。）
  - **採用門檻**（實驗前固定）：160 個的整體一致率 **≥ 80%**，**而且** Cohen's kappa **≥ 0.6**，**而且** CORRECT 和 INCORRECT 兩類各自的一致率都 **≥ 70%**。
  - 未達門檻就先調整評分 prompt（最多 3 版，每版都記錄），仍不行就回報使用者。
  - 注意：資料集標籤是誰評的不明，所以這是「和資料集標籤的一致率」，不保證等同人工判斷。
  - 同一輪實測每題耗時、每輪耗時、VRAM 和 RAM 峰值。（使用者決定）
  - 備案：Phi-4 14B 可以一起驗證，一致率相近時可改用它省時間。
- **執行順序**：先用 qwen3:8b 產生完所有答案，再換 gpt-oss-20b 評分。
- **評估時的答案生成固定化**（我的決定）：評估腳本產生答案時，把生成 LLM 設成 temperature 0、固定 seed，讓前後版本的差異只來自被改動的部分。產品本身的預設取樣不變。因此第 4 步的重複執行，主要抓的是評分模型和其他非決定性來源造成的不穩定。

## 6. 執行階段

### 第 0 步：ASR 模型選型（已完成實測，待 commit）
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

turbo 的執行方式：faster-whisper 的 `BatchedInferencePipeline`，模型是 CTranslate2 轉換版 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，batch size 16、fp16、`language="en"`。第 1 步換產品 ASR 時沿用這組設定。

#### 指標的意思與計算方式
- **WER（字詞錯誤率）**：轉錄稿和參考稿逐字比對，算出需要多少次替換（S）、刪除（D）、插入（I）才能把轉錄稿變成參考稿，再除以參考稿的字數（N）：WER =（S + D + I）÷ N。越低越好。
  - 比對前，兩邊都做相同的正規化：轉小寫、去標點、去 um/uh 等口頭語、去講者標籤。
  - 連續 30 字以上兩邊對不上的區段（主要是廣告）先排除，不計入。
  - 例：turbo 是（130 + 14 + 206）÷ 2970 = 11.78%。
- **RTFx（即時倍率）**：音檔長度 ÷ 處理時間，也就是耗時（處理秒數 ÷ 音檔秒數）的倒數。數字越大越快；92.3 代表一秒能處理 92.3 秒的音檔。處理時間不含載入模型。
  - 例：turbo 處理 1200 秒的音檔花了 13.0 秒，RTFx = 1200 ÷ 13.0 = 92.3。
- **專有名詞（召回率）**：人名、地名、公司名、產品名這類詞，例如 Hedy Lamarr、Qualcomm、ENIAC。使用者常用這些詞來提問，轉錯的話檢索就找不到。
  1. 從參考稿的同一段 20 分鐘裡，挑出「首字母大寫、而且不在句首」的詞，統一轉小寫後去重；排除 I、I'm 這類詞，以及廣告段落才有的詞。共 111 個不同的詞。
  2. 每個詞只要在轉錄稿裡出現至少一次，就算轉對。
  3. 分數 = 轉對的詞數 ÷ 111，例如 turbo 是 105 ÷ 111 = 94.6%。
  - 限制：首字母大寫是粗略判斷，名單裡混有 "The"、"War"、"CEO" 這類不是專有名詞的詞；也只檢查有沒有出現，不檢查位置。所以適合模型之間的相對比較，不是精確的專有名詞準確率。
- **Peak VRAM**：轉錄期間整張顯卡的最大記憶體用量，包含 Windows 桌面佔用的約 0.4–1.6 GB。

#### 結論
**使用 openai/whisper-large-v3-turbo 模型作為 ASR 模型。**
- WER 和專有名詞召回率都是三者最好，VRAM 用量也最低。
- 速度雖然不如 Parakeet，但 RTFx 92.3 處理第 1 步的 12 小時音檔只要約 8 分鐘，已經足夠。
- 另外也測過 freetranscribe/parakeet-ft-v1，以及 Parakeet 改用 VAD ≤90 秒、5 分鐘的切段，WER 都在 14.1%–14.9%，沒有追上 turbo。
- **這一步要交付的**：
  - `.gitignore` 的改動和 `eval/datasets/acqpod/README.md`（都已完成，待 commit）。
  - 把這張表和選型理由寫進 `eval/results/00-asr-selection/`。
  - `docs/environment-reference.md`（原 `environment-setup.md`）已更新（2026-11-28）：記錄 SAC 也會擋標準庫的 `unicodedata.pyd` 和 `_sqlite3.pyd`，所以單元測試、benchmark 和計分腳本都在 Docker 裡跑。
- `app/tasks/speech_tasks.py` 換成 turbo 是產品改動，放在第 1 步一起做（見下）。

### 第 1 步：20 題 ASR 驗證與優化
- **範圍**：4 集音檔（Qualcomm、SpaceX、Enron、Bitcoin），完整 12 小時，用 turbo 轉錄。
- **ground truth**：dataset 的原生逐字稿。
- **指標**：
  1. **WER**：直接對照 acqpod 參考逐字稿，用現有的正規化方式（小寫、去標點、去 um/uh 等口頭語、去講者標籤）和廣告段落排除規則。**不改用 Whisper 的 `EnglishTextNormalizer`**。（使用者明確指示）
     - 現有計分腳本 `asr_accuracy.py` 只存在暫存資料夾。第 1 步先把它複製進 `eval/`，當作正式計分程式，正規化規則不變。
     - **排除區段固定化**（我的決定）：現有腳本會依每份轉錄稿各自找出「30 字以上對不上」的區段排除，這樣實驗改動會讓排除範圍跟著變，也會把 ASR 自己的嚴重錯誤一起排除。改成：用 turbo baseline 找出排除區段一次，以**參考逐字稿的字詞位置**記錄下來，人工確認確實是廣告後凍結，所有實驗共用。
  2. **專有名詞錯誤率**：= 1 − 召回率。從參考稿選出「首字母大寫、不在句首」的詞，排除 I 系列和廣告詞，看 ASR 稿裡有沒有出現。報 unique 和 occurrence 兩種。
  3. **答案關鍵詞召回率**：從 20 題的 `human_answer` 抽出關鍵詞，LLM 先抽、**使用者確認後凍結**。分別算關鍵詞在原生逐字稿和 ASR 逐字稿中出現的比例，**兩者的差距就是 ASR 造成的損失**。
- **3 個優化實驗**（使用者決定都做，沒有要加的）：
  1. 前處理：用 faster-whisper 的 `initial_prompt` 或 `hotwords`，提示該集的標題、公司名、人名。
  2. 後處理：專有名詞字典校正，用發音或字形相近比對替換。
  3. 後處理：用 qwen3:8b 參考專有名詞清單，校正轉錄稿。
- **防止偷看答案**：專有名詞清單和提示詞**只能**來自 `acquired_metadata.csv`（集數標題、描述等）或「其他集數」的逐字稿，**不能**來自這 4 集的參考逐字稿或 `human_answer`。
- **報告方式**：每個實驗都對照 turbo baseline 報三個指標，報 4 集合計，也列出逐集數字和錯誤分析。只有 4 集，WER 的統計檢定力很弱。
- **採用標準**（我的決定，實驗前固定）：以 4 集**合計**判斷。WER 下降 ≥ 0.3 個百分點，**或**專有名詞召回率提升（unique 多對 ≥ 2 個），**而且**其他指標沒有變差。「沒有變差」的容許範圍：WER 上升 < 0.2 個百分點、專有名詞 unique 少對 ≤ 1 個、答案關鍵詞少對 0 個。
- **產品改動**：`speech_tasks.py` 改用 faster-whisper turbo（batched，bs16，fp16），再加上被採用的前處理或後處理。compose 的 worker 要加 GPU reservation，記憶體上限也要調整。

### 第 2 步：80 題 retrieval 評估指標設計
- **索引範圍**：**全部 200 集**的原生逐字稿，從 baseline 到所有優化都用同一個範圍。（使用者選情境 B）
- **證據標註**：每題標出能回答問題的原文片段，存成原文文字，不是集數也不是 chunk id。（使用者決定）
  - 一題可以標多個證據片段，處理答案在其他集數也出現的情況。
  - 存檔格式至少要有：題目 id、集數檔名、片段原文、片段在**原生逐字稿**中的字元起訖位置，以及**群組編號**。
  - **多片段的命中規則**（我的決定）：同一群組內的片段互為替代（找到任一個就算這個群組命中）；答案需要兩個以上分散事實的題目，每個事實各自一個群組。**每個群組都至少命中一個片段，該題才算命中**。大多數題目只有一個群組。
- **命中判定**：檢索到的 chunk 涵蓋足夠比例的證據片段原文，就算命中。重疊度用文字比對算，**不依賴 chunk 邊界**，這樣第 5 步清理資料、第 6 步改變切段後，同一份標註都能用。門檻由實作者決定並寫明，建議是證據片段 ≥ 50% 的 token 出現在 chunk 中；清理過的文字要先做相同的正規化再比對。
- **指標**：hit@1、hit@3、hit@5、MRR、答案正確性。
  - **主指標：hit@5，用 McNemar 檢定**。（使用者決定）理由：LLM 會讀前 5 名，證據在裡面就答得出來；二元結果可以用 McNemar；也比較容易解讀。
  - MRR 當輔助指標，看排序的細微改善。
  - 答案正確性當護欄：不能顯著變差。
  - top-k 不是 5 時，主指標跟著改成 hit@`RAG_TOP_K`。
- **本步也要完成** 5.3 的題目品質把關（人工檢查部分）和 5.4 的評分模型驗證。
- **文字匯入功能提前到這一步做**（我的決定，原本在第 4 步）：讀 txt，切段，寫入指定的 collection，和音檔匯入共用同一段切段與寫入程式碼。用它建好 200 集的索引，接著做 5.3 的重複執行，凍結排除名單，然後才進第 3 步。

### 第 3 步：RAG 模型選型（embedding、LLM）
- 現在用的是 `bge-small-en-v1.5` 和 `qwen3:8b`。
- **候選要先研究**：現在的本地開源選項，限制是英文、放得進 8 GB（LLM 要和其他模型輪流用顯卡）。用第 2 步的指標，在 80 題上比較。
  - embedding：依 5.2 的採用規則（hit@5，備援 MRR）。
  - LLM：看答案正確性的 McNemar，不顯著時保留 `qwen3:8b`。
- 候選名單和比較方式**在這一步開始時另外和使用者確認**。本文件不先決定。

### 第 4 步：text RAG baseline
- 用原生逐字稿（不做任何清理）跑完整個 text RAG，得到 baseline。設定用第 3 步選定的模型和現有預設參數，文字匯入功能已在第 2 步完成。
- 排除名單沿用第 3 步前凍結的版本，不再更動。

### 第 5 步：資料清理 → data_1
- 清理項目（使用者列出的）：去掉開頭的免責聲明、處理 `Ben:` / `David:` 講者標籤、統一數字寫法。
- 和 baseline 成對比較。依 5.2 的規則：顯著較好才採用 data_1，否則沿用 baseline。

### 第 6 步：retrieval 策略優化 → retrieval_1
- 從第 5 步勝出的資料出發，做 chunking、search、reranking 策略優化。
- 每個策略都和目前最佳版本成對比較，依 5.2 的規則決定是否採用。
- 具體要試哪些策略和參數範圍，由實作者在計畫中提出，經使用者確認後再執行。
- **多重比較要注意**：這一步可能比較很多組，報告時要寫出比較了幾組。

### 第 7 步：回顧檢討
- 整理第 5、第 6 步的結果。若 retrieval 端還有其他值得做的優化，和使用者討論是否追加。

### 第 8 步：凍結 retrieval 輸出
- 存下最終 retrieval 設定下，每題檢索到的 chunk（含文字、來源、名次、分數），給 generation 優化當固定輸入。之後的 generation 實驗都讀這份檔案，不重新檢索。

### 第 9 到第 12 步：generation 優化（只列大綱，細節之後再討論）
- **第 9 步**：設計 generation 指標，包含 faithfulness、延遲、token 數、cache 命中率。注意：80 題都是不同的問題，直接算 Redis cache 命中率幾乎是 0，要另外設計一組有重複或換句話說的查詢。延遲和 cache 要用 B 做法的黑箱測試。
- **第 10 步**：用第 8 步凍結的輸出跑 generation，當作 baseline。
- **第 11 步**：prompt engineering 優化，結果為 inference_1。
- **第 12 步**：更多 generation 優化策略，待討論。

這幾步開始前，要再和使用者 brainstorm 一次，另寫 spec。

## 7. 留給實作者決定的事
- `eval/` 底下的目錄結構、模組切分、結果檔案格式（第 5.1 節的最低要求除外）。
- 命中判定的重疊度門檻與正規化細節（第 2 步），但要寫明並固定。
- 評分 prompt 的措辭（第 5.4 節），但要版本化。
- 第 6 步要試的具體策略清單（提出後交使用者確認）。

## 8. 參考
- 環境問題：`docs/environment-reference.md`（唯一的環境參考文件）。
- ASR 選型的實測數據已整理在第 0 步。

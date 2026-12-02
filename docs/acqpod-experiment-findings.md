# acqpod speech RAG 實驗觀察

把每個階段的實驗結果和發現集中記在這裡。**只保留最新的版本**：結論被推翻或資料被取代時，直接改寫或刪除舊內容，不保留歷史，歷史交給 git。

詳細的設計和數字以這些檔案為準：
- spec：`docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`
- 各步結果：`eval/results/<步驟>/README.md`

最後更新：2026-11-30

## 共用設定

| 項目 | 設定 |
|---|---|
| 資料 | Acquired podcast 27 集；80 題，排除 10 題後計 70 題（`eval/acqpod/frozen/excluded.json`）。音檔 1.19～4.29 小時（中位數 2.91，合計 75.5 小時）；每集計分 1～5 題（中位數 3）；參考稿 11,475～44,079 詞；標準答案 1～82 詞（中位數 5.5） |
| 檢索 | Qdrant 混合檢索（`bge-small-en-v1.5` 加 BM25，RRF），前 5 名；`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20` |
| 生成 | `qwen3:8b`，temperature 0、seed 42、`num_ctx=8192` |
| 評分 | RAGAS 0.4.4；judge 是 Groq 上的 `openai/gpt-oss-120b`，temperature 0、`reasoning_effort="low"` |
| 比較 | 成對 bootstrap，重抽 10,000 次，95% 信賴區間。上限 < 0 算顯著變差，下限 > 0 算顯著進步 |

**評分器**

| 評分器 | 使用的 key | 並行方式 | 速度 |
|---|---|---|---|
| `eval.acqpod.judge.score` | 免費 key（`GROQ_API_KEY_1..8`），每天輪替 | 一次只送一個請求 | 每個變體要分兩天 |
| `eval.acqpod.judge.score_paid` | 付費 key（`GROQ_API_KEY_9`） | 16 個 worker 同時評，每分鐘 25 萬 tokens | 每個變體約 5 分鐘 |

兩者的快取和輸出格式都相同，可以互相接著跑。全部重評一個變體約 110–120 萬 tokens。

**排除題目的原則**：只排除題目本身有問題的題目，例如答案不唯一、逐字稿裡沒有答案、題目用詞會誤解，而且要在看結果之前凍結。**不能依照某個系統的表現排除題目**，原因見 data_opt 的「為什麼不跳過拒答的題目」。

## ASR 模型選型

和面試簡報第 10、11 頁一致。實測的完整數據和指標定義見 `eval/results/00-asr-selection/README.md`。

### 第一輪：排行榜初選

- **來源**：Hugging Face Open ASR Leaderboard 2026，English Long-Form（長文本）的 WER。
- **篩選條件**：支援英語、RTX 5060 8GB 跑得動、WER 低的優先、穩定度高。

| ASR 模型 | WER | RTFx | 參數量 | 模型大小 | 穩定性 | 多語言 |
|---|---|---|---|---|---|---|
| TheStageAI/thewhisper-large-v3-turbo | 10.68% | 2601.44 | 0.8B | 1.6GB | 中。Whisper 系列，靜音段可能憑空產生文字，或重複同一句 | 99 種 |
| nvidia/parakeet-tdt-0.6b-v3 | 12.60% | 1419.11 | 0.6B | 2.4GB | 高。不會憑空編內容，長音檔可以整段處理，社群使用經驗多 | 25 種 |
| openai/whisper-large-v3-turbo | 12.82% | 373.78 | 0.8B | 1.6GB | 中高。生態最成熟，社群使用經驗多 | 99 種 |

RTFx = 音檔秒數 ÷ 處理秒數，越大越快。

排行榜上 TheStageAI 的 WER 最低，但要在我們自己的音檔上實測才算數，所以三個都留下來進入實測。

### 第二輪：實測

- **測試資料**：Qualcomm 那集的前 20 分鐘，用 Kaggle 的逐字稿當標準答案。
- **切段策略**：「長文本」不代表切段要長，模型怎麼處理長音檔，各家有自己的策略。為了公平，三個模型都照 large-v3-turbo 的做法：用 VAD 在停頓處切段，每段最多 30 秒。

| ASR 模型 | WER | RTFx | 專有名詞 | 峰值 VRAM |
|---|---|---|---|---|
| TheStageAI/thewhisper-large-v3-turbo | 13.94% | 34.1 | 104/111（93.7%） | 6676 MiB |
| nvidia/parakeet-tdt-0.6b-v3 | 14.95% | 292.7 | 103/111（92.8%） | 7746 MiB |
| **openai/whisper-large-v3-turbo** | **11.78%** | 92.3 | **105/111（94.6%）** | **5335 MiB** |

指標的意思：
- **WER** =（替換 + 刪除 + 插入）÷ 總字數，越低越好。
- **RTFx** = 音檔秒數 ÷ 處理秒數，越大越快。
- **專有名詞**：人名、地名、公司名、產品名。使用者常用這些詞提問，轉錄錯了就檢索不到。從參考稿挑「首字母大寫、而且不在句首」的詞，共 111 個。

**選擇：openai/whisper-large-v3-turbo**，產品用的是 faster-whisper 版本（`mobiuslabsgmbh/faster-whisper-large-v3-turbo`）。
- 實測的 WER 最低、專有名詞最準、顯存也最省。
- parakeet 最快，但 WER 和顯存都比較差。
- 排行榜上 WER 最低的 TheStageAI，實測時 WER 反而比原版高。

### VAD 切段

和面試簡報補充頁的「ASR 模型選型：VAD 切段」「VAD 方法比較」一致。

**用在哪裡**：
- **只有 ASR 用到 VAD**：ASR 選型實測（三個模型吃同一批段落）、產品轉錄、評估時轉錄 27 集，都用同一個方法、同一組參數。
- **chunking 沒有用 VAD**：新的句子切段（V4）和舊的每 1,000 字元切一刀（baseline），都只處理 ASR 轉好的文字。

**方法**：基於深度學習的 **Silero VAD v6**。
- 由 faster-whisper 1.2.1 內建（`silero_vad_v6.onnx`），在 CPU 上用 onnxruntime 執行。
- 產品程式沒有自己設 VAD 參數，用的是 `BatchedInferencePipeline.transcribe()` 的預設值。
- 以下內容是讀 worker 映像裡 faster-whisper 的原始碼（`vad.py`、`transcribe.py`）整理的。

**流程**：
1. 16 kHz 的音訊，每 512 samples（32 ms）算一個 frame，前面接上前一段的 64 samples（4 ms）當上下文。每次送進模型的是 36 ms，每次往前移 32 ms。
2. 這 36 ms 先經過 STFT 轉成頻譜。STFT 是模型裡的一層。
3. CNN encoder 從頻譜抽出特徵。
4. 特徵送進 LSTM。LSTM 有記憶（程式裡兩個 128 維的狀態 `h`、`c`），會參考前面聽到的內容。
5. 模型每 32 ms 輸出一個介於 0～1 的語音機率。

**CNN 學出的人聲線索**：特徵是 CNN 自己學出來的，沒有人規定是什麼。下表是幫助理解的對照：

| 人聲的線索 | 頻譜上看起來像 |
|---|---|
| 母音有基頻和諧波 | 等間距的橫條紋 |
| 共振峰（formant） | 幾條較亮的能量帶 |
| 子音（s、f、t） | 高頻的雜訊塊 |
| 音節的節奏（每秒約 4～5 個） | 能量隨時間規律起伏 |
| 噪音、音樂 | 平坦的雜訊，或很穩定的長音 |

**機率 → 語音段落**（`get_speech_timestamps`，batched 模式的參數）：
- 機率 ≥ 0.5（`threshold`）才開始一段語音。
- 進入語音後，要 < 0.35（`neg_threshold` = 0.5 − 0.15）才算靜音。機率在 0.35～0.5 之間照樣當語音，避免段落被切得太碎。
- 靜音要連續 160 ms（`min_silence_duration_ms`）才真的切開。
- 每段最長 30 秒（`max_speech_duration_s`，也就是 Whisper 一次能處理的長度）：
  - 快超過時，在最後一個超過約 100 ms 的靜音處切開；
  - 找不到靜音時，就在接近 30 秒處硬切。
- 每段前後各補 400 ms（`speech_pad_ms`）。兩段之間的間隔不到 800 ms 時，就把間隔平分給前後兩段。
- 再短的語音段也保留（`min_speech_duration_ms` = 0）。

**合併送進 Whisper**（`collect_chunks`）：
- 依序把相鄰的語音段接起來，中間的靜音丟掉，直到快超過 30 秒，就成為一個送進 Whisper 的音訊片段。
- 這些片段每 16 個一批，在 GPU 上一起轉錄。
- 例：產品實測 FTX 那集時，log 寫著「VAD filter removed 00:48.118」。

**VAD 方法比較**：

| VAD 方法 | 原理 | 優點 | 缺點 |
|---|---|---|---|
| Short-time energy | 每一小段音訊的能量超過門檻就算語音 | 計算最簡單、即時 | 背景音樂、雜音也有能量，容易誤判；門檻要依環境調 |
| MFCC + GMM | 抽 MFCC 特徵，用「語音」和「非語音」兩個 GMM 比較哪個機率高 | 傳統的統計方法，比單一門檻穩 | 特徵是人工設計的；遇到沒看過的噪音，泛化差 |
| **Silero VAD（本專案）** | CNN 從頻譜學特徵，LSTM 接前文，每 32 ms 輸出語音機率 | 抗噪、跨語言；CPU 就能即時跑；faster-whisper 內建 | 特徵不可解釋；門檻仍要設定 |
| FSMN-VAD | 阿里巴巴 FunASR 的 VAD，用 FSMN（前饋序列記憶網路）建模時間序列 | 神經網路、適合串流；中文場景成熟 | 主要搭配 FunASR 使用；和英文、faster-whisper 的整合較少 |

**選 Silero 的原因**：
- podcast 有片頭音樂、廣告和背景音，需要抗噪。
- faster-whisper 內建，不用另外整合。
- ASR 選型的三個模型也能吃同一批段落，比較才公平。

**還沒確認的地方**：
- Silero 官方沒有公開完整的網路細節。「STFT 後直接接 CNN、沒有 mel 濾波器組」是依照模型結構的公開說明。
- faster-whisper 為了加速，一次把上萬個 frame 送進 ONNX 模型一起算。在這種批次寫法下，LSTM 狀態實際怎麼在 frame 之間傳遞，沒有確認。
- 「三個模型吃同一批段落」是根據 `eval/results/00-asr-selection/README.md`。當時的選型腳本不在 repo 裡。

## RAG 元件選型

ASR 的選型見上一節。以下是 RAG 其他元件（簡報 v7 起，評分 LLM 的理由寫在「評估指標 2：RAGAS」頁，其他元件的理由寫在「系統架構設計 4」的講者備註）。共同的限制是：一張 8 GB 顯卡（RTX 5060），而且產品全部在本機跑；只有評估時的評分 LLM 用外部 API。

| 元件 | 選擇 | 為什麼選它 | 代價 |
|---|---|---|---|
| LLM | `qwen3:8b`（Ollama，Q4_K_M） | 地端，資料不出本機。量化後 5.23 GB，可以和 turbo 同時在 8 GB 顯卡上跑：實測同時轉錄和提問不會 OOM，但有 1.6–2.0 GB 溢出到系統 RAM，提問慢 5–7 倍（見「上傳期間提問的延遲」）；14B 量化後約 9 GB，單獨就超過 8 GB。可以關閉 thinking 模式，回答一樣但快很多 | 8B 偏保守，用詞稍有不同就拒答 |
| Embedding | `bge-small-en-v1.5`（384 維） | 資料是英文 podcast，所以用英文專用模型。3,340 萬參數、約 130 MB，CPU 就跑得動。實測（2026-12-01）：提問時在 web 的 CPU 上，RAM 約 0.6 GB；入庫時 worker 看得到 GPU，程式沒指定裝置，所以實際在 GPU 上算，顯存約 0.3 GB | 小模型的語意理解有限，靠 BM25 和 reranker 補 |
| 向量庫 | Qdrant（server 模式） | 原生支援 dense 加 BM25 sparse 的混合檢索，在伺服器端做 RRF 融合；web 和 worker 兩個程序可以同時存取 | 多一個服務，記憶體上限 1G |
| Reranker | `BAAI/bge-reranker-base`（CPU） | cross-encoder 把問題和 chunk 一起讀，比只比向量準。在 CPU 上每題 1.32 秒（門檻 2 秒），不和 qwen 搶 GPU；CR 顯著提升 8.6 個百分點 | web 記憶體上限從 1.5G 改成 3G |
| 評分 LLM | `openai/gpt-oss-120b`（Groq API） | 比被評的 8B 強很多，而且不同家族，不會偏袒自己。120B 本機跑不動，所以用 API。它是 MoE，每次只啟用約 5B 參數，在 Groq 上快又便宜 | 每個版本約 110 萬 tokens；judge 有雜訊（見下） |

### 評分 LLM 的代價：judge 雜訊

就算 temperature 設成 0，gpt-oss-120b 在 Groq 上對同一個輸入也不保證每次給出一樣的結果。可能的雜訊來源有兩個：
- **MoE 架構動態選專家**：每個 token 會被分派給不同的專家，分派結果可能受到同一批次裡其他請求的影響，所以同一個輸入可能走到不同的專家組合。
- **付費 API 的伺服器會批次處理**：伺服器把很多人的請求放在同一批一起算，每次的批次大小和組合都不同。浮點數的加法順序一變，結果就可能差在最後幾位小數。只要有兩個 token 的機率很接近，這點差異就會讓選擇翻轉，後面整段輸出也跟著不同。這一點 dense 模型也一樣，不是 MoE 才有。

**雜訊大小沒有通用的數值**，會隨模型、服務商、prompt 和任務而不同。網路上看到的比例只能參考，不能直接套用到這個專案。本專案看到的現象，見「陳述拆多細由 judge 決定」。

**降低雜訊的方法**：
- **固定 seed**：API 可以傳 seed，讓結果盡量重現。不過這只是「盡量」，服務商不保證每次都一樣。目前 judge 沒有設 seed，只有 qwen 產生回答時設了 seed 42。
- **`reasoning_effort="low"`**：原本設成 low 是為了少花推理的 token、減少開銷。推理變短，輸出分歧的機會也比較少，副作用剛好能降低雜訊。這個效果沒有另外量過。
- **本機快取**：輸入沒變就直接用存下來的結果，不重新呼叫 judge，所以雜訊只會出現在輸入真的改變的題目上。

## 系統架構設計

和面試簡報 v7 一致：專案開始時的設計是「系統架構設計 1–5」（需求、硬體預算、選模型、實測配置、同步／非同步）；輸入和記憶體上限要等選定 V4、部署時才設，簡報放在「結論」之後的「部署：輸入與記憶體上限」。原則是先定約束、再做選擇；先實測、再定上限。數字的實測過程見 retrieval_opt 之後的「記憶體實測」和「上傳期間提問」。

**1. 需求分析：誰最不能排隊**

| 問題 | 這個專案的答案 | 影響設計 |
|---|---|---|
| 誰最不能排隊？ | 提問：使用者盯著畫面 | 提問走同步路徑，不排在上傳後面；和上傳同時發生時允許變慢 |
| 哪條路徑可以慢？ | 上傳：背景處理，晚幾分鐘沒關係 | 重的工作都往上傳放，非同步執行 |
| 資料能不能出本機？ | 不能，產品全部地端 | 模型只能在本機跑，硬體預算固定 |

**2. 硬體資源盤點與平台限制**

| 資源 | 帳面上 | 實際能用 |
|---|---|---|
| GPU 顯存 | 8 GB（RTX 5060） | 約 7.4–7.8 GB，Windows 本身用掉 0.3–0.7 GB |
| RAM | 32 GB | Docker 只能用約 15.8 GB：WSL2 預設只分到主機的一半 |
| 平台規則 | — | 顯存不夠時，NVIDIA 驅動把資料溢出到系統 RAM：不 OOM，但變慢；Ollama 跑在 Windows 上，不佔 WSL2 額度 |

**3. 選模型**：見「ASR 模型選型」和「RAG 元件選型」。

**4. 資源實測與裝置配置**（先量高峰和會不會隨輸入成長，再決定放哪裡）

| 元件 | 實測高峰 | 隨輸入成長？ | 放哪裡 | 理由 |
|---|---|---|---|---|
| qwen3:8b（Q4） | 顯存 5.77 GiB | 固定 | GPU | 最重，提問要快 |
| turbo（ASR） | 顯存：常駐約 2.3 GB，轉錄中約 2.6–3.2 GB（推算）；RAM：0.2 GB + 每小時 1.06 GB | RAM 隨音檔時長線性成長 | GPU | 轉錄量大，放 CPU 太慢 |
| reranker | RAM 約 1.6 GB | 固定 | CPU | 每題 1.32 秒，在 2 秒門檻內，不和 qwen 搶 GPU |
| embedding（bge-small） | 提問 RAM 約 0.6 GB；入庫顯存約 0.3 GB | 固定（分批算） | 提問 CPU／入庫 GPU | 提問在 web（沒有 GPU）；入庫在 worker，沒指定裝置，sentence-transformers 自動用 cuda:0 |
| BM25（FastEmbed） | RAM 增加不到 1 MiB | 固定 | CPU | 只有斷詞、詞幹和 hash，不是神經網路 |

- GPU 加總放不下：turbo 2.6–3.2 GB + qwen 約 6.2 GB ≈ 8.8–9.4 GB。同時發生時溢出 1.6–2.0 GB，提問慢 5–7 倍，但不必排在上傳後面，符合第 1 點的取捨。改進方向：轉錄完先卸載 turbo，或用 GPU 鎖讓提問先跑（見「可改進的提案」）。
- 一定要實測：turbo 的 RAM 推算解碼後每小時 0.23 GB，實測每小時 1.06 GB，差 4 倍多，而這個斜率決定了部署時的上限。

**5. 架構元件與設計依據**

| 設計 | 從哪個約束推出來 |
|---|---|
| Celery + Redis：上傳後馬上回 processing，前端輪詢 /status | 轉錄要好幾分鐘（96 分鐘的音檔約 5 分鐘），HTTP 不能一直等 |
| worker concurrency = 1：多個上傳排隊 | 8 GB 顯卡一次只承受一個 turbo |
| web 和 worker 分成兩個容器 | 資源特性不同：worker 用 GPU、跑很久、RAM 隨音檔成長；web 要低延遲。記憶體上限要分開設 |
| Qdrant 用 server 模式，獨立一個容器 | web 和 worker 兩個程序要同時讀寫同一個索引；原生支援 dense + BM25 混合檢索和伺服器端 RRF |

選定 V4 之後再加上：每集摘要在上傳時用 qwen 寫一次、存進索引，提問時不必再多呼叫 LLM，提問延遲不會因為摘要變長。

**部署：輸入限制**（選定 V4 之後；2026-12-01 已套用）

| 依目前情況推導 | 上限 |
|---|---|
| 評估資料（Acquired 27 集）最長一集 4.29 小時；worker RAM 高峰 0.2 + 1.06 × 4.5 ≈ 5.0 GB，放得進 7G | 時長 ≤ 4.5 小時 |
| 4.5 小時 × 256 kbps（常見最高的 mp3 位元率）≈ 518 MB；16 kHz 單聲道 wav 也約 518 MB。600 MB 涵蓋它們，再留約 15% 給標籤和誤差。後端分段寫入磁碟，web 的 RAM 不隨檔案變大 | 檔案 ≤ 600 MB |
| 只擋大小擋不住長音檔：600 MB 的 128 kbps mp3 約 10 小時 | 時長和大小都檢查 |

上限的 MB 都以 1024 × 1024 bytes 計（後端和 Streamlit 相同），600 MB = 629,145,600 bytes。原本設 500 MB（524,288,000 bytes），只比 518 MB 多約 1%，2026-12-01 改成 600。

**部署：容器記憶體配置**（docker-compose，2026-12-01 已套用；原本 worker 6G、frontend 未設上限）

| 服務 | 計算 | 上限 |
|---|---|---|
| redis | 只存任務佇列和狀態（檔名、task id），量很小；給固定的保守值 | 512M |
| qdrant | 實測 anon 134 MiB（產品 282 點 + 9 個評估 collection 約 7.3 萬點）；其餘是 mmap 頁面快取，可回收 | 1G |
| web | reranker 實測高峰約 1.6 GB，加上同時兩題和伺服器本身 | 3G |
| worker | 0.2 + 1.06 × 4.5 ≈ 5.0 GB（4.29 小時的 amazoncom 實測 5.1 GB），再留約 2 GB | 7G |
| frontend | 實測 600 MB 上傳 anon 高峰 2,395 MiB（約檔案的 4 倍），再留約 0.7 GB | 3G |
| 合計 | ≤ WSL2 約 15.8 GB（主機 32 GB 的一半），留約 8% | 14.5G |

## 評估指標

統計方法（成對 bootstrap、信賴區間、顯著水準）的白話說明和舉例見 `docs/evaluation-statistics.md`。

### ASR 指標

拿 ASR 逐字稿和 27 集的參考逐字稿比對（`eval/acqpod/asr/metrics.py`、`keywords.py`），報 27 集合計和逐集數字。

| 指標 | 怎麼算 | 範圍 | 量的是什麼 |
|---|---|---|---|
| WER | 字詞錯誤率。先正規化：小寫、去標點、去 um/uh 等口頭語、去講者標籤、去開頭免責聲明。 | 27 集全文，扣掉凍結的 66 段排除區段 | 整體轉錄準確度 |
| 專有名詞召回 | 參考稿裡首字母大寫、不在句首的詞（排除 I 系列詞和排除區段內的詞），看 ASR 稿裡有沒有出現。報不重複和出現次數兩種。 | 11,276 個不重複詞、40,604 次出現 | 名字拼得對不對，是 data_opt 的主要目標 |
| 答案關鍵詞召回 | 從 80 題的 `human_answer` 抽出的關鍵詞（LLM 起草、使用者確認後凍結），看 ASR 稿裡有沒有出現。比對時統一數字寫法、忽略字與字之間的空格。 | 156 個關鍵詞，參考稿裡找得到 131 個 | ASR 有沒有弄壞答案所在的文字 |

- **排除區段**：用 baseline 找出「連續 ≥ 30 字對不上」的區段一次，使用者確認是廣告或片頭片尾後凍結，所有實驗共用。只用來讓 WER 計分公平，不能拿來刪逐字稿。
- **泛化程度**：三個指標都是量尺，不是方法的輸入。方法用的詞表只取自 metadata 和 27 集以外的 173 集，沒有碰評估資料。
  - 專有名詞召回的範圍廣、和題目無關，最能代表整體的 ASR 品質，所以規則 1 以它判斷。
  - 答案關鍵詞只來自這 80 題，數量少，綁定在題目上。它只當「不能變差」的護欄和事後診斷；拿它來挑方法或調參數，會 overfit 到這 70 題。

### RAG 指標

#### 評估框架：RAGAS

RAG 的品質用 [RAGAS](https://docs.ragas.io/)（Retrieval Augmented Generation Assessment）評估，版本 0.4.4，使用新版的 collections API（`ragas.metrics.collections`）。

- **做法是 LLM-as-a-judge**：RAGAS 為每個指標寫好固定的 prompt（指標說明加上 few-shot 範例），把題目、檢索到的 chunk、回答、標準答案填進去，交給一個 judge LLM 做判斷，例如「這條陳述能不能從 chunk 推得」「這個 chunk 對回答有沒有用」。RAGAS 再用固定的公式，把 judge 的逐條判斷算成 0%～100% 的分數。
- **judge LLM**：Groq 上的 `openai/gpt-oss-120b`，和被評的 qwen3:8b 是不同的模型。judge 只負責判斷，分數的公式在 RAGAS 程式裡，不是 judge 自己給分。
- **為什麼用 RAGAS**：它把 RAG 拆成「檢索」和「生成」兩段各自評分，能看出問題出在哪一段；prompt 和公式公開而且固定，不同變體用同一把尺比。
- 程式在 `eval/acqpod/judge/groq.py`（judge 和指標設定）與 `score.py`、`score_paid.py`（逐題評分）。每題 0%～100%，越高越好；計分 70 題。

#### 四個指標

| 指標 | 階段 | 一句話 | 在採用規則裡的角色 |
|---|---|---|---|
| Context Recall（CR） | 檢索 | 標準答案的陳述，有幾成在前 5 個 chunk 裡找得到依據 | data_opt 的護欄；第 4 步的主指標 |
| Context Precision（CP） | 檢索 | 前 5 個 chunk 裡有用的 chunk，是不是排在前面 | 第 4 步和 CR 並列 |
| Faithfulness | 生成 | qwen 回答裡的陳述，有幾成在前 5 個 chunk 裡找得到依據 | 只報告 |
| Answer Correctness（AC） | 生成 | qwen 回答和標準答案的事實 F1，加上語意相似度 | data_opt 的護欄 |

每題送給評分的四個欄位：

| 欄位 | 內容 |
|---|---|
| `user_input` | 題目 |
| `retrieved_contexts` | 檢索到的 5 個 chunk（有前後段視窗時是 5 個窗口），依名次排列 |
| `response` | qwen 的回答 |
| `reference` | 標準答案（`human_answer`） |

CR、CP 只用題目、chunk 和標準答案，不看 qwen 的回答，所以拒答不影響這兩個指標。

#### 送給 judge 的請求格式（payload）

每一次呼叫都是一個 Groq chat completions 請求（`POST https://api.groq.com/openai/v1/chat/completions`）。RAGAS 透過 instructor 的 JSON 模式送出，所以每個請求都有兩則訊息：instructor 加的 system 訊息（要求照 JSON schema 回覆），以及 RAGAS 組好的 user 訊息（指標說明、schema、範例、本題輸入）。以下是實際攔下的 Context Precision 請求（用假的 transport 記錄，沒有送出；範例和 schema 的內文以 … 省略）：

```json
{
  "model": "openai/gpt-oss-120b",
  "messages": [
    {"role": "system",
     "content": "As a genius expert, your task is to understand the content and provide the parsed objects in json that match the following json_schema:\n\n{ …ContextPrecisionOutput 的 JSON schema… }\n\nMake sure to return an instance of the JSON, not the schema itself"},
    {"role": "user",
     "content": "Given question, answer and context verify if the context was useful in arriving at the given answer. Give verdict as \"1\" if useful and \"0\" if not with json output.\nPlease return the output in a JSON format that complies with the following schema as specified in JSON Schema:\n{ …schema… }Do not use single quotes in your response but double quotes,properly escaped with a backslash.\n\n--------EXAMPLES-----------\nExample 1\nInput: { … }\nOutput: { … }\n…\n-----------------------------\n\nNow perform the same with the following input\ninput: {\n    \"question\": \"<題目>\",\n    \"context\": \"<一個 chunk>\",\n    \"answer\": \"<標準答案>\"\n}\nOutput: "}
  ],
  "temperature": 0.0,
  "top_p": 0.1,
  "max_tokens": 4096,
  "reasoning_effort": "low",
  "response_format": {"type": "json_object"}
}
```

- `temperature` 0、`reasoning_effort` "low"、`max_tokens` 4096 是我們設定的；`top_p` 0.1 是 RAGAS 的預設值。`max_tokens` 調到 4096，是因為 gpt-oss 會把一部分 token 花在推理上，RAGAS 預設的 1024 會截斷較長的回覆。
- user 訊息的組成固定是四段（`ragas/prompt/metrics/base_prompt.py` 的 `to_string`）：
  1. 指標說明（instruction）
  2. 輸出的 JSON schema
  3. 範例（few-shot）
  4. 本題的輸入，以 JSON 呈現

  前三段在同一個指標裡每次都一樣，所以能命中 Groq 的 prefix cache（見 data_opt 的「評分快取」）。
- judge 回覆的是一個 JSON 物件，instructor 依 schema 解析；每題每個指標的原始回覆存在 `ragas.jsonl` 的 `judge_replies`。

#### Context Recall（CR）

**每題呼叫 1 次**：5 個 chunk 用換行接成一段 context，連同題目和標準答案一起送出。

**prompt 的指標說明**（原文）：
> Given a context and an answer, analyze each statement in the answer and classify if the statement can be attributed to the given context or not.
> Use only binary classification: 1 if the statement can be attributed to the context, 0 if it cannot.
> Provide detailed reasoning for each classification.

- 輸入：`{"question": 題目, "context": 5 個 chunk 接起來, "answer": 標準答案}`。這裡的 `answer` 是標準答案，不是 qwen 的回答。
- 範例：3 個（Einstein 生平、2020 板球世界盃、世界最高峰）。
- 輸出：`{"classifications": [{"statement": "…", "reason": "…", "attributed": 0 或 1}, …]}`，judge 自己把標準答案拆成陳述，逐條判斷。

**計算**：CR = 可歸因（attributed = 1）的陳述數 ÷ 陳述總數。

例：標準答案被拆成 2 條陳述，其中 1 條在 chunk 裡找得到 → CR = 1 ÷ 2 = 50%。

**多數題目的分母是 1**，所以 CR 常常只有 0% 或 100%：
- 標準答案（`human_answer`）很短。計分的 70 題裡，57 題（81.4%）只有一句；字數中位數 5.5 個英文字，最長 82 個。
- 9 個版本 × 70 題的 CR 判定（共 628 個，baseline 有 2 題沒存 judge 回覆）裡，500 個（79.6%）只拆成 1 條陳述。拆成 2 條的有 76 個，3 條 41 個，4 條以上 11 個。

#### Context Precision（CP）

**每題呼叫 5 次**：每個 chunk 各問一次，依名次順序。

**prompt 的指標說明**（原文）：
> Given question, answer and context verify if the context was useful in arriving at the given answer. Give verdict as "1" if useful and "0" if not with json output.

- 輸入：`{"question": 題目, "context": 一個 chunk, "answer": 標準答案}`
- 範例：3 個（同 CR 的三個主題）。
- 輸出：`{"reason": "…", "verdict": 0 或 1}`

**計算**（average precision）：依名次逐一累計，第 k 名有用時，取「前 k 名裡有用的比例」；CP = 這些比例的總和 ÷ 有用的 chunk 數。5 個都沒用時 CP = 0%。

例：5 個 chunk 的判定依序是 1、0、1、0、0。
- 第 1 名有用：前 1 名有 1 個有用 → 1/1 = 100%
- 第 3 名有用：前 3 名有 2 個有用 → 2/3 = 66.7%
- CP = (100% + 66.7%) ÷ 2 = 83.3%

同樣是 2 個有用的 chunk，排在第 1、2 名時 CP = 100%，排在第 4、5 名時 CP = (1/4 + 2/5) ÷ 2 = 32.5%。所以 CP 衡量的是「有用的 chunk 排得多前面」。

寫成公式：CP = Σ(Precision@k × v_k) ÷ 有用的 chunk 數。v_k 是第 k 名的判定（1 或 0），Precision@k 是前 k 名裡有用的比例。RAGAS 0.4.4 的實作（`context_precision/metric.py` 的 `_calculate_average_precision`）的分母多加了 1e-10，所以 5 個都沒用時是 0%。

實例：q23 在 V4 的判定是 1、0、1、1、0。Precision@k × v_k 依序是 100%、0、66.7%、75%、0，加起來 241.7%，除以 3 得到 80.6%，和 `ragas.jsonl` 的 0.8056 一致。

#### Faithfulness

**每題呼叫 2 次**。

1. **拆陳述**：把 qwen 的回答拆成不含代名詞的獨立陳述。
   > Given a question and an answer, analyze the complexity of each sentence in the answer. Break down each sentence into one or more fully understandable statements. Ensure that no pronouns are used in any statement.
   - 輸入：`{"question": 題目, "answer": qwen 的回答}`；範例 1 個（Einstein）。
   - 輸出：`{"statements": ["…", …]}`
2. **逐條判斷**：每條陳述能不能從 5 個 chunk（用換行接成一段）直接推得。
   > Your task is to judge the faithfulness of a series of statements based on a given context. For each statement you must return verdict as 1 if the statement can be directly inferred based on the context or 0 if the statement can not be directly inferred based on the context.
   - 輸入：`{"context": 5 個 chunk 接起來, "statements": [第 1 步的陳述]}`；範例 1 個（學生 John）。
   - 輸出：`{"statements": [{"statement": "…", "reason": "…", "verdict": 0 或 1}, …]}`

**計算**：Faithfulness = verdict = 1 的陳述數 ÷ 陳述總數。

- 第 1 步拆不出任何陳述時是 0 ÷ 0，RAGAS 回傳 NaN。qwen 拒答時常常這樣，那一題的 Faithfulness 就不計，所以 n 會少於 70。
- Faithfulness 只檢查「回答有沒有根據 chunk」，不檢查 chunk 本身對不對。逐字稿拼錯時，qwen 照著寫，Faithfulness 仍然是滿分。

#### Answer Correctness（AC）

**每題呼叫 3 次**，再加上本機的 embedding 計算。

1. **拆 qwen 回答的陳述**：和 Faithfulness 第 1 步同一個 prompt。
2. **拆標準答案的陳述**：同一個 prompt，`answer` 換成標準答案。
3. **分類**：把兩邊的陳述分成 TP、FP、FN。
   > Given a ground truth and an answer statements, analyze each statement and classify them in one of the following categories: TP (true positive): statements that are present in answer that are also directly supported by the one or more statements in ground truth, FP (false positive): statements present in the answer but not directly supported by any statement in ground truth, FN (false negative): statements found in the ground truth but not present in answer. Each statement can only belong to one of the categories. Provide a reason for each classification.
   - 輸入：`{"question": 題目, "answer": [回答的陳述], "ground_truth": [標準答案的陳述]}`；範例 2 個（太陽的能量來源、水的沸點）。
   - 輸出：`{"TP": [{"statement", "reason"}, …], "FP": […], "FN": […]}`
4. **語意相似度**：不呼叫 judge。用 `BAAI/bge-small-en-v1.5` 把回答和標準答案各轉成向量，算 cosine 相似度。

**計算**
- 事實 F1：precision = TP ÷ (TP + FP)，recall = TP ÷ (TP + FN)，F1 = 2 × precision × recall ÷ (precision + recall)。
- AC = 0.75 × 事實 F1 ＋ 0.25 × 語意相似度。

例：回答拆成 2 條陳述，1 條和標準答案相符（TP = 1）、1 條是標準答案沒有的（FP = 1）；標準答案的 1 條都有被涵蓋（FN = 0）。precision 50%、recall 100%，F1 = 66.7%。語意相似度 85% 時，AC = 0.75 × 66.7% + 0.25 × 85% = 71.3%。

RAGAS prompt 裡的範例（問太陽靠什麼發光、主要功能是什麼）實際算一次：
- 回答說「核分裂」，是錯的，算 FP。「提供光」算 TP。標準答案的 5 條裡有 5 條沒被涵蓋，算 FN。
- precision 1/2 = 50%，recall 1/6 = 16.7%，F1 = 25.0%。
- 語意相似度用專案的 `BAAI/bge-small-en-v1.5` 算：把範例的陳述接成文字，cosine 是 90.0%（2026-11-30 實測）。
- AC = 0.75 × 25.0% + 0.25 × 90.0% = 41.2%。

錯的答案和標準答案講的是同一個主題，所以語意相似度還是很高。這就是事實 F1 要占 75% 的原因。

- **拒答的修正**：RAGAS 在回答拆不出陳述時，把事實 F1 當成 100%（「assume perfect match」）。我們改成：回答沒有陳述、標準答案有陳述時，事實 F1 算 0%，也就是 AC 只剩語意相似度那一部分（原分數減 75 個百分點）。不需要重新呼叫 judge，見「評分規則的修正」。

#### 陳述拆多細由 judge 決定（分數變動的來源之一）

CR、Faithfulness 和 AC 的事實 F1，第一步都是讓 judge 把文字拆成陳述。拆多細沒有固定字數，是 judge 照 prompt 自己決定的，所以換 judge 模型或重跑，句數都可能不一樣，分母跟著變。以下統計 9 個評過分的版本（baseline、data_opt 的 4 個實驗、V1～V4）× 70 題的 judge 回覆，每個版本 628 個有回覆的題次（2026-11-30）：

| 觀察 | 結果 |
|---|---|
| 同一句標準答案，CR 和 AC（第 2 步）的 prompt 拆出的句數不同 | 628 個裡有 244 個（38.9%）。例如 q01「December 9,2020 at $68 per share」，9 個版本都是 CR 拆 1 條、AC 拆 2 條 |
| AC 第 2 步的輸入完全相同（題目加標準答案），9 次執行的句數不一致 | 70 題裡 9 題。例如 q11 是 6 或 8 條，q24 是 3 或 5 條，q39 是 1 到 3 條 |
| 同一個 qwen 回答、同一個 prompt（Faithfulness 第 1 步和 AC 第 1 步）拆出的句數不同 | 628 個裡 69 個（11.0%） |
| CR 在 9 個版本間句數不一致（輸入的 context 不同） | 70 題裡 8 題，例如 q14 是 1 或 4 條 |

- judge 的 temperature 已經是 0，還是會有這種變動。
- 句數直接改變分母。例如回答同樣涵蓋 2 條，標準答案拆成 3 條時 recall 是 66.7%，拆成 5 條時只有 40.0%。
- 我們的應對方式：
  - 固定 judge（gpt-oss-120b、temperature 0）；
  - 用本機快取保存 judge 的回覆，輸入沒變就不重評；
  - 所有版本用同一個 judge 做成對比較，不拿不同 judge 的分數互比。
- 統計用的程式是一次性的，沒有放進 repo。重算方法：讀 `eval/results/**/ragas.jsonl` 的 `judge_replies`，數以下三種回覆的條數：
  - `context_recall` 的 `classifications`；
  - `answer_correctness` 第 1、2 次回覆的 `statements`；
  - `faithfulness` 第 1 次回覆的 `statements`。

#### 每題的呼叫次數

| 指標 | judge 呼叫 | 其他 |
|---|---|---|
| Context Precision | 5（每個 chunk 一次） | |
| Context Recall | 1 | |
| Faithfulness | 2（拆陳述、判斷） | |
| Answer Correctness | 3（拆回答、拆標準答案、分類） | 本機 embedding |
| **合計** | **11** | |

70 題全部評一次是 770 次呼叫、約 110–120 萬 tokens。本機快取命中的部分不會再呼叫（見 data_opt 的「評分快取」）。

## 1. baseline

產品原本的管線：turbo ASR 逐字稿直接建索引（collection `acqpod_baseline`，4,445 個 chunk），不做任何優化。

**ASR 指標**（27 集合計，比對 27 集的參考稿）

| WER | 專有名詞（不重複） | 專有名詞（出現次數） | 答案關鍵詞 |
|---|---|---|---|
| 15.43% | 10,258 / 11,276 | 37,806 / 40,604 | 130 / 156 |

參考稿裡找得到的答案關鍵詞是 131 / 156。

**RAG 指標**

| Context Precision | Context Recall | Faithfulness | Answer Correctness |
|---|---|---|---|
| 64.6%（n=70） | 81.7%（n=70） | 81.2%（n=67） | 59.0%（n=70） |

Answer Correctness 已套用拒答修正，見下方「評分規則的修正」。

**觀察**
- **拒答 7 題**：q06、q28、q34、q40、q43、q49、q80。qwen 回的都是提示詞規定的那一句「The answer cannot be found in the documents.」。原因見 data_opt 的拒答分析。
- **Faithfulness 只有 67 題**：拒答拆不出任何陳述時，Faithfulness 是 0 ÷ 0，RAGAS 回傳 NaN。7 題拒答裡有 3 題（q28、q40、q80）是這種情況。另外 4 題，judge 把拒答那句話當成一條陳述，所以照常有分數。

## 2. data_opt（ASR 逐字稿優化）

目標：提高逐字稿裡專有名詞的正確率，同時讓 RAG 不變差。

**採用規則**（spec 第 3 步，事先固定）
1. **規則 1：ASR 指標。** 以 27 集合計判斷：WER 下降 ≥ 0.3 個百分點，或專有名詞（不重複）多對 ≥ 2 個；而且沒有變差：WER 上升 < 0.2 個百分點、專有名詞（不重複）少對 ≤ 1 個、答案關鍵詞少對 0 個。沒通過的變體原則上不跑 RAG。
2. **規則 2：RAG 護欄。** Context Recall 和 Answer Correctness 都不能比 baseline 顯著變差（成對 bootstrap，信賴區間上限 < 0 才算顯著變差）。不要求顯著變好，因為改對一百多處專有名詞的幅度太小，70 題測不出顯著進步。Faithfulness 和 Context Precision 會計算並報告，但不進採用規則。
3. **規則 3：組合。** 多個變體通過時可以組合，組合也要重新過規則 1、2。都不通過時 data_opt = baseline。

**事後修訂**：答案關鍵詞的比對方式是看到結果後才修訂的（`556973a`），改成忽略空格（`Mac OS` 等於 `macOS`），而且數字只從真正的英文數字詞轉換。

**防止偷看答案**：專有名詞清單和提示詞只能來自 `acquired_metadata.csv` 或 27 集以外 173 集的逐字稿，不能來自這 27 集的參考逐字稿或 `human_answer`。

### 實驗方法

#### 實驗 1 `prompt`：轉錄時提示專有名詞

**為什麼要做**：Whisper 不認得少見的人名和公司名。轉錄前先告訴它這一集會出現哪些名字，有機會直接拼對。

**做法**
- 用 faster-whisper 重新轉錄 27 集。每集的提示是該集標題（metadata）加上詞表前 60 個名字。
- 詞表（`eval/acqpod/asr/glossary.py`）：metadata 標題裡的大寫詞，加上 27 集以外 173 集逐字稿裡、不在句首且出現 ≥ 3 次的大寫詞，依出現次數排序。
- 版本：
  - `prompt`：用 `initial_prompt` 給提示。**採用這個跑護欄。**
  - `hotwords`：同樣的內容改用 `hotwords` 給。在 `BatchedInferencePipeline` 裡兩者都放在每一段的「前文」位置，提示也沒超過 223 token 的截斷長度，所以結果幾乎相同（專有名詞 +22 對 +25）。只做到規則 1。

**initial prompt 怎麼作用**（文字提示怎麼影響語音轉錄）
- Whisper 分成兩半：
  - **Encoder（聽）**：PyAV 先把 mp3／m4a／wav 解成 16 kHz 波形（這才是「音檔解碼」，和提示無關），再轉成 log-mel 頻譜，每 30 秒輸出一串聲學特徵。
  - **Decoder（寫）**：本質上是一個小型語言模型，一次產生一個文字 token。每一步同時看聲學特徵（cross-attention，聽到什麼）和前面已經有的文字（self-attention，前文寫了什麼）。
- initial prompt 放在 decoder 文字序列的最前面，假裝是上一段的逐字稿：`<|startofprev|> 提示文字 <|startoftranscript|><|en|><|transcribe|>`，之後才是 decoder 產生的逐字稿。所以是文字接在文字前面，不是接在音檔前面。
- 為什麼有用：聽到一個像「維特比」的音時，decoder 要在 Viterbi、Vitterbi、Witterby 之間選；前文出現過 Andrew Viterbi，語言模型就偏向這個拼法。這發生在轉錄當下，是事前提示；事後校正是 `llm` 變體在做的事。
- 限制：Whisper 本來就會把上一段的轉錄結果當前文（condition on previous text），initial prompt 只是人工塞一段；faster-whisper 的批次模式每段獨立轉錄，所以提示會接在每一個 30 秒片段前面。它只會「偏向」提示裡的拼法，聲音差太多時還是照聲音寫，這是 `prompt` 只多拼對約 0.3% 專有名詞的原因之一。

**已知問題**
- 整集重新轉錄，標點和斷句幾乎處處不同：檢索到的前 5 名共 400 個 chunk 裡，只有 3 個和 baseline 一字不差。chunk 切點因此全部移動。
- 產品上傳的音檔沒有 metadata，採用的話要另外決定集數標題從哪裡來。

**全量結果**：27 集重新轉錄完成，專有名詞多對 25 個（出現次數 +130）。

#### 實驗 2 `dict`：字典校正（只做到規則 1）

轉錄後用同一份詞表做字形相近比對替換，27 集只替換了 39 處，專有名詞 +3。效果太小，使用者決定不跑護欄。

#### 實驗 3 `llm`：qwen 看上下文校正拼字

**為什麼要做**：轉錄後再讓 LLM 參考詞表和上下文，把拼錯的名字改對，不需要重新轉錄。

**做法**（`eval/acqpod/asr/llm_correct.py`）
- 來源是 baseline 的逐字稿，切成約 300 字一段（在句尾切）。
- 每段連同詞表前 60 個名字和該集標題交給 qwen3:8b，prompt 要求「只改拼錯的字，不改寫、不增刪句子」。
- 字數變化超過 5% 的段落退回原文，避免 qwen 改寫或漏句。

**已知問題**
- 改對和改錯大致互相抵銷：
  - 改對：Sinegal、Andersen
  - 改錯：LVMH→LVM、McKenzie→Bezos
- 上傳時要多跑一次 qwen。

**全量結果**：2,503 段裡退回 67 段。專有名詞多對 24 個（出現次數 +102）。前 5 名的 400 個 chunk 裡有 67 個和 baseline 一字不差。

#### 規則 3 `prompt_llm`：實驗 1 加實驗 3

**為什麼要做**：`prompt` 和 `llm` 都通過規則 1、2，依規則 3 組合。

**做法**：在 `prompt` 的逐字稿上再跑一次 `llm` 校正，設定和實驗 3 相同。

**已知問題**：同時繼承兩者的問題，也就是整集重新轉錄造成的切點變動、集數標題來源，以及 qwen 的改錯。

**全量結果**：專有名詞多對 38 個（出現次數 +189），是所有變體裡最多的。

#### 實驗 4 `adcut`：刪除廣告

**為什麼要做**
- 逐字稿和索引裡都還有贊助口播和節目自我推銷。
- 用關鍵詞粗估，baseline 前 5 名的 400 個 chunk 裡約有 27 個像廣告，其中包括 CR 沒拿滿分的 q06、q24、q34、q45、q46、q48。
- 不能直接用凍結的 66 段廣告區段：那些區段是拿 ASR 稿和參考稿逐字比對找出來的，只用來讓 WER 計分公平，拿來刪逐字稿等於偷看答案。產品端上傳音檔時也沒有參考稿可以比對。

**做法**（`eval/acqpod/asr/ad_cut.py`，來源是 baseline 的逐字稿）
1. **贊助口播用規則切，不經過 qwen。**
   - 從開頭句型「now is a great time to talk about / tell you about / thank …」，刪到結尾的「xxx.com slash acquired」。
   - 兩者相距超過 450 字就不切。
   - 開頭句型前面如果是一長串沒有標點的正文，就從句型本身開始切。
2. **其餘的自我推銷交給 qwen。** 口播切掉之後，只把含推銷用語的段落（例如「slash acquired」「friends of the show」「LP」「sponsor」）切成編號句子交給 qwen3:8b。qwen 只回答哪幾句是推銷，程式刪掉那幾句，其他句子一字不改。

**偵測器的版本**（用 doordash 試跑後修訂，屬於事後調整）

| 版本 | 做法 | doordash 結果 | 問題 |
|---|---|---|---|
| 第 1 版 | 每一段都交給 qwen 逐句判斷 | 刪 81 句：廣告約 35 句、誤刪正文約 25 句、carve-outs 約 17 句 | 誤刪正文，例如故事開頭「So we start … on the Stanford campus in the fall of 2012」 |
| 第 2 版 | 只有含推銷用語的段落才交給 qwen；prompt 明說大部分句子不是廣告、故事內容和 carve-outs 都不算；縮寫不斷句 | 94 段送出 15 段，刪 28 句：廣告 25 句、誤刪正文 1 句 | 漏刪：一段口播約 400 字、跨好幾段，中間的段落沒有推銷用語，所以留下來 |
| **第 3 版（採用）** | 上面的做法：口播用規則切，自我推銷交給 qwen | Legora、Vanta、Statsig 整段刪除；LP、Slack、email、訂閱的宣傳也刪除 | 見下方已知問題 |

**採用規則的例外**：使用者決定規則 1 沒過也照樣跑規則 2，重點是看 Context Precision 和 Context Recall 有沒有進步。

**已知問題**
- **規則沒切到的口播殘段。** 例如 doordash 的 ServiceNow 緊接在 LP 宣傳後面，ASR 稿裡沒有開頭句型，中間約 150 字的產品介紹留了下來。Vanta 的網址句被拼接到別的位置時也會留下。
- **qwen 誤刪了約 30～40 句正文**，約占它刪除量的 7%。這些段落剛好含有推銷用語，例如「ad」「friends of the show」，qwen 就把同一段裡在講廣告或品牌的正文一起刪掉。例如：
  - Berkshire：Geico 的故事，包括「Warren … loads up on Geico」。
  - Visa：約 9 句 Apple Pay 手續費的分析。
  - Disney+：訪談中「nobody eats lunch alone」那一段。
  - FTX：「2021 上半年營收翻倍」「Tom Brady 和 Gisele 拍了 FTX 廣告」。
  - NBA：球員經營個人品牌的策略。
  - 70 題裡沒有直接問到這些內容的題目。
- 上傳時要多跑一次 qwen。

**全量結果**
- 27 集共刪 2,685 句、40,091 字，qwen 的回覆全部解析成功。
  - 規則切掉的口播：99 段、2,184 句、31,388 字，都是口播。
  - qwen 刪的自我推銷：165 段送出，刪 501 句、8,703 字。大多是 LP、ACQ2、Slack、周邊商品、免責聲明、片尾「We'll see you next time」和片尾歌詞。
- **ASR 稿裡的廣告是動態插入的，27 集都一樣。** 每集大多是同樣 4 段，長度也幾乎固定：Statsig 約 164 字、ServiceNow 約 298 字、Legora 約 387 字、Vanta 約 420 字。同一段廣告文字在索引裡重複了二十幾次，會在不同集之間互相干擾檢索。
- 結果檔：刪除的句子在 `eval/results/03-asr/transcripts/adcut/removed/`，統計在 `stats.json`。

### 規則 1（ASR 指標）結果

增減都是相對於 baseline（WER 15.43%、專有名詞不重複 10,258 / 11,276、出現次數 37,806 / 40,604、答案關鍵詞 130 / 156）。

| 變體 | WER | 專有名詞（不重複） | 專有名詞（出現次數） | 出現次數占全部的比例 | 答案關鍵詞 | 規則 1 |
|---|---|---|---|---|---|---|
| `prompt` | 15.42% | +25 | +130 | +0.32% | 130（±0） | ✅ |
| `hotwords` | 15.43% | +22 | +128 | +0.32% | 130（±0） | ✅（未跑護欄） |
| `dict` | 15.42% | +3 | +8 | +0.02% | 130（±0） | ✅（未跑護欄） |
| `llm` | 15.43% | +24 | +102 | +0.25% | 131（+1） | ✅ |
| `prompt_llm` | 15.44% | +38 | +189 | +0.47% | 130（±0） | ✅ |
| `adcut` | 15.60% | −150 | −478 | −1.18% | 130（±0） | ❌ |

**觀察**
- **ASR 的改善都很小。** 通過的變體都是靠專有名詞（不重複）多對 ≥ 2 個過關，WER 幾乎沒變，差距不到 0.01 個百分點。
- **WER 的精確值**（小數點後三位）：baseline 15.427%、`prompt` 15.424%、`llm` 15.428%、`prompt_llm` 15.442%、`adcut` 15.596%。`prompt_llm` 比 baseline 高 0.015 個百分點、`llm` 高 0.001 個百分點，都在「WER 上升 < 0.2 個百分點」的容許範圍內，所以依凍結的規則算通過（2026-12-01 使用者確認照原規則）。
- **`prompt`**：改對的專有名詞出現 130 次，只占全部 40,604 次的 0.32%，答案關鍵詞的數量完全沒變。
- **`llm`**：改對 102 次，占 0.25%。答案關鍵詞多對 1 個，是唯一有多對的變體。但改對和改錯互相抵銷。
- **`prompt_llm`**：改對 189 次，占 0.47%，是改善最多的。大約是兩者單獨相加（+130、+102）扣掉重疊的部分，但答案關鍵詞的數量也完全沒變。
- **`adcut`**：專有名詞少對 478 次（−1.18%），WER 上升 0.17 個百分點。
  - 參考稿裡本來就有同樣的口播和節目宣傳，所以刪掉它們，在 ASR 指標上一定是扣分。少掉的詞大多是 vanta、servicenow、statsig、pilot、lp、soc、iso、acq2，加上 qwen 誤刪的正文詞，例如 brady、geico 一帶。
  - 規則 1 衡量的是「和參考稿一樣」，不是「對檢索有沒有幫助」，所以這個實驗本來就預期過不了規則 1。
- **結論：** 沒有任何一個變體在 ASR 上改動到答案所在的文字（答案關鍵詞都維持 130 個左右）。所以規則 2 裡的變化，不太可能來自「答案被拼對」。

### 80 題 LLM 回答情況

**完成題數**：5 個 run（baseline 和 4 個變體）都由 qwen 回答完 80 題，沒有空白回答。計分用其中 70 題。已排除的 10 題裡也有拒答（q12、q54 每個 run 都拒答），但不計分，下面只看 70 題。

**拒答題數**（70 題內）

| | baseline | `prompt` | `llm` | `prompt_llm` | `adcut` |
|---|---|---|---|---|---|
| 拒答題數 | 7 | 6 | 7 | 4 | 9 |

**拒答的題目**

「答案在不在前 5 名」是用答案關鍵詞比對檢索到的 5 個 chunk，並參考 Context Recall（CR）。這是事後診斷，不能拿來優化。

| 題目 | baseline | prompt | llm | prompt_llm | adcut | 答案在不在前 5 個 chunk 裡 |
|---|---|---|---|---|---|---|
| q06 Costco 多久賺到 10 億 | 拒答 | **有答** | 拒答 | **有答** | 拒答 | 只有 prompt、prompt_llm 在 |
| q28 SpaceX 員工數 | 拒答 | 拒答 | 拒答 | 拒答 | 拒答 | 五個都不在 |
| q40 啟發 DoorDash 的店主 | 拒答 | **有答** | 拒答 | **有答** | 拒答 | 只有 prompt、prompt_llm 在 |
| q80 Trip Hawkins 最喜歡的遊戲 | 拒答 | 拒答 | 拒答 | 拒答 | 拒答 | 五個都不在（前 5 名被 Nintendo 那集佔走） |
| q34 Hedy 的專利 | 拒答 | 拒答 | 拒答 | 拒答 | **有答** | baseline、llm 只找到部分；prompt、prompt_llm、adcut 的 CR = 100% |
| q43 Ben Franklin 店的租金比例 | 拒答 | 拒答 | 拒答 | **有答**（AC = 100%） | 拒答 | baseline、llm、prompt_llm 在；prompt、adcut 不在 |
| q49 John Foley 的持股 | 拒答 | **有答** | 拒答 | **有答** | **有答** | 五個都在 |
| q10 資訊理論 | 有答 | 拒答 | 有答 | 有答 | 有答 | prompt 的 CR = 100% |
| q14 Werner Vogels 的 Quora 文 | 有答 | 拒答 | 有答 | 有答 | 拒答 | prompt 只找到部分；prompt_llm 不在；adcut 的 CR = 100% |
| q08 Arnault 家族出資收購 Boussac 的金額 | 有答 | 有答 | 有答 | 拒答 | 有答 | prompt_llm 不在 |
| q11 兩代 Jacobs 對 Qualcomm 的影響 | 有答 | 有答 | 有答 | 有答 | 拒答 | adcut 的 CR 從 50% 變成 0% |
| q18 催生 Visa 的會議是哪一年 | 有答 | 有答 | 有答 | 有答 | 拒答 | adcut 的 CR 從 100% 變成 0% |
| q75 哪件歷史事件讓 Enron 暫時躲過調查 | 有答 | 有答 | 有答 | 有答 | 拒答 | adcut 的 CR = 100% |

- `llm` 拒答的題目和 baseline 完全相同。
- `adcut` 救回 q34、q49，但新增了 q11、q14、q18、q75 四題拒答。

**拒答的原因**

提示詞（`app/services/prompt.py`）規定 qwen 只能根據 Context 回答，找不到就一字不差地回「The answer cannot be found in the documents.」。拒答的原因分成兩類：

1. **檢索沒找到答案（大多數）**
   - q28、q80 在五個 run 都沒有檢索到答案，CR 都是 0%，qwen 拒答是照規定。
   - 逐字稿的小改動會讓 chunk 的切點跟著移動，排名也會變，所以同一題在不同 run 裡時有時無：
     - `prompt` 讓 q06、q40 的正確 chunk 進了前 5 名，CR 從 0% 變成 100%，qwen 也答對了；q43 則相反，被擠出了前 5 名。
     - `adcut` 的 q11、q18、q43 也是答案掉出前 5 名。
   - `prompt_llm` 新增的 q08 拒答：
     - 題目：`q08`「How much money did the Arnaut family offer to buy out the Boussac group?」
     - 標準答案（`human_answer`）：「15 million dollars bid」
     - 原因：`prompt_llm` 造成答案句前面有 125 處改動，答案句因此往後移了約 170 個字元。chunk 是每 1000 字元切一刀，切點也跟著移動。切點移動後，答案被拆到兩個 chunk：#36 只有「Boussac」，#37 只有「$15 million」。
2. **答案在 chunk 裡，qwen 太保守**
   - **q49**：chunk 寫的是「he controls 39.6, so right around 40% of the voting power of Peloton's stock」。題目問的是「持股」，chunk 講的是「投票權」，qwen 判斷兩者不一樣，所以拒答。`prompt` 檢索到的 chunk 幾乎相同，前 3 名都一樣，qwen 卻答了。可見 qwen 對 chunk 裡很小的文字差異很敏感。
   - **q43**：chunk 寫著「the crazy 5% rent charge」，但沒有直接講「租金占營收比」，qwen 沒有把兩者連起來。
   - **`prompt_llm` 的 q34**（CR 100% 卻拒答）：第 1 名的 chunk 有答案（「they patent… a confidential patent that stays confidential for decades」，也有 frequency hopping），但這個 chunk 從「named George Antheil」開頭，**Hedy 的名字被切在前一個 chunk**，整段只寫「her ideas」。題目問的是「Heddy」（拼錯），qwen 找不到任何字能把專利連到 Hedy，所以拒答。屬於 qwen 太保守，但多了一層切點的原因：主詞被切到前一個 chunk。retrieval_opt 的前後段視窗正好補這種情況。

**各版本的拒答分類**（70 題內）

| 版本 | 拒答 | 檢索沒找到答案 | 答案在前 5 個 chunk 裡，qwen 仍拒答 |
|---|---|---|---|
| baseline | 7 | 5：q06、q28、q34、q40、q80 | 2：q43、q49 |
| `prompt` | 6 | 3：q28、q43、q80 | 3：q10、q14、q34 |
| `llm` | 7 | 5：q06、q28、q34、q40、q80 | 2：q43、q49 |
| `prompt_llm` | 4 | 3：q08、q28、q80 | 1：q34 |
| `adcut` | 9 | 7：q06、q11、q18、q28、q40、q43、q80 | 2：q14、q75 |

分類依據是上面「拒答的題目」表的 CR 和答案關鍵詞比對；baseline 和 `llm` 的 q34 只找到部分答案，歸在「檢索沒找到」。
   - `prompt` 的 q10、q14，以及 `adcut` 的 q14、q75 也屬於這一類：CR 是 100% 或 25%，qwen 卻拒答。

**為什麼不跳過拒答的題目**

後續的變體不會照 baseline 的拒答名單刪題。CP、CR、Faithfulness、Answer Correctness 都維持 70 題。

1. **拒答是系統跑出來的結果，不是題目本身的問題。** 已排除的 10 題都是題目本身有問題，而且在看結果之前就凍結了。用 baseline 的表現刪題，等於拿其中一方的成績決定考哪些題。
2. **跳過會剛好刪掉變體能改進的地方。**
   - `prompt` 救回了 q06、q40、q49，跳過就看不到。
   - q28、q80 是檢索沒找到答案，正是 retrieval_opt 要解決的。
   - 反過來，變體在其他題新增的拒答（例如 `prompt` 的 q10、q14）照樣會算。這樣只算得到變差、算不到變好，結果偏向 baseline。
3. **Context Precision 和 Context Recall 不看回答。** 它們只看題目、檢索到的 chunk 和參考答案，qwen 有沒有拒答都不影響分數。q28、q80 的 CR 是 0%，這正是檢索失敗的真實紀錄。
4. **Faithfulness 少掉的題數不是排除，而是算不出來。** 拒答拆不出陳述，0 ÷ 0 沒有值。成對比較時，只要有一邊是 NaN，那一題的 Faithfulness 就兩邊都不算。這只影響 Faithfulness，而且每次比較各自決定。

真正要修的是拒答被算成幾分，已經改成一律以事實分數 0 計算，見下方「評分規則的修正」。拒答題數，以及救回、新增了哪些題，都另外列出來，只用來說明，不進採用規則。

### 規則 2（RAG 護欄）結果

**各指標平均**（Answer Correctness 已套用拒答修正）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness | 拒答題數 |
|---|---|---|---|---|---|
| baseline | 64.6% | 81.7% | 81.2%（n=67） | 59.0% | 7 |
| `prompt` | 62.8% | 80.6% | 81.1%（n=68） | 61.1% | 6 |
| `llm` | 64.1% | 81.0% | 84.3%（n=66） | 56.3% | 7 |
| `prompt_llm` | 59.2% | 76.7% | 84.7%（n=68） | 57.5% | 4 |
| `adcut` | 65.4% | 78.3% | 79.6%（n=67） | 56.5% | 9 |

**和 baseline 的成對比較**（平均差，單位是個百分點；括號內是 95% 信賴區間）

| 指標 | `prompt` | `llm` | `prompt_llm` | `adcut` |
|---|---|---|---|---|
| Context Recall（護欄） | −1.1（−8.9, +6.8） | −0.7（−2.1, +0.0） | −5.0（−14.3, +3.6） | −3.3（−10.7, +3.8） |
| Answer Correctness（護欄） | +2.1（−5.1, +9.2） | −2.7（−7.2, +1.1） | −1.6（−10.3, +7.0） | −2.6（−8.5, +3.1） |
| Context Precision | −1.8（−9.1, +5.5） | −0.5（−6.4, +5.4） | −5.4（−13.4, +2.8） | +0.9（−6.8, +8.5） |
| Faithfulness | −0.3（−9.1, +8.4），n=67 | +3.4（−3.1, +10.4），n=66 | +4.8（−4.4, +14.6），n=66 | −0.1（−10.3, +10.3），n=66 |
| 判定 | ✅ 通過 | ✅ 通過 | ✅ 通過 | ✅ 通過 |

**交叉驗證：依集數分 3 組的結果**（2026-11-29，使用者決定）

- 分組在 `eval/acqpod/frozen/cv_folds.json`：seed 20261129，每組 9 集，計分題數 24、23、23。同一集的題目只在同一組。
- 每個變體的逐題分數不變，只是分成 3 組各算一次平均，再算 3 組之間的平均和標準差。不用重跑，也不花 token。
- 表中的「3 組平均」是三組平均值的平均，不依題數加權，所以和上面 70 題的平均差了不到 0.2 個百分點。

**各指標的 3 組平均 ± 標準差**（平均和括號內是 %，± 是個百分點；括號內依序是第 0、1、2 組）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness |
|---|---|---|---|---|
| baseline | 64.6 ± 8.8（61.6, 74.6, 57.7） | 81.8 ± 9.9（71.5, 91.3, 82.6） | 81.1 ± 4.5（85.1, 81.7, 76.3） | 59.2 ± 11.1（51.0, 71.9, 54.6） |
| `prompt` | 62.9 ± 4.3（60.5, 67.8, 60.3） | 80.6 ± 2.2（80.9, 82.6, 78.3） | 80.8 ± 8.8（85.1, 86.6, 70.6） | 61.2 ± 8.7（52.7, 70.1, 60.8） |
| `llm` | 64.0 ± 2.6（67.0, 62.0, 63.1） | 81.1 ± 11.0（69.4, 91.3, 82.6） | 83.9 ± 14.3（94.9, 89.1, 67.7） | 56.4 ± 12.6（51.2, 70.8, 47.3） |
| `prompt_llm` | 59.2 ± 2.2（58.4, 61.7, 57.6） | 76.8 ± 9.1（69.4, 87.0, 73.9） | 84.1 ± 15.7（88.5, 97.2, 66.7） | 57.6 ± 8.2（49.6, 66.0, 57.1） |
| `adcut` | 65.4 ± 14.1（67.3, 78.4, 50.5） | 78.3 ± 6.9（77.8, 85.5, 71.7） | 79.5 ± 13.3（91.3, 82.0, 65.0） | 56.6 ± 7.9（49.8, 65.3, 54.6） |

**和 baseline 的差：3 組平均 ± 標準差**（單位是個百分點；括號內依序是第 0、1、2 組）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness |
|---|---|---|---|---|
| `prompt` | −1.8 ± 4.8（−1.1, −6.8, +2.6） | −1.2 ± 9.4（+9.4, −8.7, −4.3） | −0.5 ± 5.3（−0.7, +4.9, −5.6） | +2.1 ± 4.0（+1.7, −1.7, +6.2） |
| `llm` | −0.6 ± 10.4（+5.4, −12.5, +5.4） | −0.7 ± 1.2（−2.1, 0.0, 0.0） | +3.1 ± 10.1（+9.7, +8.2, −8.5） | −2.7 ± 4.0（+0.2, −1.1, −7.3） |
| `prompt_llm` | −5.4 ± 6.7（−3.2, −12.9, −0.1） | −5.0 ± 3.4（−2.1, −4.3, −8.7） | +4.4 ± 10.4（+2.8, +15.5, −5.1） | −1.6 ± 4.2（−1.4, −5.9, +2.6） |
| `adcut` | +0.8 ± 7.0（+5.7, +3.8, −7.2） | −3.5 ± 8.8（+6.2, −5.8, −10.9） | −0.3 ± 7.3（+6.2, +1.1, −8.2） | −2.6 ± 3.5（−1.2, −6.6, 0.0） |

**各指標的 3 組平均 ± 標準差**（平均是 %，± 是個百分點）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness |
|---|---|---|---|---|
| baseline | 64.6 ± 8.8 | 81.8 ± 9.9 | 81.1 ± 4.5 | 59.2 ± 11.1 |
| `prompt` | 62.9 ± 4.3 | 80.6 ± 2.2 | 80.8 ± 8.8 | 61.2 ± 8.7 |
| `llm` | 64.0 ± 2.6 | 81.1 ± 11.0 | 83.9 ± 14.3 | 56.4 ± 12.6 |
| `prompt_llm` | 59.2 ± 2.2 | 76.8 ± 9.1 | 84.1 ± 15.7 | 57.6 ± 8.2 |
| `adcut` | 65.4 ± 14.1 | 78.3 ± 6.9 | 79.5 ± 13.3 | 56.6 ± 7.9 |

**和 baseline 的差**（3 組平均 ± 標準差，單位是個百分點）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness |
|---|---|---|---|---|
| `prompt` | −1.8 ± 4.8 | −1.2 ± 9.4 | −0.5 ± 5.3 | +2.1 ± 4.0 |
| `llm` | −0.6 ± 10.4 | −0.7 ± 1.2 | +3.1 ± 10.1 | −2.7 ± 4.0 |
| `prompt_llm` | −5.4 ± 6.7 | −5.0 ± 3.4 | +4.4 ± 10.4 | −1.6 ± 4.2 |
| `adcut` | +0.8 ± 7.0 | −3.5 ± 8.8 | −0.3 ± 7.3 | −2.6 ± 3.5 |

± 後面是三組平均值之間的標準差，代表結果在不同集數上有多穩定。它不是信賴區間，不能拿來判斷顯著，判斷顯著見上面的成對比較。

**觀察**
- **組和組之間的差異，比變體之間的差異大很多。** baseline 自己的 CR 在三組之間就從 71.5% 跳到 91.3%（標準差 9.9 個百分點），AC 從 51.0% 跳到 71.9%。題目難度隨集數變化的影響，遠大於任何 ASR 處理的效果。
- **大部分的差值在三組之間正負不一**，例如 `prompt` 的 CR 是 +9.4、−8.7、−4.3 個百分點，`adcut` 的 CR 是 +6.2、−5.8、−10.9 個百分點。這和「變化大多是 chunk 切點洗牌造成的雜訊」一致。
- **方向一致的只有兩個，而且都是變差：**
  - `prompt_llm` 的 CR 三組都是負的（−2.1、−4.3、−8.7 個百分點），CP 也三組都是負的。
  - `llm` 的 CR 三組都不是正的，但其中兩組是 0，只有 q41 一題有變化。
  - 只有 3 組時，純靠運氣三組同號的機率是 25%，所以這只是弱證據。
- **`prompt` 的 AC** 有兩組是正的，平均 +2.1 個百分點，但標準差 4.0 個百分點比平均大。
- **結論不變：data_opt = baseline。** 交叉驗證沒有讓任何一個變體在檢索上顯示出穩定的好處，`prompt_llm` 反而是穩定地略差。

**各變體逐題變化**（相對 baseline 的題數：變好 / 變差 / 沒變）

| 變體 | Context Recall | Context Precision | Answer Correctness |
|---|---|---|---|
| `prompt` | 5 / 5 / 60 | 22 / 23 / 25 | 20 / 21 / 29 |
| `llm` | 0 / 1 / 69 | 15 / 15 / 40 | 15 / 21 / 34 |
| `prompt_llm` | 4 / 7 / 59 | 19 / 25 / 26 | 24 / 23 / 23 |
| `adcut` | 4 / 8 / 58 | 22 / 19 / 29 | 19 / 23 / 28 |

**哪些變化是 chunk 切點洗牌造成的**

**方法**（不用答案關鍵詞）

對每一題分數有變化的題目：
1. 取分數較高那一邊實際檢索到的 5 個 chunk。CR 較高，代表支持答案的文字就在這 5 個 chunk 裡。
2. 去掉標點和大小寫之後，檢查這 5 個 chunk 在分數較低那一邊的逐字稿裡是不是還一字不差地存在。
3. 對不上的 chunk 把改動的字列出來。只差口頭語（like、you know、um）、數字寫法（three→3）或空格的，算「無實質改動」；其他改動逐題讀過，判斷有沒有碰到 `human_answer` 的內容。

分類：
- **純洗牌**：支持答案的文字一字未動，或只有無實質改動。分數變化只能來自 chunk 切點移動造成的排名洗牌。
- **改到附近文字**：有人名拼法、個別用字的改動，但沒有碰到答案的內容，仍然算洗牌。
- **真效果**：改動碰到了答案，或是處理本身直接改變了 chunk 的內容，例如刪掉廣告。

這是事後診斷，只用來解釋分數為什麼變，不當作挑 data_opt 的依據。程式在 scratchpad，沒有放進 repo。

**Context Recall（CR 有變化的題目，逐題判讀）**

| 變體 | CR 有變化 | 一字不差 | 只差口頭語、拼法，沒碰到答案 | 真效果 | 洗牌部分的 CR 淨變化 | 真效果部分的 CR 淨變化 |
|---|---|---|---|---|---|---|
| `prompt` | 10 | 1 | 9 | 0 | −0.75 題（−1.1 個百分點） | 0 |
| `llm` | 1 | 0 | 0 | 1：q41 −50（`Rover.com` 被改成 `Microsoft`） | 0 | −0.5 題（−0.7 個百分點） |
| `prompt_llm` | 11 | 0 | 10 | 1 題待定：q31 −100 | −2.5 題（−3.6 個百分點） | 最多 −1 題（−1.4 個百分點） |
| `adcut` | 12 | 9 | 0 | 3：q34 +100、q32 −50、q78 −33（廣告被刪掉，chunk 內容跟著變） | −2.5 題（−3.6 個百分點） | +0.17 題（+0.2 個百分點） |

- `prompt`、`prompt_llm` 是整集重新轉錄，幾乎每個 chunk 都有口頭語的差異，所以「一字不差」很少。改到的人名都不是答案本身，例如 q14 的 orin→oran、q23 的 shikenojo→shikinojo、q08 的 groupe→group。
- `prompt_llm` 的 q34 有改到答案裡的人名，但方向相反：Antheil 被拼錯成 Antheal，CR 卻從 0% 變 100%，所以仍然算洗牌。
- `prompt_llm` 的 q31 有好幾段文字不同，無法確定是比對錯位還是真的改動，暫列待定。

**Context Precision（CP 有變化的題目，只做自動分類，沒有逐題判讀）**

| 變體 | CP 有變化 | 一字不差（純洗牌） | 有文字差異 |
|---|---|---|---|
| `prompt` | 45 | 7 | 38 |
| `llm` | 30 | 13 | 17 |
| `prompt_llm` | 44 | 2 | 42 |
| `adcut` | 41 | 34 | 7 |

- `adcut` 的 CP 變化有 83% 是純洗牌。
- `prompt` 系列的「有文字差異」多半只是口頭語和拼法，但這 80 多題沒有逐題讀過，不能下結論。

**觀察**
- **四個變體都通過護欄**：所有指標都沒有顯著差異。信賴區間很寬，CR 和 AC 的寬度大多約 12～18 個百分點（`llm` 的 CR 只有一題變化，區間才窄到 2 個百分點），所以只代表「和 baseline 分不出差別」，不代表比較好。
- **CR 的變化幾乎都是 chunk 切點洗牌造成的雜訊。** 34 題 CR 有變化，逐題判讀後只有 4 題是真效果（`llm` 1 題、`adcut` 3 題），另有 1 題待定。原因是 chunk 每 1000 字元切一刀，前面任何一處改動，連標點在內，都會移動後面所有的切點。
- **`prompt`**
  - Answer Correctness 是唯一平均上升的（+2.1 個百分點），進步最多的 q06、q40、q49 正是它救回的三題拒答。但 q06、q40 救回的原因是正確的 chunk 洗牌進了前 5 名，不是名字拼對了。
  - CR 的 10 題變化全部是洗牌，沒有一題是因為名字拼對了。
- **`llm`**
  - 改動最少（只校正拼字、不重新轉錄），所以洗牌也最少：CR 只有 q41 一題變差，CP 只有 30 題有變化。
  - q41 是真效果：qwen 把 chunk 裡的「Rover.com」改成了「Microsoft」，屬於改錯字。
  - CR 的信賴區間上限剛好是 0。依規則「上限 < 0 才算顯著變差」，所以算通過，但已經在邊界上。Answer Correctness 平均略降。
- **`prompt_llm`**
  - 拒答最少（4 題），救回 q06、q40、q43、q49，但新增了 q08 的拒答。
  - CR 和 CP 的平均掉最多（各約 −5 個百分點）。原因有三個：
    1. **改對的專有名詞太少，碰不到答案。** 多對的 189 次只占全部專有名詞出現次數的 0.5%，答案關鍵詞的數量也完全沒變（130）。
    2. **改動讓 chunk 切點重新洗牌。** 每一處改動，連標點在內，都會移動後面所有 chunk 的切點，q08 就是這樣掉出前 5 名的（見「拒答的原因」）。
    3. **CR 的 −5 個百分點其實只來自少數幾題。** 70 題裡 59 題完全沒變，4 題變好、7 題變差，每題大多是整整 ±100%。淨差 3.5 題，除以 70 就是 −5 個百分點。信賴區間也包含 0，跟雜訊分不開。
  - **總結：** `prompt_llm` 在 ASR 上改對的地方太少，碰不到答案，所以對檢索沒有測得到的改善。觀察到的 CR、CP 下降，和 chunk 切點對微小改動很敏感造成的雜訊分不開，不能歸因於校正本身讓檢索變差。
- **`adcut`**
  - 各指標升降的意義：
    - Context Precision +0.9 個百分點：前 5 名裡的廣告 chunk 變少了，原本被廣告佔位的題目，答案擠了進來，例如 q34、q45。這是四個變體裡唯一平均上升的，但幅度很小。
    - Context Recall −3.3 個百分點：4 題變好、8 題變差。
    - Answer Correctness −2.6 個百分點：跟著 CR 變差的題目一起掉，例如 q18、q43、q73。拒答也最多（9 題）。
    - Faithfulness −0.1 個百分點：幾乎沒變。
  - **CR 變差幾乎全是切點洗牌，不是誤刪正文造成的。** CR 有變化的 12 題裡，9 題支持答案的文字在兩邊一字不差，純粹是排名洗牌，淨 −2.5 題。另外 3 題是廣告被刪掉後 chunk 內容跟著變：q34 +100、q32 −50、q78 −33 個百分點，淨 +0.17 題。每集刪掉約 1,500 字，第一段廣告之後的 chunk 切點全部移動，排名重新洗牌。
  - q32 的前 5 名裡還有 2 個像廣告的 chunk，是規則沒切到的 ServiceNow 殘段。
- Faithfulness 少掉的題目，是兩邊有任一邊為 NaN 的題：`prompt` 不計 q28、q40、q80；`llm` 不計 q28、q40、q68、q80（q68 的回答是「woo woo w zero zero…」，拆不出陳述）；`prompt_llm` 不計 q08、q28、q40、q80；`adcut` 不計 q28、q40、q75、q80。
- 結果檔：
  - 分數：`eval/results/03-asr/rag/<變體>/`
  - 比較報告：`eval/results/03-asr/reports/<變體>-guard/`
- 評分用付費評分器，每個變體約 110 萬 tokens、4～5 分鐘：
  - `prompt_llm`：1,109,351 tokens（輸入 999,227、輸出 110,124），677 次請求，258 秒。
  - `adcut`：1,104,592 tokens（輸入 994,448、輸出 110,144），674 次請求，262 秒。

### 評分快取

評分時有兩層快取：Groq 端的 prefix caching，以及本機的雜湊快取。

**1. Groq prefix caching（自動）**

- Groq 對 `openai/gpt-oss-120b` 自動做 prompt caching，不用改程式。
  - 請求的開頭和之前的請求一字不差時就命中。
  - 命中的輸入 token 打 5 折，也不算進速率上限。
  - 沒用到的快取 2 小時後過期。
- **RAGAS 的 prompt 剛好符合 prefix caching 的需求。** 每次請求的組成順序是（`ragas/prompt/metrics/base_prompt.py` 的 `to_string`）：
  1. 指標說明
  2. 輸出的 JSON schema
  3. 範例
  4. 本題的輸入，也就是題目、chunk、回答、參考答案

  前三段在同一個指標裡每次都相同，只有最後一段會變。所以同一指標的請求，前面那一大段都能命中。
- 評分是一個變體一次評完。`prompt` 約 4 分鐘、`llm` 約 5 分鐘，遠短於 2 小時的過期時間，所以固定的開頭會一直留在快取裡。
- **命中率的記錄（`db3b406` 起）：** `GroqMeter` 會記下每個回覆的總 tokens、輸入 `prompt_tokens`、輸出 `completion_tokens`，以及命中快取的輸入 `usage.prompt_tokens_details.cached_tokens`。
  - 每題每組的 usage 寫在 `ragas.jsonl`。
  - 評分器結束時會印出這次的命中率。
  - 每天的總計記在用量 ledger。
  - 每日額度和限速仍然把所有 token 都算進去。
- **實測命中率**：
  - `prompt_llm`：999,227 個輸入 token 裡，有 590,592 個由 Groq 快取提供，**命中率 59.1%**。
  - `adcut`：994,448 個輸入 token 裡，有 634,368 個由快取提供，**命中率 63.8%**。
  - `prompt`、`llm` 是在加入這項記錄之前評的，沒有實測數字。

**2. 本機雜湊快取（`eval/results/eval_cache.json`，spec 5.4）**

- **用法：** 每一題分成三組，各自用 SHA-256 雜湊當 key（`eval/acqpod/judge/cache.py`）。

  | 組 | key 包含的內容 |
  |---|---|
  | 檢索（CP、CR） | 題目、依名次排列的 5 個 chunk、參考答案、judge 設定 |
  | Faithfulness | 題目、5 個 chunk、生成的回答、judge 設定 |
  | Answer Correctness | 題目、生成的回答、參考答案、judge 設定、embedding 模型 |

  - key 一樣，就直接用存下來的分數和 judge 理由，不呼叫 Groq。
  - 免費和付費評分器共用同一份快取，中斷後重跑會從斷點接著評。
  - 存的是 RAGAS 原始分數；拒答修正是在寫出 row 時才套用。
  - 分數是 NaN 的組不會存，所以重跑時會再評一次。

- **data_opt 的實際命中情況**（快取裡已有 baseline 評過的分數）

  | 變體 | 檢索組命中 | Faithfulness 命中 | Answer Correctness 命中 | 這次實際花的 tokens |
  |---|---|---|---|---|
  | `prompt` | 0 / 70 | 0 / 70 | 29 / 70 | 1,117,001 |
  | `llm` | 0 / 70 | 0 / 70 | 34 / 70 | 1,096,602 |

  - **Answer Correctness 命中不少：** 它的 key 不含 chunk，所以只要 qwen 的回答和 baseline 一字不差就命中。baseline 評滿 70 題這一組約需 23.6 萬 tokens，這次 `prompt` 花了 15.3 萬、`llm` 花了 13.5 萬，分別少了約 35% 和 43%。
  - **檢索組和 Faithfulness 組完全沒有命中：** 這兩組的 key 含整份前 5 名的 chunk 文字，而 ASR 變體會改到 chunk 的內容。`prompt` 是整集重新轉錄，幾乎每個 chunk 都有細微差異。

    | 變體 | 和 baseline 一字不差的 chunk（題目×前 5 名，共 400 個） |
    |---|---|
    | `prompt` | 3 個 |
    | `llm` | 67 個 |

    兩個變體裡，前 5 名整份清單和 baseline 完全相同的題目都是 0 題。

### 決定：data_opt = baseline（2026-11-29，使用者決定）

- 四個變體都通過規則 2 護欄，但沒有一個在檢索上有可分辨的好處：ASR 的改善都在專有名詞出現次數的 0.5% 以內，分數變化大部分是 chunk 切點洗牌造成的雜訊。
- baseline 的起點最乾淨，產品上也最單純：不需要集數標題，上傳時也不用多跑一次 qwen。
- 之後可以重比的候選：等第 4 步選出檢索設定後，用那個設定重跑 ASR 變體，以及「只用規則刪贊助口播、不經過 qwen」的刪廣告版本。

### 待辦
- 寫 `eval/results/03-asr/README.md`。

## 3. retrieval_opt（檢索優化）

起點：data_opt = baseline（`eval/results/02-baseline`），計分 70 題。本節的分數都寫成百分比（0.817 → 81.7%），差值寫成「個百分點」。

### 實驗策略

**目標**：讓評分（CR、CP、AC、Faithfulness）提升，而且成本負擔得起，包括時間、token 和正確性，因為最後要放進產品。

baseline 的檢索有兩個問題，以下數字都來自 baseline 的 70 題：
1. **切段很粗糙。** ASR 逐字稿每集都是一整行、沒有換行，chunk 幾乎都在句子中間被切斷：前 5 名的 350 個 chunk，只有 22 個剛好結束在句尾。chunk 之間只重疊 20 個字元。
2. **找對集，但找錯段。** 70 題中有 32 題的 5 個 chunk 全部來自正確的那一集。CR 沒拿滿分的 15 題，依前 5 名中來自正確那一集的 chunk 數分布如下（2026-12-02 用 `eval/results/02-baseline` 的 `answers.jsonl` 和 `ragas.jsonl` 重算；先前寫的「8 題」「約 5 題」重現不出來，以此表為準）：

   | 前 5 名中來自正確那一集的 chunk 數 | 5 | 4 | 3 | 2 | 1 | 合計 |
   |---|---|---|---|---|---|---|
   | CR 沒滿分 | 6 | 4 | 2 | 3 | 0 | 15 |
   | CR 滿分 | 26 | 8 | 12 | 7 | 2 | 55 |

   10 題有 4–5 個 chunk 來自正確那一集，偏偏沒有含答案的那一段；前 5 名多半來自別集（只有 2 個以下來自正確那一集）、真正被別集擠掉的只有 3 題。前 5 名不全來自正確那一集的 38 題裡，有 29 題 CR 仍是滿分。

| # | 策略 | 對應的問題 | 產品成本 |
|---|---|---|---|
| ① | 句子邊界切段（400 字元，不重疊） | 問題 1：切在句子中間 | 零，只改切段 |
| ② | 每個 chunk 開頭加集名（取自檔名） | 只有 32 / 70 題寫了公司名，chunk 內文也常不提公司名 | 零 |
| ③ | 每集一段摘要，加在該集每個 chunk 開頭（輕量版 Contextual Retrieval） | 補上整集的脈絡 | 上傳時每集多十幾次 qwen 呼叫 |
| ④ | Cross-Encoder Reranker（CPU）：先取 20 名，重排後留 5 名 | 問題 2：找對集但找錯段 | 每次提問多 1.32 秒（實測平均，P90 1.47 秒），不和 qwen 搶 GPU |
| ⑤ | 前後段視窗：命中的 chunk 連前後各 1 段一起帶出（輕量版 Parent-Child） | 答案跨在兩段之間 | 零，只是給 qwen 的 context 變長 |

**刷掉的點子**
1. **完整版 Contextual Retrieval**：每個 chunk 都要叫一次 qwen。27 集大約要 4 小時，等於每上傳一集多等約 9 分鐘，還要佔用 GPU。
2. **HyDE、query 改寫**：每次提問多叫一次 qwen，回答時間大約變成兩倍。
3. **Metadata Pre-filtering**：被別集擠掉的只有 3 題；而且只有 32 題的題目直接寫了公司名，其他 38 題得先猜是哪一集，猜錯整題就救不回來。
4. **MMR 去重**：可能把同一集裡真正相關的段落去掉，傷到 CR。
5. **Parent-Child Chunking**：用小 chunk 檢索，再把它所屬的大段交給 LLM。要多維護一層父段索引，而且父段的邊界是固定的，又回到切點的問題。⑤ 前後段視窗以命中的 chunk 為中心往前後各帶一段，等於動態的父段，不用多建索引，所以選它。

### 實驗方法

四個變體都用同一份 baseline 逐字稿重建索引（`eval/acqpod/retrieval/variants.py`），回答固定 temperature 0、seed 42，評分用付費 key 一次評完四個指標。

#### V1：① + ② + ⑤
**原因**：三個都是零成本，一定要做。
**做法**：
- 句子邊界切段：每個 chunk 約 400 字元，只在句尾切，不重疊。
- 每個 chunk 開頭加 `Episode: <集名>`。
- 混合檢索取 20 名，依序取前 5 個命中，每個命中連前後各 1 段一起帶出；和已選窗口重疊的命中跳過。
**已知問題**：CR 沒有單獨提升（−1.9 個百分點）：7 題從找得到變成找不到（q01、q25、q43、q51、q53、q60、q71），另有 6 題相反。

#### V2：V1 + ④ reranker
**原因**：多數檢索失誤是「找對集，但找錯段」：CR 沒滿分的 15 題裡有 8 題，前 5 名有 4–5 個 chunk 來自正確的那一集。dense + BM25 分不出同一集裡哪一段才有答案，需要把問題和 chunk 一起讀的 cross-encoder 重新排序。
**做法**：混合檢索先取 20 個候選，`BAAI/bge-reranker-base` 在 CPU 上對每個「問題＋chunk 文字」打分，重排後取前 5 個命中，再做前後段視窗。
**已知問題**：每次提問多 1.32 秒（P90 1.47 秒）。

#### V3：V1 + ③ 每集摘要
**原因**：集名只告訴檢索「這是哪一集」；摘要再補上這一集在講的公司、人物和事件，讓內文沒提到主題的 chunk 也能被找到。
**做法**：每集逐字稿每 2,500 字切一段，qwen 先把每段摘成 3 句，再合併成一段 50 字以內的摘要（`app/services/summary.py`）。每個 chunk 開頭變成 `Episode: <集名>` 加上 `Summary: <摘要>`。摘要以逐字稿的雜湊值快取在 `eval/results/04-retrieval/summaries.json`。
**已知問題**：
- CR 比 V1 低 3.1 個百分點、Faithfulness 低 4.9 個百分點，拒答從 7 題增加到 11 題。
- 推測原因：同一集的每個 chunk 都加了同一段摘要，chunk 之間變得更像，dense 和 BM25 更難分出哪一段才有答案（未單獨驗證）。

#### V4：V1 + ④ reranker + ③ 摘要
**原因**：V2、V3 各自只測一個功能，V4 測兩者合在一起的效果。原本規則是「V3 贏過 V1 才做」，後來為了每個版本都能和 baseline 比，仍然評分。
**做法**：V3 的索引（chunk 開頭有集名和摘要），再加上 V2 的 reranker；reranker 讀到的 chunk 文字包含摘要。
**已知問題**：同時有兩種成本：上傳時每集多十幾次 qwen 呼叫，提問時每題多約 1.3 秒。

### 70 題 LLM 回答狀況

#### 拒答的題目
「拒答」是 qwen 回答「The answer cannot be found in the documents.」。最後一欄用該版本的 Context Recall 判斷答案在不在它的前 5 個 chunk 裡：CR 100% 是在，0% 是不在。

| 題目 | baseline | V1 | V2 | V3 | V4 | 答案在不在前 5 個 chunk 裡 |
|---|---|---|---|---|---|---|
| q03 市場分散為什麼對航空業有效 | | | | 拒答 | | V3 在（100%） |
| q06 Costco 多久達到 10 億美元營收 | 拒答 | | | | | baseline 不在（0%） |
| q09 What is American Crown Jewel? | | | 拒答 | | | V2 在（100%） |
| q10 資訊理論：知道要找什麼的重要性 | | 拒答 | 拒答 | 拒答 | 拒答 | V1、V2、V3 在（100%）；V4 不在（0%） |
| q11 兩位 Jacobs 對 Qualcomm 的影響 | | | | 拒答 | | V3 部分在（50%） |
| q14 Werner Vogels 在 Quora 貼文的結語 | | 拒答 | | | | V1 在（100%） |
| q16 Blue Origin 的營運據點 | | | | 拒答 | | V3 不在（0%） |
| q25 古希臘哲學家的一系列論證 | | 拒答 | 拒答 | | | V1、V2 不在（0%） |
| q28 SpaceX 員工總數 | 拒答 | 拒答 | | 拒答 | | baseline、V1、V3 不在（0%） |
| q34 Hedy 的專利與是否公開 | 拒答 | | 拒答 | | | baseline 不在（0%）；V2 在（100%） |
| q40 啟發 DoorDash 的店主 | 拒答 | | | | | baseline 不在（0%） |
| q43 Ben Franklin 店的租金比例 | 拒答 | 拒答 | | 拒答 | | baseline 在（100%）；V1、V3 不在（0%） |
| q49 John Foley 2022 年的持股 | 拒答 | 拒答 | | 拒答 | 拒答 | baseline、V1、V4 在（100%）；V3 不在（0%） |
| q51 「Bitcoin is calculator」的比喻 | | | | 拒答 | | V3 不在（0%） |
| q58 黃仁勳 2023 年 Stratechery 訪談 | | | | 拒答 | | V3 在（100%） |
| q60 第一批紙鈔起源於哪裡 | | | | 拒答 | | V3 不在（0%） |
| q75 讓 Enron 免於調查壓力的歷史事件 | | | | | 拒答 | V4 不在（0%） |
| q77 Enron 和 2022 年哪個破產案相似 | | 拒答 | 拒答 | 拒答 | | V1、V2、V3 在（100%） |
| q80 Trip Hawkins 小時候最愛的遊戲 | 拒答 | | | | | baseline 不在（0%） |
| **合計** | **7** | **7** | **5** | **11** | **3** | |

#### 拒答的原因

| 版本 | 拒答 | 答案不在前 5 個 chunk（檢索沒找到） | 答案在前 5 個 chunk 裡仍拒答（qwen 太保守） |
|---|---|---|---|
| baseline | 7 | 5：q06、q28、q34、q40、q80 | 2：q43、q49 |
| V1 | 7 | 3：q25、q28、q43 | 4：q10、q14、q49、q77 |
| V2 | 5 | 1：q25 | 4：q09、q10、q34、q77 |
| V3 | 11 | 6：q16、q28、q43、q49、q51、q60 | 5：q03、q10、q11（部分）、q58、q77 |
| V4 | 3 | 2：q10、q75 | 1：q49 |

- **檢索沒找到而拒答的題，reranker 明顯減少**：baseline 5 題，V2 只剩 1 題，V4 2 題。
- **摘要單獨用時，檢索失誤變多**：V3 有 6 題是檢索沒找到。
- **答案在 chunk 裡仍拒答，是生成端的問題**：V1、V2 各有 4 題，比 baseline 的 2 題多；q10、q77 在三個版本都這樣，q49 在四個版本都這樣。可能和 context 變長有關（每個命中帶前後段），要在 generation_opt 處理。

### 實驗結果

完整報告在 `eval/results/04-retrieval/reports/`。

#### 各指標
70 題的平均；Faithfulness 不計 judge 失敗的題（66–68 題）。

| 版本 | Context Recall | Context Precision | Faithfulness | Answer Correctness | 拒答 |
|---|---|---|---|---|---|
| baseline | 81.7% | 64.6% | 81.2% | 59.0% | 7 |
| V1（①②⑤） | 79.8% | 69.1% | 80.5% | 58.2% | 7 |
| V2（V1 + reranker） | **88.3%** | 72.1% | 81.7% | 61.0% | 5 |
| V3（V1 + 摘要） | 76.7% | 70.5% | 75.1% | 56.7% | 11 |
| V4（V1 + reranker + 摘要） | 86.0% | **79.0%** | **84.6%** | **62.9%** | **3** |

#### 兩兩成對比較
差值 = 新版 − 舊版（個百分點），括號是 95% 信賴區間（70 題的差值重抽 1 萬次）。粗體是整段不含 0、顯著的差。

| 比較 | 加入的功能 | CR | CP | Faithfulness | AC |
|---|---|---|---|---|---|
| V1 vs baseline | ①②⑤ | −1.9 [−12.6, +8.6] | +4.6 [−4.8, +13.7] | −1.0 [−9.6, +7.5] | −0.8 [−9.2, +7.3] |
| V2 vs V1 | reranker | **+8.6 [+0.7, +16.4]** | +2.9 [−4.9, +11.0] | 0.0 [−8.6, +8.5] | +2.8 [−3.9, +9.8] |
| V3 vs V1 | 摘要 | −3.1 [−12.9, +6.4] | +1.4 [−5.9, +9.0] | −4.9 [−14.5, +4.6] | −1.6 [−9.4, +6.0] |
| V3 vs V2 | 摘要取代 reranker | **−11.7 [−21.7, −1.9]** | −1.6 [−11.0, +7.8] | −5.8 [−16.3, +4.5] | −4.3 [−12.1, +3.2] |
| V4 vs V2 | 在 reranker 上加摘要 | −2.4 [−11.0, +6.2] | +7.0 [−1.3, +15.1] | +2.8 [−5.3, +10.9] | +1.9 [−5.1, +9.2] |
| V4 vs V1 | reranker + 摘要 | +6.2 [−3.6, +16.4] | **+9.9 [+1.8, +18.3]** | +4.2 [−4.9, +13.4] | +4.7 [−2.9, +12.4] |

**觀察**：每一列可以看成「加入的功能」在現有基礎上的貢獻。
- **reranker 是唯一單獨就有顯著貢獻的功能**：V2 對 V1 的 CR 顯著進步；V3 對 V2 的 CR 顯著較差，也就是只用摘要、不用 reranker 會明顯變差。
- **摘要單獨加在 V1 上沒有幫助**（CR −3.1、CP +1.4 個百分點），**加在 reranker 上 CP 多 7.0 個百分點**，雖然不顯著，但方向和大小都不同，見下方驗證。
- **兩者合起來（V4 vs V1）CP 顯著進步 9.9 個百分點。**

**舉例：V2 對 V1 的 CR +8.6 個百分點怎麼算**
1. 每一題算 V2 的 CR 減 V1 的 CR：8 題進步（q01、q28、q43、q46、q48、q60、q71 各 +100，q11 +50）、2 題退步（q02 −100、q13 −50）、60 題不變。
2. 加總 = 700 + 50 − 100 − 50 = +600 個百分點，除以 70 題 = **+8.6 個百分點**。
3. 從這 70 個差值有放回地抽 70 個、算平均，重複 1 萬次，取中間 95% 得到 [+0.7, +16.4]。整段大於 0，所以顯著。

#### 和 baseline 的成對比較
每個版本固定不變，直接和 baseline 比。括號是以「集數」重抽的 95% 信賴區間（同一集的題目一起抽，見 `docs/evaluation-statistics.md`）；三組是交叉驗證的 3 組集數（`eval/acqpod/frozen/cv_folds.json`，24 / 23 / 23 題），各組的平均差。

| 版本 | CR | CP | Faithfulness | AC | CR 三組 | CP 三組 | AC 三組 |
|---|---|---|---|---|---|---|---|
| V1 | −1.9 [−14.7, +10.0] | +4.6 [−4.5, +13.0] | −1.0 [−10.0, +6.1] | −0.8 [−8.7, +7.5] | +6.2 / −12.3 / 0.0 | +10.1 / +1.2 / +2.2 | +0.5 / −6.9 / +3.8 |
| V2 | +6.7 [−6.7, +19.1] | +7.5 [−3.8, +18.2] | −1.1 [−11.0, +8.7] | +1.9 [−5.9, +10.4] | +14.6 / −12.3 / +17.4 | +10.9 / −9.2 / +20.6 | +2.6 / −6.1 / +9.3 |
| V3 | −5.0 [−16.9, +6.9] | +5.9 [−3.3, +14.1] | −6.1 [−15.4, +3.9] | −2.4 [−9.9, +5.7] | +3.5 / −10.1 / −8.7 | +10.3 / +0.7 / +6.5 | −2.7 / −5.4 / +1.0 |
| V4 | +4.3 [−5.6, +15.0] | **+14.5 [+4.3, +23.3]** | +1.7 [−7.0, +10.6] | +3.9 [−3.1, +10.9] | +5.6 / −10.1 / +17.4 | **+12.8 / +5.7 / +25.0** | −1.4 / −3.0 / +16.2 |

**相對 baseline 的泛化性**：三組是不同的集數，一個版本如果在三組都同方向，表示它的效果不只出現在某幾集。
- **V4 的 CP 三組都進步**（+12.8、+5.7、+25.0），信賴區間也整段大於 0，是唯一在沒看過的集數上也穩定的進步。
- V2 的 CR、CP 在第 2 組都變差，另外兩組進步很多，效果不穩。第 2 組的 baseline CR 已經是 91.3%，往上的空間很小。
- V1、V3 的 CP 三組也都是正的，但第 2 組只有 +1.2、+0.7，幾乎等於 0；而 V3 的 CP 進步大多是從 V1 繼承來的（V3 對 V1 只多 1.4 個百分點）。
- **為什麼選版本時只看 CP 的三組**：交叉驗證是用來確認一個顯著的效果在不同集數上穩不穩。CR 和 AC 沒有任何版本顯著進步，Faithfulness 只報告、不當選擇依據，所以只有 CP 的三組有判讀的意義。顯著與否仍以成對比較的信賴區間為準。

**觀察**
- **CR 沒有一個版本對 baseline 顯著進步**，V2 的平均最高（+6.7 個百分點）。
- **V4 是唯一顯著進步的版本**，CP +14.5 個百分點，而且拒答最少（3 題）。
- **V4 的 CP 進步是一步一步累積的**：V1 +4.6、加 reranker +2.9、再加摘要 +7.0 個百分點。每一步都小於 70 題能偵測的差距（約 ±9 個百分點），單獨看都不顯著；加起來 +14.5 個百分點，就超過了。
- **摘要在有 reranker 時，CP 多得比較多**：同一份摘要加在 V1 上，CP 只多 1.4 個百分點、CR 少 3.1；加在 V2 上，CP 多 7.0 個百分點。原本推測是「reranker 讀到摘要才有用」，下一段的對照實驗沒有證實這個推測。

#### 驗證：摘要要配上 reranker 才有用嗎？（2026-11-30）

**驗證原因**：V3 對 V1（只加摘要）沒有顯著進步，CP 只多 1.4 個百分點；V4 對 V1（加摘要和 reranker）卻顯著進步，CP 多 9.9 個百分點。reranker 單獨的貢獻（V2 對 V1）CP 只有 2.9 個百分點，所以使用者好奇：是不是摘要要配上 reranker 才有用？

**假設**：摘要放進索引，本身不會讓檢索變好；作用是讓 reranker 讀到「這一集在講什麼」，幫它判斷哪一段相關。

**驗證方法**：2×2 對照，只重跑檢索、不重新回答，評 CR 和 CP。
- 因素 1：20 個候選來自哪個索引：V2 的索引（chunk 開頭只有集名）或 V4 的索引（集名加摘要）。兩個索引的 chunk 切法相同（都是 12,752 個），只差 chunk 開頭有沒有摘要，所以同一個 chunk 編號在兩邊是同一段文字。
- 因素 2：reranker 讀的 chunk 文字有沒有摘要。實際的 V2 讀不到摘要、V4 讀得到；這裡把兩種都配到兩個索引上。
- 四個條件交給 judge 的 context 都不放摘要，只有集名。這樣四個條件只差在「選到哪些 chunk」，也能另外量出「judge 看到摘要文字就判定有用」的部分（實際 V4 和 C4 選到同一批 chunk，只差 context 裡有沒有摘要）。
- 四個條件都有 reranker。「完全沒有 reranker」的對照就是原本的 V1 和 V3。

**過程**（腳本和結果在 `.superpowers/sdd/2026-11-29-acqpod-step4-retrieval/ablation/`）
1. `ablation.py`：在 worker 映像裡（CPU）對 80 題跑四個條件。每題從指定索引取 20 個候選，依條件組出 reranker 讀的文字（集名，或集名加摘要，再接 chunk 內文），用 `BAAI/bge-reranker-base` 打分排序，取前 5 個命中做前後段視窗，和產品的 `retrieve` 同一套邏輯。
2. 重現檢查：比對 C1、C4 和實際 V2、V4 選到的窗口（見下方）。
3. `score_paid --metrics retrieval`：用付費 key 只評 CR、CP，四個條件同一個評分程序依序評。
4. `analyze.py`：算四個條件的平均，以及各組比較的成對差和 95% 信賴區間（以題目重抽 1 萬次）。

| 條件 | 候選來自 | reranker 讀摘要 | 對應 |
|---|---|---|---|
| C1 | V2 索引 | 否 | V2 的選法 |
| C2 | V2 索引 | 是 | |
| C3 | V4 索引 | 否 | |
| C4 | V4 索引 | 是 | V4 的選法 |

**重現檢查**：C1 和實際 V2 的前 5 個窗口有 62 / 70 題完全相同，C4 和實際 V4 有 66 / 70 題相同；不同的題都只差 1 個窗口，是第 20 名附近候選的小變動。四個條件在同一次執行裡產生，彼此可以直接比。

**結果 1：選到哪些 chunk，主要看 reranker 有沒有讀到摘要**

| 條件 | 和 C1（V2 的選法）完全相同 | 和 C4（V4 的選法）完全相同 |
|---|---|---|
| C2：V2 索引，reranker 讀摘要 | 2 題 | 14 題 |
| C3：V4 索引，reranker 不讀摘要 | 13 題 | 2 題 |

只讓 reranker 讀到摘要，選法就從接近 V2 變成接近 V4；只把摘要放進索引、不給 reranker 讀，選法仍接近 V2。

**結果 2：選到的 chunk 有沒有比較好（CR、CP）**

| 條件 | CR | CP |
|---|---|---|
| C1：V2 索引，reranker 不讀摘要 | 89.8% | 72.9% |
| C2：V2 索引，reranker 讀摘要 | 88.1% | 77.4% |
| C3：V4 索引，reranker 不讀摘要 | 86.0% | 76.4% |
| C4：V4 索引，reranker 讀摘要 | 87.4% | 77.4% |

| 比較 | 看的是 | CR | CP |
|---|---|---|---|
| C2 vs C1 | 只讓 reranker 讀摘要 | −1.7 [−9.3, +5.5] | +4.6 [−1.7, +11.3] |
| C3 vs C1 | 只把摘要放進索引 | −3.8 [−9.5, +0.5] | +3.6 [−1.9, +9.2] |
| C4 vs C1 | 兩者都有（V4 的選法 vs V2 的選法） | −2.4 [−10.0, +4.8] | +4.6 [−3.3, +12.4] |
| C4 vs C3 | 索引已有摘要時，再讓 reranker 讀摘要 | +1.4 [−5.0, +8.6] | +1.0 [−6.0, +8.2] |
| 實際 V4 vs C4 | 同一批 chunk，judge 看得到摘要文字 | −1.4 [−6.4, +3.6] | +1.6 [−0.9, +4.5] |

差值單位是個百分點，括號是 95% 信賴區間（以題目重抽）。

**結論：假設沒有被證實。**
- **兩條路的效果差不多，而且不能相加**：只讓 reranker 讀摘要（C2），或只把摘要放進索引（C3），CP 都多約 4 個百分點；兩者都有（C4）也只多 4.6 個百分點。摘要不是「非得經過 reranker 讀到才有用」。
- **所有差異都不顯著**，信賴區間都跨過 0。
- **摘要進索引會讓 CR 略降**（C3 vs C1：−3.8 個百分點，接近顯著），和 V3 對 V1 的 CR −3.1 方向一致。
- **V4 比 V2 多出的 CP 7.0 個百分點，大致可以拆成三塊**：選到不同的 chunk 約 4.6、judge 在 context 裡看到摘要文字約 1.6、兩次執行之間的檢索變動約 0.8（C1 72.9% 對實際 V2 72.1%）。三塊各自都不顯著。
- 所以「V4 為什麼比 V3 強」目前能說的只有：有 reranker 時，摘要帶來的 CP 進步比較大（+4 到 +7 對 +1.4 個百分點），但 70 題分不出這個差別是真的還是雜訊。

這次評分用付費 key：當天累計 5,115 個請求、874 萬 tokens（含先前的評分），輸入有 61% 命中 Groq 的 prefix cache。

### 決定：retrieval_opt = V4（2026-11-30，使用者決定）
- 只有 V4 相對 baseline 顯著進步（CP +14.5 個百分點），而且三組都進步、拒答最少。
- 原本「每一步只和上一步最好的版本比」的選擇規則不再使用：各功能的貢獻已經在兩兩比較裡看得到，選產品版本時直接和 baseline 比。
- 交叉驗證的「在開發集上選版本、到測試集上測」流程刪除；三組集數只用來看每個版本的效果穩不穩。

### 產品實測：V4 成為預設值之後（2026-11-30）

V4 成為 `app/config.py` 的預設值之後（commit `191a58e`），在產品的 Docker 環境裡實際上傳一集，再問兩題，看整個流程跑不跑得通、要花多久。這只是一次執行，不是評估。

環境：
- RTX 5060 8GB。worker 用 turbo 做 ASR；qwen3:8b 跑在主機的 Ollama 上。
- web 容器的記憶體上限是 3G，reranker 在 CPU 上跑。
- 重啟後的第一次上傳和第一次提問，所以模型都要先載入。

**實測的集數**：`ftx_with_sam_bankmanfried_mario_gabriele.mp3`，是 27 集裡倒數第二短的一集。
- 音檔長度 1:36:02.5（96 分鐘）。
- VAD 刪掉 48.1 秒的靜音。
- 逐字稿 96,119 字元。

**上傳階段**（時間取自 worker log 和逐字稿檔的寫入時間）：

| 步驟 | 時間 | 說明 |
|---|---|---|
| 載入 turbo、解碼音檔 | 8.5 秒 | 從收到任務到開始處理音訊 |
| ASR（VAD 加轉錄） | 55.0 秒 | 到逐字稿檔寫出為止 |
| 每集摘要（qwen 呼叫 9 次） | 224.6 秒 | 8 段各 1 次，每次 15.9–37.9 秒；最後合併 1 次，7.6 秒 |
| 載入 embedding 模型、算 embedding、寫入 Qdrant | 12.0 秒 | 280 個 chunk |
| **合計** | **300.1 秒** | Celery 回報的任務時間；用狀態 API 每 15 秒查一次，看到完成是在 308 秒 |

- 摘要佔了整個上傳約 75% 的時間，是最慢的一步。
- ASR 和 qwen 輪流用 GPU，沒有發生記憶體不足。

**Chunk 大小**：
- 280 個 chunk，內文 43–400 字元：平均 343、中位數 360，最短的 5% 不到 239 字元。
- 最短的是長句之間剩下的零頭。
- 每個 chunk 前面還有 321 字元的開頭文字（集名和摘要），所以存進索引的每段約 364–721 字元。
- 摘要：「FTX, a crypto exchange, rose rapidly through arbitrage, strong product focus, and international expansion, contrasting with flawed competitors. …」

**提問階段**（從送出問題到收到回答的時間；每題取 5 個視窗，每個視窗是命中的段落加前後各 1 段）：

| 題目 | 回應時間 | 結果 |
|---|---|---|
| What arbitrage trade did Alameda Research make money on early on? | 23.0 秒（含第一次載入 reranker） | 答得太籠統，只說是「crypto derivatives 的套利」 |
| Why did FTX move its headquarters to the Bahamas? | 9.8 秒 | 答對：美國法規流程太長，推不出衍生性商品 |

- 載入 reranker 之後，web 的記憶體是 1.08–1.11 GiB（上限 3 GiB）。
- 第一題答錯是因為**檢索沒找到**。逐字稿講 Japan Arb（韓國比特幣比美國貴 10–50%）的是第 51 段。這題的 5 個命中是第 15、59、170、77、120 段，各帶前後一段之後也沒有涵蓋第 51 段。只有一題，不能代表整體。

**web 記憶體上限的實測**（決定改成 3G 的依據）：
- 做法：用 web 映像另外開一個容器，照提問時的順序載入 embedding、BM25、reranker，再重排 20 個候選。
- 上限 1.5G：重排到 512 token 的長段落時被 OOM 砍掉（exit 137）。
- 上限 2.5G 和 3G：都正常跑完，cgroup 的記憶體高峰約 1.6 GB。
- 單純重排一題（6 個 CPU 執行緒）：一般長度的段落要 1.5–1.8 秒；每個候選都長到 512 token 時約 5 秒。

### 記憶體實測：Ollama 和 worker（2026-11-30）

目的：決定上傳音檔的大小和時長上限，讓 Docker（WSL2 預設上限約 16 GB）留有餘裕。

**Ollama（qwen3:8b）**：
- 做法：用和產品相同的設定（`num_ctx=8192`、關閉 thinking）問一句很短的話，再讀 Windows 上 Ollama 程序的 RAM 和 `api/ps`。
- Ollama 是 Windows 原生程式，**不在 WSL2 裡**，所以它用的 RAM 不算在 Docker 的上限裡。

| 項目 | 結果 |
|---|---|
| qwen 載入加回答 | 7.1 秒 |
| 顯存 | 5.77 GiB，全部在 GPU |
| Ollama 程序的 RAM | 約 125 MB，載入前後幾乎不變 |

- 量的時候 turbo 不在顯存上（GPU 只用了 699 MiB），所以這是「qwen 全部放在 GPU」的情況。顯存不夠、qwen 有一部分要放到 CPU 時用多少 RAM，沒有量。
- 疑點：當時正式的 worker 已經跑了 12 小時，也轉錄過 FTX，照理 turbo 應該佔著顯存，但主機的 nvidia-smi 只看到 699 MiB。下面的測試證明主機看得到容器裡用的顯存，所以原因還不清楚。

**worker（只跑轉錄）**：
- 做法：另開測試容器，直接呼叫產品的 `transcribe()`，上限先放寬到 12G，才量得到真正的高峰。
- 先停掉正式的 worker、卸載 qwen，空出顯存，測完再啟動。
- 測試音檔：2 小時用 nvidia part i；6 小時用 4 集串接後裁到 21,600 秒（mp3、64 kbps、165 MB）。
- 記憶體看 cgroup 的 anon，也就是程序真正佔用、無法回收的部分；檔案快取不算。

| 音檔 | 轉錄時間 | 載入 turbo 後的 anon | 轉錄中的 anon 高峰 | cgroup 高峰（含快取） | 顯存（容器內看到的） |
|---|---|---|---|---|---|
| 2 小時 | 76 秒 | 826 MB | 2,343 MB | 5,281 MB | 約 2.1–2.3 GB |
| 6 小時 | 228 秒 | 826 MB | **6,577 MB** | 6,994 MB | 約 2.1–2.3 GB |

- **RAM 隨音檔長度增加，每小時約 1.06 GB**：高峰 ≈ 0.2 GB + 1.06 GB × 小時數。
- 這比「解碼後的波形」多很多。解碼後每小時只有 0.23 GB（16 kHz float32），可能是解碼、VAD 合併段落（`collect_chunks`）時有好幾份音訊副本同時存在。這個原因沒有逐一確認。
- **當時的 6G 上限撐不住 6 小時的音檔**：高峰 6.6 GB，會被 OOM 砍掉。依上面的式子，6G 大約只能撐 5 小時，而且幾乎沒有餘裕；4 小時約 4.5 GB。後來改成 7G，並限制時長 ≤ 4.5 小時（見下方「上傳限制」）。
- 轉錄速度約為音檔長度的 1/95。
- 顯存：容器內取樣到的 2.1–2.3 GB 是 turbo 的常駐量（FP16 權重約 1.6 GB，加上 CUDA 執行環境）。batch 16 的暫存運算時間很短，取樣可能抓不到。
- 轉錄中的顯存高峰沒有直接量到，用下面「上傳期間提問」第 4 次的數字推算：專用顯存 7.9 GB 加上共享 GPU 記憶體 1.6–2.0 GB，合計約 9.5–9.9 GB；扣掉 qwen 約 6.2 GB（5.77 GiB）和 Windows 本身約 0.5–0.7 GB，**turbo 轉錄中約 2.6–3.2 GB**。先前用主機 nvidia-smi 總量（5,023 MiB）減掉估計值推出的 4.3 GB 不可靠，因為主機總量裡還有其他程式。

**最長的一集，在 7G 上限下確認**：
- 27 集裡只有 `amazoncom.mp3`（4.29 小時）超過 4 小時，其次是 visa 的 3.73 小時。
- 用同樣的測試容器、`--memory=7g --memory-swap=7g`，只轉錄 amazoncom：

| 項目 | 結果 |
|---|---|
| 是否完成 | 完成，沒有被 OOM 砍掉 |
| 轉錄時間 | 177 秒 |
| anon 高峰 | 5,088 MB（依式子推算是 4.8 GB） |
| maxrss | 5,684 MB |
| cgroup 高峰 | 7,168 MB |

- cgroup 高峰剛好碰到 7G 上限，這是檔案快取填滿後被回收，不是程序真的用了這麼多。程序真正佔用的 anon 高峰離上限還有約 2.0 GB。

**上傳期間提問：turbo 和 qwen 同時用 GPU**（2026-11-30，共 4 次測試）

做法：
- 先停掉正式的 worker、卸載 qwen。
- 用測試容器（上限 7G）照產品的流程跑：先用 turbo 轉錄，再用 `summarize_episode()` 呼叫 qwen 寫摘要，不寫進 Qdrant。
- 期間透過正式的 web `/rag/ask` 問 FTX 的問題。
- 第 4 次另外每 2 秒記錄 Windows 的 GPU 計數器：專用顯存（Dedicated Usage）和共享 GPU 記憶體（Shared Usage）。
- 安全措施：監看程式偵測到 OOM 或 CUDA 錯誤就立刻停掉測試容器；提問失敗也立刻停掉。
- 4 次都沒有 OOM，也都沒有觸發監看程式。

**1. 轉錄到一半時提問**

| | 回應時間 | qwen 在 CPU 上的比例 |
|---|---|---|
| 平常（qwen 要先載入） | 5.8 秒 | 0% |
| **轉錄中（第 4 次，完整流程）** | **33.3 秒，約慢 27.5 秒，5.7 倍** | Ollama 回報 0%，但有約 1.6 GB 的 GPU 資料被搬到系統 RAM |
| 轉錄中（第 2 次） | 6.2 秒 | 0% |

同樣的情境，兩次結果差了 5 倍，結果不穩定。

**2. 轉錄完接著寫摘要，摘要期間提問**

| | 回應時間 |
|---|---|
| 平常（qwen 已在顯存） | 3.3 秒 |
| **摘要中（第 4 次）** | **24.1 秒，約慢 20.8 秒，7.3 倍** |
| 摘要中（第 3 次，照真實順序） | 31.1–32.6 秒 |

慢在兩個地方：
1. 提問要先等目前那次摘要呼叫結束。Ollama 一次只處理一個請求，摘要每次要 20–40 秒。真實順序下，每次摘要呼叫是 21–41 秒；只載入 turbo、沒有轉錄時是 1–5 秒。
2. 輪到提問時，qwen 本身也變慢，約 8–10 秒；平常是 3.3 秒。

**顯存的狀況**（第 4 次，Windows GPU 計數器）：

| | 專用顯存 | 共享 GPU 記憶體（系統 RAM） |
|---|---|---|
| 閒置 | 0.4 GB | 0.07 GB |
| 只有 qwen | 6.5 GB | 0.5 GB |
| 轉錄或摘要期間 | 7.9 GB（快滿了，最高 7,865 MB，共 8,151 MiB） | 1.6–2.0 GB |

- **Ollama 每次都回報 qwen 100% 在 GPU，也就是沒有被擠到 CPU。** 變慢的原因是專用顯存不夠時，GPU 資料溢出到共享 GPU 記憶體。
- **溢出不是 Ollama 的機制，而是 Windows 加上 NVIDIA 驅動的機制**：
  - **Windows 的 WDDM**（Windows Display Driver Model）統一管理 GPU 記憶體，除了專用顯存，還劃了一塊系統 RAM 當作「共享 GPU 記憶體」，工作管理員裡看得到這兩項。
  - **NVIDIA 驅動的「CUDA - 系統記憶體備援原則」**（CUDA - Sysmem Fallback Policy，驅動 536.40 版以後才有）：預設在專用顯存不夠時，把 CUDA 的配置放到共享 GPU 記憶體，而不是回報 OOM。在 NVIDIA 控制台改成「不使用系統記憶體備援」（Prefer No Sysmem Fallback）的話，就會直接 OOM。
  - Docker 容器透過 WSL2 使用 GPU，實際上經過 Windows 的 NVIDIA 驅動，所以容器裡的 turbo 也受這個機制管理。
  - Ollama 只知道自己配置了多少，看不到有多少被搬到系統 RAM，所以照樣回報 100% 在 GPU。
  - 這台電腦的 NVIDIA 控制台實際設成哪個選項，沒有確認過；目前是依現象推定。
- 推測的原因是 Windows 顯示卡驅動的「溢出到系統記憶體」：專用顯存不夠時，驅動把一部分 GPU 資料搬到系統 RAM，透過 PCIe 存取。這不會 OOM，但運算會慢好幾倍。Ollama 依據的是它自己的配置，看不到這件事。是哪些資料被搬出去，沒有確認。
- 轉錄中提問的結果不穩定，取決於當時哪些資料被搬到系統 RAM。
- 第 3 次測試量到，turbo 轉錄完約佔 2.3 GB，不是先前推測的 4.3 GB。之前說的「qwen 被擠到 CPU」不成立。
- 產品實測時摘要花 224.6 秒，和這幾次「先轉錄、再摘要」的 184–220 秒一致，所以應該是同一個原因。

**可改進的提案**（都還沒實作）：

| # | 提案 | 改善哪個情況 | 預期效果 | 代價 |
|---|---|---|---|---|
| 1 | **轉錄完立刻卸載 turbo，再開始寫摘要**（CTranslate2 支援卸載模型） | 表 2：摘要中提問 | 摘要時顯卡上只剩 qwen（約 6.5 GB），不再溢出。摘要呼叫應該會回到只載入 turbo 時的每次 1–5 秒，提問排隊的時間也跟著縮短 | 每次上傳多幾秒重新載入；改動很小 |
| 2 | **降低 turbo 的顯存用量**：`ASR_COMPUTE_TYPE` 從現在的 `float16`（權重和運算都用 FP16）改成 `int8_float16`（權重量化成 INT8，運算仍用 FP16），權重約減半；`batch_size` 從 16 改成 8 | 表 1：轉錄中提問 | turbo 佔的顯存變少，turbo 加 qwen 比較有機會放進 8 GB，不溢出 | 權重從 FP16 降到 INT8 可能影響轉錄品質，要重新評估 WER；batch 變小，轉錄會慢一些 |
| 3 | **摘要讓路給提問**：web 在 Redis 記錄進行中的提問數，worker 每次呼叫 qwen 寫摘要前先檢查，有提問就先等 | 表 2 的排隊時間 | 提問最多只等「正在進行的那一次摘要」，不會被一連串摘要擋住 | 上傳時間變長、不固定；中等改動 |
| 4 | **GPU 輪流鎖，提問優先**：turbo 轉錄、qwen 摘要、qwen 回答都要先拿 Redis 的鎖；turbo 分段轉錄，每段之間讓提問插隊 | 表 1 和表 2 | 同一時間只有一個工作用 GPU，不溢出，提問延遲穩定 | 改動大；上傳時間變長 |
| 5 | **ASR 改用 CPU**，GPU 只給 qwen，並設定 `keep_alive=-1` 讓 qwen 常駐 | 表 1 和表 2 | 提問完全不受上傳影響 | 上傳會慢很多（turbo 在 CPU 上的速度沒有量過）；要限制 worker 的 CPU 核心，避免拖慢 reranker |
| 6 | **NVIDIA 控制台改成「不使用系統記憶體備援」** | — | 不會再悄悄變慢 | 顯存不夠時會直接 OOM，提問或上傳失敗。要搭配提案 4 才能用 |

- 以改動大小和效果來看，提案 1 最划算，可以直接解決表 2 的大部分延遲。表 1 要靠提案 2、4 或 5 來解決。
- 上面的預期效果都是推論，實作後要用同樣的方式重測，比較這兩張表。

**上傳限制（2026-12-01 已實作）**：
- 只限檔案大小不夠，worker 的 RAM 看的是時長。
- 已套用的上限：
  - 檔案 ≤ **600 MB**（原本 500，同日改成 600，理由見「系統架構設計」第 5 點），而且時長 ≤ **4.5 小時**，這樣涵蓋全部 27 集。後端分段寫入磁碟（每次 1 MB），超過大小、超過時長或讀不出音檔都拒絕並刪檔；Streamlit 的上限也改成 600 MB（預設 200 MB）；
  - worker 的上限從 6G 提高到 **7G**，frontend 依實測設 **3G**（見下方「Streamlit 和 Qdrant 實測」）。
- 所有容器的上限加起來是 14.5G：web 3、worker 7、frontend 3、qdrant 1、redis 0.5。仍在 WSL2 預設的約 15.8 GB 以內，留約 8%。

**Streamlit 和 Qdrant 實測**（2026-12-01）

frontend（Streamlit）：
- 做法：用同一個映像和 `.streamlit/config.toml` 開測試容器，用程式模擬瀏覽器（Streamlit 的 websocket 協定）：上傳檔案到 Streamlit，再按「開始上傳」，讓 `frontend.py` 把檔案送到正式的 web。測試容器關掉 XSRF 保護，方便程式連線，不影響記憶體行為。每 0.2 秒記錄 cgroup 的 anon 和頁面快取。
- 測試檔是 16 kHz 單聲道 wav，時長超過 4.5 小時，所以 web 收完會回 413，不會真的排轉錄；前端顯示「上傳失敗：Audio is … h; the limit is 4.5 h.」，流程完整走過。

| 測試檔 | 容器上限 | 閒置 | anon 高峰 | 結果 |
|---|---|---|---|---|
| 538.3 MiB（4.9 小時） | 6G | 47 MiB | 2,040 MiB | 正常 |
| 599.7 MiB（5.46 小時） | **3G** | 46 MiB | **2,395 MiB** | 正常，沒有 OOM |

- 高峰約是檔案大小的 4 倍，出現在按下「開始上傳」之後。Streamlit 收檔時先把檔案整份讀進記憶體保存（`UploadedFileManager`），requests 組 multipart 請求本體時再複製，過程中還有暫時的副本。
- 上傳結束後，檔案仍留在這個瀏覽器 session 的記憶體裡（約檔案大小），直到 session 結束。
- 所以原本的 2G 撐不住 600 MB 的上傳，改成 3G。
- 可改進：前端改用串流方式送出（例如 httpx 直接傳檔案物件、分段讀取），可以省掉大部分副本，就能把上限降回 2G。還沒做。

Qdrant：
- 目前存了產品的 282 點，加上 9 個評估 collection 約 7.3 萬點，磁碟上 455 MB。
- cgroup：anon **134 MiB**，頁面快取約 860 MiB。`memory.events` 的 max 是 9,349 次，表示碰到 1G 上限時一直在回收快取；`oom_kill` 是 0。
- Qdrant 用 mmap 讀 segment，快取會一直填到上限，這是正常的；真正佔用的只有 134 MiB，1G 足夠。只有產品資料時會更小。
- 要支援 6 小時，worker 要 9G，加起來會超過 WSL2 的上限，要在 `.wslconfig` 把 WSL2 調到 20 GB 以上。
- 根本的解法是分段解碼、分段轉錄，讓 RAM 不再隨長度增加。

**embedding 和 BM25 實測**（2026-12-01）
- 做法：用 worker 映像開一次性容器，跑和產品相同的呼叫（`HuggingFaceEmbeddings("BAAI/bge-small-en-v1.5")`、`FastEmbedSparse("Qdrant/bm25")`），輸入 FTX 那集逐字稿切成的 241 個 chunk（每個約 600 字元，含模擬的集名和摘要前綴）。讀 `/proc/self/status` 的 VmRSS／VmHWM 和 torch 的顯存峰值。不碰正在跑的系統。
- 程式沒指定裝置，sentence-transformers 看得到 GPU 就用 `cuda:0`。web 容器沒有 GPU，所以提問在 CPU 上算；worker 有 GPU，所以入庫在 GPU 上算。之前文件和簡報寫「embedding 在 CPU」只對提問成立。

| 情況 | 載入模型 | 算 241 個 chunk | 一題查詢 |
|---|---|---|---|
| CPU（同 web，限 3g） | RSS 786 → 1,214 MiB，8.0 秒 | 高峰 1,375 MiB，4.4 秒 | 14 毫秒 |
| GPU（同 worker，限 7g） | RSS 803 → 1,960 MiB；torch 顯存 172 MiB | RSS 2,088 MiB；torch 顯存峰值 290 MiB，0.4 秒 | 6 毫秒 |

- 786 MiB 是 import torch、sentence-transformers、langchain 之後的基準，web 裡 reranker 本來就要 import 這些。扣掉基準，embedding 在 CPU 上約 0.6 GB。
- GPU 上 RSS 多約 1.2 GB，是 torch 初始化 CUDA 載入的函式庫；torch 顯存 290 MiB 不含 CUDA context。worker 的 RAM 斜率（0.2 + 每小時 1.06 GB）是走完整條入庫流程量的，已經包含這部分。
- BM25：載入 0.1 秒，241 個 chunk 的 RSS 變化不到 1 MiB，量不出來。
- 可改進：若要讓入庫不碰 GPU（例如轉錄後卸載 turbo 的提案），給 `HuggingFaceEmbeddings` 指定 `model_kwargs={"device": "cpu"}`，代價是 241 個 chunk 從 0.4 秒變 4.4 秒。還沒改。

## ASR 重測：`prompt` 逐字稿放在 V4 上

### 事前凍結的規則（2026-12-02，看結果之前寫下，使用者同意）

**為什麼重測**：ASR_opt 的變化大多是 chunk 切點洗牌造成的雜訊（1000 字元切一刀，前面改一個字，後面切點全部移動）。V4 改成句子邊界切段、加上 reranker 和前後段視窗，可能比較不受洗牌影響，所以用 V4 再測一次。只測 `prompt`：不需要 LLM 校正、上傳成本最低，專有名詞也有改善。

**事先要知道的上限**：`prompt` 改對的專有名詞只占全部出現次數的 0.32%，答案關鍵詞的數量完全沒變。就算洗牌雜訊完全消失，效果很可能仍小於 70 題能偵測的差距（約 ±9 個百分點），所以「不顯著」是預期中最可能的結果。

| 項目 | 凍結的內容 |
|---|---|
| 假設 | `prompt` 逐字稿放在 V4 架構上，Context Recall 會提高 |
| 比較 | V4+prompt 對 V4（既有結果 `eval/results/04-retrieval/rag/v4`），**只比這一次** |
| 主要指標 | 只有 **Context Recall**：差值的 95% 信賴區間整段大於 0 才算成功 |
| 信賴區間 | 以集數重抽的成對 bootstrap（`episode_bootstrap`，1 萬次）；以題目重抽的區間一併報告，但不拿來判斷 |
| 護欄 | Answer Correctness、Faithfulness 不能顯著變差（區間整段小於 0 就算失敗）；護欄只能擋下結果，不能宣稱成功 |
| 只報告 | Context Precision |
| 逐字稿 | `eval/results/03-asr/transcripts/prompt`（ASR_opt 已產生，不重新轉錄） |
| 摘要 | 沿用 V4 的 `eval/results/04-retrieval/summaries.json`（由 baseline 逐字稿寫成），不重寫，只讓 chunk 內文不同（`build_index --summaries`） |
| 其他設定 | 和 V4 相同：`--variant v4`、回答 temperature 0、seed 42、同一個付費評分器、同樣排除 10 題 |
| 結果處理 | 不論好壞都記在這一節；不換指標、不換變體重試 |

### 結果（2026-12-02）

**判定：不成功，ASR 維持 baseline。** 主要指標 Context Recall 沒有顯著進步（平均反而 −2.1 個百分點）；護欄 AC、Faithfulness 都沒有顯著變差。

| 指標 | V4 | V4+prompt | 差（個百分點） | 以集數重抽 95% CI | 以題目重抽 95% CI | 三組 | 變好／變差題數 |
|---|---|---|---|---|---|---|---|
| **Context Recall（主要）** | 86.0% | 83.8% | −2.1 | [−10.7, +6.0] | [−9.3, +5.0] | +2.1 / 0.0 / −8.7 | 3 / 4 |
| Context Precision（只報告） | 79.0% | 79.6% | +0.6 | [−6.4, +8.7] | [−5.9, +6.5] | +5.0 / +1.3 / −4.8 | 18 / 14 |
| Answer Correctness（護欄） | 62.9% | 59.7% | −3.3 | [−8.2, +1.2] | [−7.9, +0.9] | +2.5 / −2.9 / −9.7 | 18 / 20 |
| Faithfulness（護欄，n=67） | 85.8% | 85.6% | −0.2 | [−5.9, +5.7] | [−7.2, +6.8] | −5.5 / +5.2 / 0.0 | 4 / 7 |

- 拒答（70 題內）：V4 3 題（q10、q49、q75）→ V4+prompt 6 題（q10、q28、q49、q60、q71、q75）。
- CR 只有 7 題有變化，每題都是整題翻轉：變好 q10、q75（0 → 100%）、q11（0 → 50%），變差 q28、q31、q46、q53（100% → 0%）。洗牌雜訊比 1000 字元切段時少很多（ASR_opt 時 34 題有變化），但剩下的變化方向互相抵銷。
- AC 平均 −3.3 個百分點、三組有兩組變差，但區間包含 0，沒有觸發護欄。
- 和事前預期一致：`prompt` 改對的地方太少，碰不到答案，換成 V4 架構也測不出好處。這 7 題是否和專有名詞有關沒有逐題讀過，依規則也不再追加分析去找成功的理由。
- 執行：索引 `acqpod_r4_v4_prompt`（12,809 個 chunk；V4 12,752 個），回答和評分在 `eval/results/05-asr-on-v4/rag/v4_prompt/`；付費評分 652 次請求、1,152,490 tokens（Groq 快取命中輸入 525,312）。

## 換模型的牽制關係（2026-12-02 討論，未實測）

討論的是在目前硬體下，能不能把 reranker 換成 `bge-reranker-v2-m3`、embedding 換成 `Harrier-OSS-v1-270M` 或其他模型（embedding 和 reranker 都放 CPU），以及讓 chunk 變長。除了標「實測」的數字，都是用參數量推估：fp32 權重約等於參數量 × 4 bytes，實際 RAM 會再多一些。

### 一、四條限制

| 限制 | 數值 | 卡住的選擇 |
|---|---|---|
| A. web 的 RAM（提問時用 embedding 和 reranker） | 現在峰值約 1.6 GB（實測），上限 3G；compose 上限合計 14.5G，WSL2 約 15.8 GB，只剩約 1.3 GB 能加給 web | embedding 和 reranker 兩個加起來的增量 ≤ 約 1.3 GB |
| B. worker 的 RAM（入庫時用 embedding，改成 CPU 之後） | 4.29 小時那集峰值 5.1 GB（實測），上限 7G，剩約 1.9 GB | 只卡 embedding |
| C. qwen 的 context（`num_ctx=8192`） | 15 個 chunk（前 5 名各帶前後 1 段）+ 提示詞和問題 + 回答 | 每個 chunk 約 450–500 token |
| D. reranker 的讀取長度 | `bge-reranker-base` 最多讀 512 token，更長的被截掉 | chunk ≤ 512 token；換 v2-m3 能讀更長，但 CPU 延遲大致和長度成正比 |

### 二、RAM：embedding 和 reranker 共用約 1.3 GB

各模型比現在多用的 RAM（fp32 推估）：

| reranker | 增量 | embedding | 增量 |
|---|---|---|---|
| `bge-reranker-base`（現在） | 0 | `bge-small-en-v1.5`（現在） | 0 |
| `bge-reranker-v2-m3` | 約 +1.2 GB（2.8 億 → 5.7 億參數） | `Harrier-OSS-v1-270M` | 約 +1.0 GB |
| | | `nomic-embed-text-v1.5` | 約 +0.4 GB |
| | | `Qwen3-Embedding-0.6B` | 約 +2.3 GB |

| 組合 | web 增量 | 放得進 1.3 GB？ |
|---|---|---|
| v2-m3 + bge-small | 約 +1.2 | 勉強 |
| v2-m3 + nomic | 約 +1.6 | 不行 |
| v2-m3 + Harrier | 約 +2.2 | 不行 |
| base + Harrier | 約 +1.0 | 可以 |
| base + Qwen3-0.6B | 約 +2.3 | 不行；worker 也放不下（限制 B） |

- reranker 換 v2-m3，embedding 只能留 bge-small：v2-m3 一個就吃掉約 1.2 GB，連 nomic 都放不下。
- embedding 換 Harrier，reranker 只能留 base：剩約 0.3 GB，不夠換 v2-m3。
- 兩個都換只有三條路：模型改 bf16 或 int8 量化（RAM 約減半，但在 CPU 上通常更慢，分數也要重評）；從別的容器挪 RAM（worker 的 7G 是給 4.29 小時的音檔、frontend 的 3G 是給 600 MB 的上傳，挪了就要降低上限）；或用 `.wslconfig` 加大 WSL2（吃掉 Windows 和 Ollama 的 RAM）。

### 三、chunk 長度：大 embedding 的長文本能力被 qwen 卡住

- 現在每個 chunk 是 400 字元內文加 321 字元的集名和摘要，約 180 token；15 個約 2,700 token。
- 上限：(8192 − 提示詞和問題約 300 − 回答約 400) ÷ 15 ≈ 500 token。集名和摘要的約 80 token 也算在內，內文大約只能到 420 token。chunk 最多只能放大約 2.5 倍，`bge-small` 的 512 token 本來就讀得了，Harrier、Qwen3 的 32K 和 BGE-M3 的 8K 在這裡用不到。

| 想讓 chunk 更長的做法 | 撞到什麼 |
|---|---|
| 提高 `num_ctx`（例如 16K） | KV cache 顯存翻倍（qwen3:8b 推估 8K 約 1.2 GB → 16K 約 2.4 GB），和「提問優先、不溢出」的目標衝突；8-bit KV cache 可抵銷一半 |
| 拿掉前後段視窗（⑤），或前 5 名減成前 3 名 | 拆掉 V4 已證實有效的部分，要重新評估 |
| 只加長 chunk、其他不改 | 被限制 C 擋在約 500 token；reranker base 讀到 512 就截掉（限制 D），換 v2-m3 才讀得完，又回到第二節的 RAM 問題，延遲也會增加 |

### 四、牽制關係

```
想用大 embedding 的長文本能力
  → chunk 要加長
      ✗ qwen num_ctx 8192 ÷ 15 個 chunk ≈ 500 token
          → 提高 num_ctx → KV cache 顯存增加 → 和「提問優先、不溢出」衝突
          → 減少視窗或前 5 名 → 拆掉 V4 證實有效的部分
      ✗ reranker base 只讀 512 token
          → 換 v2-m3 → web RAM +1.2 GB → embedding 只能留 bge-small
                     → CPU 延遲增加

想換大 embedding（Harrier）
  → web RAM +1.0 GB → reranker 只能留 base
  → worker 改用 CPU 算 → 1.9 GB 的空間裡放得下

想換大 reranker（v2-m3）
  → web RAM +1.2 GB → embedding 只能留 bge-small
```

### 五、結論：目前硬體下只能二選一

| 方案 | 換什麼 | chunk | 要驗證的 |
|---|---|---|---|
| 甲 | reranker 換 v2-m3，embedding 留 bge-small | 維持約 180 token，或加長到 ≤ 500 | v2-m3 在 CPU 上的延遲；web 4G 夠不夠 |
| 乙 | embedding 換 Harrier，reranker 留 base | 維持約 180 token，或加長到 ≤ 500（受 base 的 512 限制） | Harrier 在 web 和 worker 的 RAM；入庫時間；要重建索引 |

- 長文本不是可行的方向，除非放棄某一條已驗證的設計（V4 的視窗、提問優先的顯存目標），或升級硬體。
- 甲、乙分開做，一次只改一層，各自先凍結「必須顯著進步才換」的規則。甲不用重建索引，成本比較低，適合先做。
- 兩個都換要靠降低精度或量化，會多出延遲和分數的變數，要另外評估。

## 4. generation_opt（生成優化）

還沒開始。目前從資料看到的線索：
- qwen3:8b 在「只能根據 Context」的規則下太保守：題目和 chunk 的用詞稍有不同就拒答，例如 q49 的「持股」對上「投票權」，以及 q43。
- Faithfulness 抓不到逐字稿本身的錯誤。例如 ASR 把 McKenzie 改成 Bezos 時，qwen 照著寫，Faithfulness 還是滿分，要靠 Answer Correctness 才會扣分。

## 評分規則的修正

**Answer Correctness：回答拆不出陳述時，事實分數算 0**

這是事後修訂，2026-11-29 由使用者決定，已寫進 spec 5.4。

**問題**：在 RAGAS 0.4.4（`ragas/metrics/collections/answer_correctness/metric.py`）裡，回答拆不出陳述時，事實分數直接設成 1.0，原始碼的註解是「assume perfect match」（假設完全相符）。所以同一句拒答拿到的分數，取決於 judge 第一步怎麼拆陳述：

| 情況 | 例子 | 修正前 | 修正後 |
|---|---|---|---|
| 拒答被拆成一條陳述，判為錯誤 | baseline q43、`prompt` q10、q14 | 約 0.12 | 不變 |
| 拒答拆不出陳述，被當成全對 | baseline q06、q28、q34、q40、q49、q80 | 約 0.86–0.88 | 約 0.11–0.13 |

這會讓「把拒答救回來的變體」吃虧。

**規則**：回答拆不出陳述、但參考答案有陳述時，事實分數算 0。修正後的分數等於原分數減 0.75，也就是只剩語意相似度的部分，不必再呼叫 judge。

**實作**：`eval/acqpod/judge/refusal_fix.py`
- 免費和付費評分器寫出 row 時都會自動套用。
- 已經評完的 run，可以用 `python -m eval.acqpod.judge.refusal_fix <run_dir>...` 離線重算。
- 快取存 RAGAS 原始分數；`ragas.jsonl` 另外記 `answer_correctness_ragas`（原始分數）和 `answer_correctness_fix`。

**已套用的 run**：baseline、`prompt`、`llm`。

**Answer Correctness 平均的變化**

| run | 修正前 | 修正後 |
|---|---|---|
| baseline | 0.6547 | 0.5904 |
| `prompt` | 0.6431 | 0.6110 |
| `llm` | 0.6277 | 0.5634 |

## 已知的評分問題

**付費評分器的結束碼**

`score_paid` 把拒答造成的 Faithfulness NaN 也當成失敗，所以回傳結束碼 4。這是預期中的結果，不是真的評分錯誤，判斷方式之後要修。

# 第 0 步：ASR 模型選型

來源：acqpod 評估設計文件的「第 0 步」（現行版本：`docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`）。

## 測試條件
- **音檔**：Qualcomm 那集的前 20 分鐘（1200 秒）。
- **ground truth**：acqpod 的原生參考逐字稿，排除廣告段落（下載的音檔廣告和參考稿裡的不同）。
- **切段**：三個模型吃同一批段落，都是用 VAD 在停頓處切、每段最多 30 秒（faster-whisper 1.2.1 batched 模式的切法：Silero VAD，`min_silence_duration_ms=160`）。
- **執行環境**：Docker 裡的 RTX 5060 8 GB。

## 比較結果

| 模型 | WER | RTFx | 專有名詞（111） | Peak VRAM |
|---|---|---|---|---|
| openai/whisper-large-v3-turbo | **11.78%** | 92.3 | **105（94.6%）** | **5335 MiB** |
| TheStageAI/thewhisper-large-v3-turbo | 13.94% | 34.1 | 104（93.7%） | 6676 MiB |
| nvidia/parakeet-tdt-0.6b-v3 | 14.95% | **292.7** | 103（92.8%） | 7746 MiB |

turbo 的執行方式：faster-whisper 的 `BatchedInferencePipeline`，模型是 CTranslate2 轉換版 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，batch size 16、fp16、`language="en"`。第 1 步換產品 ASR 時沿用這組設定。

## 指標的意思與計算方式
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

## 結論
**使用 openai/whisper-large-v3-turbo 模型作為 ASR 模型。**
- WER 和專有名詞召回率都是三者最好，VRAM 用量也最低。
- 速度雖然不如 Parakeet，但 RTFx 92.3 處理第 1 步的 12 小時音檔只要約 8 分鐘，已經足夠。

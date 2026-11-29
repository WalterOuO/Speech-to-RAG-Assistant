# acqpod speech RAG 實驗觀察

把每個階段的實驗結果和發現集中記在這裡。**只保留最新的版本**：結論被推翻或資料被取代時，直接改寫或刪除舊內容，不保留歷史，歷史交給 git。

詳細的設計和數字以這些檔案為準：
- spec：`docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`
- 各步結果：`eval/results/<步驟>/README.md`

最後更新：2026-11-29

## 共用設定

| 項目 | 設定 |
|---|---|
| 資料 | Acquired podcast 27 集；80 題，排除 10 題後計 70 題（`eval/acqpod/frozen/excluded.json`） |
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
| 0.6457（n=70） | 0.8167（n=70） | 0.8119（n=67） | 0.5904（n=70） |

Answer Correctness 已套用拒答修正，見下方「評分規則的修正」。

**觀察**
- **拒答 7 題**：q06、q28、q34、q40、q43、q49、q80。qwen 回的都是提示詞規定的那一句「The answer cannot be found in the documents.」。原因見 data_opt 的拒答分析。
- **Faithfulness 只有 67 題**：拒答拆不出任何陳述時，Faithfulness 是 0 ÷ 0，RAGAS 回傳 NaN。7 題拒答裡有 3 題（q28、q40、q80）是這種情況。另外 4 題，judge 把拒答那句話當成一條陳述，所以照常有分數。

## 2. data_opt（ASR 逐字稿優化）

目標：提高逐字稿裡專有名詞的正確率，同時讓 RAG 不變差。

**採用規則**（spec 第 3 步，事先固定）
1. 主要判定：ASR 指標要變好，主要看專有名詞。沒通過的變體不跑 RAG。
2. RAG 護欄：Context Recall 和 Answer Correctness 都不能比 baseline 顯著變差。不要求顯著變好，因為改對一百多處專有名詞的幅度太小，70 題測不出顯著進步。Faithfulness 會計算並報告，但不進採用規則。

**事後修訂**：答案關鍵詞的比對方式是看到結果後才修訂的（`556973a`），改成忽略空格（`Mac OS` 等於 `macOS`），而且數字只從真正的英文數字詞轉換。

### 實驗與規則 1 結果

增減都是相對於 baseline。

| 變體 | 做法 | WER | 專有名詞（不重複） | 專有名詞（出現次數） | 答案關鍵詞 | 規則 1 |
|---|---|---|---|---|---|---|
| 實驗 1 `prompt` | 轉錄時用 `initial_prompt` 給該集標題和詞表前 60 個名字 | 15.42% | +25 | +130 | 130（±0） | ✅ |
| 實驗 1 `hotwords` | 同樣的內容改用 `hotwords` 給 | 15.43% | +22 | +128 | 130（±0） | ✅ |
| 實驗 2 `dict` | 轉錄後用字典校正，39 處替換 | 15.42% | +3 | +8 | 130（±0） | ✅ |
| 實驗 3 `llm` | 轉錄後用 qwen3:8b 看上下文校正，2,503 段裡退回 67 段 | 15.43% | +24 | +102 | 131（+1） | ✅ |
| 規則 3 `prompt_llm` | 在 `prompt` 的逐字稿上再做 `llm` 校正 | 15.44% | +38 | +189 | 130（±0） | ✅ |

**觀察**
- 全部都是靠專有名詞通過的，WER 幾乎沒變（差距不到 0.01 個百分點）。
- 在 faster-whisper 的 `BatchedInferencePipeline` 裡，`prompt` 和 `hotwords` 都放在每一段的「前文」位置，提示也沒有超過 223 token 的截斷長度，所以兩者幾乎相同。只拿 `prompt` 跑護欄。
- `llm` 改對和改錯的地方大致互相抵銷：
  - 改對：Sinegal、Andersen
  - 改錯：LVMH→LVM、McKenzie→Bezos
- `dict` 和 `hotwords` 通過了規則 1，但使用者決定不跑護欄。
- `prompt_llm` 的專有名詞增加幅度（+38）大約是兩者單獨相加（+25、+24）扣掉重疊的部分，也是目前最多的。答案關鍵詞沒有因此再多對。

### 規則 2（RAG 護欄）：`prompt`、`llm`、`prompt_llm` 都通過

**各指標平均**（Answer Correctness 已套用拒答修正）

| 變體 | Context Precision | Context Recall | Faithfulness | Answer Correctness | 拒答題數 |
|---|---|---|---|---|---|
| baseline | 0.6457 | 0.8167 | 0.8119（n=67） | 0.5904 | 7 |
| `prompt` | 0.6282 | 0.8060 | 0.8113（n=68） | 0.6110 | 6 |
| `llm` | 0.6408 | 0.8095 | 0.8431（n=66） | 0.5634 | 7 |
| `prompt_llm` | 0.5918 | 0.7667 | 0.8469（n=68） | 0.5746 | 4 |

**和 baseline 的成對比較**（平均差，括號內是 95% 信賴區間）

| 指標 | `prompt` | `llm` | `prompt_llm` |
|---|---|---|---|
| Context Recall（護欄） | −0.0107（−0.0894, +0.0679） | −0.0071（−0.0214, +0.0000） | −0.0500（−0.1429, +0.0357） |
| Answer Correctness（護欄） | +0.0206（−0.0507, +0.0920） | −0.0270（−0.0720, +0.0111） | −0.0158（−0.1028, +0.0699） |
| Context Precision | −0.0175（−0.0910, +0.0555） | −0.0049（−0.0639, +0.0539） | −0.0539（−0.1341, +0.0275） |
| Faithfulness | −0.0034（−0.0910, +0.0841），n=67 | +0.0340（−0.0306, +0.1043），n=66 | +0.0484（−0.0443, +0.1457），n=66 |
| 判定 | ✅ 通過 | ✅ 通過 | ✅ 通過 |

- 所有指標都沒有顯著差異，所以三個都通過護欄。
- **`prompt_llm`**：
  - 拒答最少（4 題），救回 q06、q40、q43、q49，但新增了 q08 的拒答。
  - Context Recall 和 Context Precision 的平均在三個變體裡掉最多（各約 −0.05）。檢索變差最多的是 q01、q08、q14、q23、q31。
  - 規則 1 上專有名詞改對最多，但在 RAG 上沒有換來更好的檢索。
- 「不顯著」不代表沒有效果：信賴區間很寬，例如 `prompt` 的 CR 和 AC 寬度約 0.14–0.16。
- **`prompt`**：Answer Correctness 進步最多的是 q06、q40、q49，正是它救回的三題拒答。
- **`llm`**：
  - Context Recall 只有 q41 一題變差，信賴區間上限剛好是 0。依規則「上限 < 0 才算顯著變差」，所以算通過，但已經在邊界上。
  - Answer Correctness 平均略降。
- Faithfulness 少掉的題目，是兩邊有任一邊為 NaN 的題：`prompt` 不計 q28、q40、q80；`llm` 不計 q28、q40、q68、q80；`prompt_llm` 不計 q08、q28、q40、q80。`llm` 的 q68 回答是「woo woo w zero zero…」，拆不出陳述。
- 結果檔：
  - 分數：`eval/results/03-asr/rag/<變體>/`
  - 比較報告：`eval/results/03-asr/reports/<變體>-guard/`
- 評分用付費評分器，每個變體約 110 萬 tokens、4～5 分鐘。`prompt_llm` 是 1,109,351 tokens（輸入 999,227、輸出 110,124），677 次請求，258 秒。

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
- **實測命中率**（`prompt_llm`）：999,227 個輸入 token 裡，有 590,592 個由 Groq 快取提供，**命中率 59.1%**。`prompt`、`llm` 是在加入這項記錄之前評的，沒有實測數字。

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

### 拒答的題目

只列計分的 70 題。「答案在不在前 5 名」是用答案關鍵詞比對檢索到的 5 個 chunk，並參考 Context Recall（CR）。這是事後診斷，不能拿來優化。

| 題目 | baseline | prompt | llm | prompt_llm | 答案在不在前 5 個 chunk 裡 |
|---|---|---|---|---|---|
| q06 Costco 多久賺到 10 億 | 拒答 | **有答** | 拒答 | **有答** | baseline、llm 不在；prompt、prompt_llm 在 |
| q28 SpaceX 員工數 | 拒答 | 拒答 | 拒答 | 拒答 | 四個都不在 |
| q40 啟發 DoorDash 的店主 | 拒答 | **有答** | 拒答 | **有答** | baseline、llm 不在；prompt、prompt_llm 在 |
| q80 Trip Hawkins 最喜歡的遊戲 | 拒答 | 拒答 | 拒答 | 拒答 | 四個都不在（前 5 名被 Nintendo 那集佔走） |
| q34 Hedy 的專利 | 拒答 | 拒答 | 拒答 | 拒答 | 只找到部分；prompt、prompt_llm 的 CR = 1 |
| q43 Ben Franklin 店的租金比例 | 拒答 | 拒答 | 拒答 | **有答**（AC = 1） | baseline、llm、prompt_llm 在；prompt 不在 |
| q49 John Foley 的持股 | 拒答 | **有答** | 拒答 | **有答** | 四個都在 |
| q10 資訊理論 | 有答 | 拒答 | 有答 | 有答 | CR = 1 |
| q14 Werner Vogels 的 Quora 文 | 有答 | 拒答 | 有答 | 有答 | baseline、llm 在；prompt 只找到部分；prompt_llm 不在 |
| q08 Arnault 家族出資收購 Boussac 的金額 | 有答 | 有答 | 有答 | 拒答 | baseline、prompt、llm 在；prompt_llm 不在 |

`llm` 拒答的題目和 baseline 完全相同。

### 拒答的原因

提示詞（`app/services/prompt.py`）規定 qwen 只能根據 Context 回答，找不到就一字不差地回「The answer cannot be found in the documents.」。拒答的原因分成兩類：

**1. 檢索沒找到答案（大多數）**
- q28、q80 在三個 run 都沒有檢索到答案；q06、q40 在 baseline 和 llm 也沒有。這些題的 CR 都是 0，qwen 拒答是照規定。
- 逐字稿的小改動會讓 chunk 的邊界和文字跟著變，排名也會變：
  - `prompt` 讓 q06、q40 的正確 chunk 進了前 5 名，CR 從 0 變成 1，qwen 也答對了。
  - q43 則相反，`prompt` 把正確的 chunk 擠出了前 5 名。
  - `prompt_llm` 的 q08：答案句「The Arno family puts up $15 million」在四份逐字稿裡一字不差，不是校正改錯字。是其他地方的改動讓 chunk 邊界和排名變了，含這句的 chunk 掉出前 5 名，CR 從 1 變成 0。

**2. 答案在 chunk 裡，qwen 太保守**
- **q49**：chunk 寫的是「he controls 39.6, so right around 40% of the voting power of Peloton's stock」。題目問的是「持股」，chunk 講的是「投票權」，qwen 判斷兩者不一樣，所以拒答。`prompt` 檢索到的 chunk 幾乎相同，前 3 名都一樣，qwen 卻答了。可見 qwen 對 chunk 裡很小的文字差異很敏感。
- **q43**：chunk 寫著「the crazy 5% rent charge」，但沒有直接講「租金占營收比」，qwen 沒有把兩者連起來。
- `prompt` 的 **q10、q14** 也屬於這一類：CR 是 1 或 0.25，qwen 卻拒答。

### 為什麼不跳過拒答的題目

後續的變體不會照 baseline 的拒答名單刪題。CP、CR、Faithfulness、Answer Correctness 都維持 70 題。

1. **拒答是系統跑出來的結果，不是題目本身的問題。** 已排除的 10 題都是題目本身有問題，而且在看結果之前就凍結了。用 baseline 的表現刪題，等於拿其中一方的成績決定考哪些題。
2. **跳過會剛好刪掉變體能改進的地方。**
   - `prompt` 救回了 q06、q40、q49，跳過就看不到。
   - q28、q80 是檢索沒找到答案，正是 retrieval_opt 要解決的。
   - 反過來，變體在其他題新增的拒答（例如 `prompt` 的 q10、q14）照樣會算。這樣只算得到變差、算不到變好，結果偏向 baseline。
3. **Context Precision 和 Context Recall 不看回答。** 它們只看題目、檢索到的 chunk 和參考答案，qwen 有沒有拒答都不影響分數。q28、q80 的 CR 是 0，這正是檢索失敗的真實紀錄。
4. **Faithfulness 少掉的題數不是排除，而是算不出來。** 拒答拆不出陳述，0 ÷ 0 沒有值。成對比較時，只要有一邊是 NaN，那一題的 Faithfulness 就兩邊都不算。這只影響 Faithfulness，而且每次比較各自決定。

真正要修的是拒答被算成幾分，已經改成一律以事實分數 0 計算，見下方「評分規則的修正」。另外，每個變體的拒答題數，以及救回、新增了哪些題，都會另外列出來。這只用來說明，不進採用規則。

### 實驗 4 `adcut`：刪除廣告（規則 1 沒過、規則 2 通過）

**為什麼要做**
- 逐字稿和索引裡都還有贊助口播和節目自我推銷。
- 用關鍵詞粗估，baseline 前 5 名的 400 個 chunk 裡約有 27 個像廣告，其中包括 CR 沒拿滿分的 q06、q24、q34、q45、q46、q48。

**為什麼不能直接用凍結的 66 段廣告區段**
- 那些區段是拿 ASR 稿和參考稿逐字比對找出來的，只用來讓 WER 計分公平。拿來刪逐字稿等於偷看答案。
- 產品端上傳音檔時也沒有參考稿可以比對。

**做法**
- 來源是 baseline 的逐字稿。
- 依實驗 3 的方式切成約 300 字一段，每段再切成編號的句子。qwen3:8b 只回答「哪幾句是廣告」，程式刪掉那幾句，其他句子一字不改。
- qwen 只看得到逐字稿片段本身。
- 程式：`eval/acqpod/asr/ad_cut.py`。

**採用規則**
- 照規則 1、2 跑。
- 使用者決定：規則 1 沒過也照樣跑規則 2，最後兩個規則的結果一起呈現。重點是看 Context Precision 和 Context Recall 有沒有進步。

**偵測器的版本**（用 doordash 試跑後修訂）

偵測器屬於實驗本身、不是評分標準。下面的推銷用語、開頭和結尾句型，都是看了 ASR 稿和 doordash 的試跑結果才定的，所以註明為事後調整。

| 版本 | 做法 | doordash 結果 | 問題 |
|---|---|---|---|
| 第 1 版 | 每一段都交給 qwen 逐句判斷 | 刪 81 句：廣告約 35 句、誤刪正文約 25 句、carve-outs 約 17 句 | 誤刪正文，例如故事開頭「So we start … on the Stanford campus in the fall of 2012」 |
| 第 2 版 | 只有含推銷用語的段落才交給 qwen；prompt 明說大部分句子不是廣告、故事內容和 carve-outs 都不算；縮寫不斷句 | 94 段送出 15 段，刪 28 句：廣告 25 句、誤刪正文 1 句 | 漏刪：一段口播約 400 字、跨好幾段，中間的段落沒有推銷用語，所以留下來 |
| **第 3 版（採用）** | 贊助口播用規則切，自我推銷仍交給 qwen（見下方） | Legora、Vanta、Statsig 整段刪除；LP、Slack、email、訂閱的宣傳也刪除 | 見下方「已知限制」 |

**第 3 版的做法**

1. **贊助口播用規則切，不經過 qwen。**
   - 從開頭句型「now is a great time to talk about / tell you about / thank …」，刪到結尾的「xxx.com slash acquired」。
   - 兩者相距超過 450 字就不切。
   - 開頭句型前面如果是一長串沒有標點的正文，就從句型本身開始切。
2. **其餘的自我推銷**交給 qwen：口播切掉之後，剩下含推銷用語的段落，用第 2 版的方式逐句判斷。

**ASR 稿裡的廣告是動態插入的，27 集都一樣**
- 規則在 27 集共切出 99 段口播、31,388 字。
- 每集大多是同樣 4 段，長度也幾乎固定：Statsig 約 164 字、ServiceNow 約 298 字、Legora 約 387 字、Vanta 約 420 字。
- 也就是說，同一段廣告文字在索引裡重複了二十幾次，會在不同集之間互相干擾檢索。

**已知限制**（doordash）
- **ServiceNow 那段沒切到。** 它緊接在 LP 宣傳後面，ASR 稿裡沒有開頭句型，所以只有結尾的網址句被 qwen 刪掉，中間約 150 字的產品介紹留了下來。
- **qwen 刪了 3 句介於兩者之間的內容**：推薦朋友做的 S1 Club 電子報。
- **Vanta 的網址句留了一句**：「That's V-A-N-T-A dot com slash acquired」。它在音檔裡被拼接到別的位置，不在口播區段內。

**全量結果：刪掉了什麼**
- 27 集共刪 2,685 句、40,091 字，回覆全部解析成功。
  - 規則切掉的口播：99 段、2,184 句、31,388 字。
  - qwen 刪的自我推銷：501 句、8,703 字。165 段含推銷用語的段落送給 qwen。
- 規則切的部分都是口播。
- qwen 刪的部分大多是 LP、ACQ2、Slack、周邊商品、免責聲明、片尾「We'll see you next time」和片尾歌詞。
- **qwen 誤刪了約 30～40 句正文**，約占它刪除量的 7%。例如：
  - Berkshire：Geico 的故事，包括「Warren … loads up on Geico」。
  - Visa：約 9 句 Apple Pay 手續費的分析。
  - Disney+：訪談中「nobody eats lunch alone」那一段。
  - FTX：「2021 上半年營收翻倍」「Tom Brady 和 Gisele 拍了 FTX 廣告」。
  - NBA：球員經營個人品牌的策略。
- 原因是這些段落裡剛好有推銷用語，例如「ad」「friends of the show」，qwen 就把同一段裡在講廣告或品牌的正文一起刪掉了。
- 70 題裡沒有直接問到這些內容的題目。

**規則 1：沒過**

| 指標 | baseline | `adcut` | 差 |
|---|---|---|---|
| WER | 15.43% | 15.60% | +0.17 點 |
| 專有名詞（不重複） | 10258 | 10108 | −150 |
| 專有名詞（出現次數） | 37806 | 37328 | −478 |
| 答案關鍵詞 | 130 | 130 | ±0 |

- **參考稿裡也有口播和節目宣傳**，所以刪掉它們，在 ASR 指標上一定是扣分。
- 少掉的詞大多是廣告和宣傳用語，例如 vanta、servicenow、statsig、pilot、lp、soc、iso、acq2，加上 qwen 誤刪的正文詞，例如 brady、geico 一帶。
- 規則 1 衡量的是「和參考稿一樣」，不是「對檢索有沒有幫助」，所以這個實驗本來就預期過不了規則 1。照使用者的決定繼續跑規則 2。

**規則 2：護欄通過**

| 指標 | baseline | `adcut` | 平均差（95% 信賴區間） |
|---|---|---|---|
| Context Precision | 0.6457 | 0.6542 | +0.0085（−0.0684, +0.0853） |
| Context Recall（護欄） | 0.8167 | 0.7833 | −0.0333（−0.1071, +0.0381） |
| Answer Correctness（護欄） | 0.5904 | 0.5647 | −0.0257（−0.0851, +0.0309） |
| Faithfulness | 0.8119（n=67） | 0.7963（n=67） | −0.0007（−0.1035, +0.1035），n=66 |

- 四個指標都沒有顯著差異。
- **Context Precision 是四個 data_opt 變體裡唯一平均上升的**，但幅度很小。Context Recall 平均下降。
- 檢索變好最多的是 q45、q34、q22、q13：q34、q45 正是 baseline 前 5 名混入廣告 chunk 的題目。變差最多的是 q18、q43、q73、q11、q32。
- Faithfulness 少掉的是 q28、q40、q75、q80。
- 評分用了 1,104,592 tokens（輸入 994,448、輸出 110,144），Groq 快取命中 63.8%。
- 結果檔：
  - 刪除的句子：`eval/results/03-asr/transcripts/adcut/removed/`
  - 統計：`eval/results/03-asr/transcripts/adcut/stats.json`
  - 分數：`eval/results/03-asr/rag/adcut/`
  - 比較報告：`eval/results/03-asr/reports/adcut-guard/`

### 待辦
- 選出 data_opt。
- 如果採用 `prompt`：先問使用者，產品上傳時集數標題從哪裡來。
- 寫 `eval/results/03-asr/README.md`。

## 3. retrieval_opt（檢索優化）

還沒開始，策略清單和變體已經定案（2026-11-29，使用者決定）。

**目標**
- 讓 Context Recall 和 Context Precision 提升，同時保持 Answer Correctness。
- 不追求統計上顯著，只做邏輯上合理的策略實驗。
- **採用規則**（已寫進 spec 第 4 步）：
  - CR 或 CP 的平均提升，而且另一個的平均下降不超過 0.025。
  - AC 沒有顯著變差。
- 只試產品負擔得起的策略，因為最後要放進產品。

### 問題分析與策略設計

以下數字都來自 baseline，計 70 題。

**目前 pipeline 的問題**

1. **切段很粗糙。** ASR 逐字稿每集都是一整行，沒有任何換行，所以 chunk 幾乎都在句子中間被切斷：前 5 名的 350 個 chunk，只有 22 個剛好結束在句尾。chunk 之間也只重疊 20 個字元。這可能是最便宜的改進點。
2. **主要問題是「找對集，但找錯段」，不是「找錯集」。** 70 題中有 32 題的 5 個 chunk 全部來自正確的那一集。Context Recall 沒拿滿分的 15 題裡，也有 8 題的前 5 名有 4–5 個 chunk 來自正確的那一集，偏偏就是沒有包含答案的那一段。

其他觀察：
- 70 題都至少有 1 個 chunk 來自正確的那一集。真正被其他集擠掉的大約只有 5 題，例如 q80 被 Nintendo 那集佔走。
- Hybrid Search 已經在用了：dense 加 BM25，用 RRF 融合。
- 同一題的前 5 名會隨逐字稿的小改動而變，例如 q06、q40、q43，代表排名在邊緣的 chunk 很不穩定。

**候選策略**

篩選條件有兩個：要對症，產品也要負擔得起。

| # | 策略 | 對應的問題 | 產品成本 | 預期效果 |
|---|---|---|---|---|
| ① | 句子邊界切段，並加大重疊 | 問題 1 | 幾乎零，只改切段 | 中，主要影響 CR |
| ② | chunk 注入集數名稱（Metadata） | 只有 32 / 70 題寫了公司名，chunk 內文也常常不提公司名 | 零。產品只有檔名，所以用檔名當集名 | 中，影響 CP 和 BM25 |
| ③ | Contextual Retrieval 輕量版：每集一段摘要，加在該集每個 chunk 前面 | 同 ②，再補上整集的脈絡 | 一集逐字稿超過 qwen 的 8K context，要分段摘要再合併，每集約 10 多次呼叫，大約多 1–2 分鐘 | 中 |
| ④ | Cross-Encoder Reranker，在 CPU 上跑：先取 20 名，重排後留 5 名 | 問題 2；也處理混進前 5 名的別集和廣告 chunk | 每次提問多 1–3 秒（要實測），不和 qwen 搶 GPU | 大，通常對 CP 最有效 |
| ⑤ | Parent-Child 輕量版：用小 chunk 檢索，回傳時連前後段一起帶出 | 答案跨在兩個 chunk 之間 | 零，只是給 qwen 的 context 變長 | 中，影響 CR |

備案：調整 Hybrid Search 的權重和融合方式，成本為零。

**刷掉的點子和原因**

1. **完整版 Contextual Retrieval**：每個 chunk 都要叫一次 qwen。27 集大約要 4 小時，等於每上傳一集多等約 9 分鐘，還要佔用 GPU。
2. **HyDE、query 改寫**：每次提問要多叫一次 qwen，回答時間大約變成兩倍。
3. **Metadata Pre-filtering**：被別集擠掉的大約只有 5 題。只有 32 題的題目裡直接寫了公司名稱，其他 38 題得先推斷是哪一集，一猜錯整題就救不回來。
4. **MMR 去重**：可能把同一集裡真正相關的段落去掉，傷到 CR。

### 變體（使用者決定）

①②⑤ 幾乎零成本，一定要做。

| 變體 | 組成 | 什麼時候做 |
|---|---|---|
| 變體 1 | ① + ② + ⑤ | 一定做 |
| 變體 2 | ① + ② + ⑤ + ④ | 一定做 |
| 變體 3 | ① + ② + ⑤ + ③ | 一定做 |
| 變體 4 | ①～⑤ 全部 | 變體 3 比變體 1 有提升才做 |

所以至少 3 個、最多 4 個變體。

**評分成本**：逐字稿固定之後，同一個 chunk 會出現在不同的檢索變體裡，所以本機快取可以考慮改成逐個 chunk 存。現況見 data_opt 的「評分快取」。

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

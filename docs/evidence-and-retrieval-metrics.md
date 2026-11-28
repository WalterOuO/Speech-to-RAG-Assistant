# 證據標註與 retrieval 評估指標

這份文件說明 acqpod 評估中「檢索有沒有找對地方」怎麼量：證據片段（span）怎麼定義、怎麼找、怎麼由人確認，以及命中、hit@k、MRR 怎麼算。規格來源是 [eval spec](superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md) 的 1c 和 5.3 節；統計檢定的白話說明見 [evaluation-statistics.md](evaluation-statistics.md)。

最後更新：2026-11-28。證據草稿已完成，**尚待人工確認（ticket 13）**；命中門檻（ticket 14）和計分（ticket 16）還沒做，本文寫的是已定的設計。

---

## 1. 為什麼不是 document-based，而是 segment-based

常見的檢索評估（例如 BEIR、TREC）是 **document-based**：事先標好「這題的相關文件是 doc_17」，檢索結果裡有 doc_17 就算找到。這套做法在這裡行不通：

| 問題 | 原因 |
|---|---|
| 文件太粗 | 一集 podcast 就是一份「文件」，但一集有 2–4 小時、約 160 個 chunk，答案通常只在其中 1–2 個。前 5 名都來自正確那一集、卻都不含答案時，集數層級算命中，LLM 卻答不出來。另外題目多半直接點名公司，集數本來就容易對上，集數層級對 ASR 改動（專有名詞、數字）不敏感。集數層級只適合當輔助診斷：分辨「集數就錯」和「集數對、段落錯」。 |
| chunk 不能當標籤 | 改用 chunk 當單位的話，chunk id 會隨 ASR 版本、切段設定改變。第 3 步要比較多種 ASR 變體，每換一次就得重新標 80 題。 |
| 文字不一樣 | 索引裡放的是**我們自己 ASR 轉出來的稿**，有錯字、標點和斷句也不同；標準答案的出處在資料集附的**參考逐字稿**。兩邊無法用字串直接比對。 |

所以這裡採 **segment-based**：

1. 標註時，在**參考逐字稿**上標出能回答問題的**那段原文**（span），存的是文字本身，不存 chunk id。
2. 評估時，看檢索回來的每個 ASR chunk，**有多少比例的 span 詞彙出現在裡面**（覆蓋率 coverage）。超過門檻就算這個 chunk 包含了證據。

這樣同一份標註可以重複用在所有 ASR 變體、所有切段設定上。

最接近的已知做法是 open-domain QA（例如 DPR）的 top-k retrieval accuracy：檢索到的段落**含有答案字串**就算命中。差別在於我們比的不是短答案字串，而是一整段證據；比法也不是精確字串比對，而是容忍 ASR 錯字的詞彙覆蓋率。

---

## 2. 名詞定義

| 名詞 | 定義 |
|---|---|
| **參考逐字稿**（reference） | 資料集附的官方逐字稿：`eval/datasets/acqpod/acquired-individual-transcripts/acquired-individual-transcripts/<集數>.txt`，用 `load_reference()` 讀。證據只能從這裡取。 |
| **ASR 稿** | 我們用產品 ASR（turbo）轉出的稿：`eval/results/01-setup/asr/baseline/`。檢索索引是用它建的。 |
| **chunk** | ASR 稿切成的檢索單位（CHUNK_SIZE 1000 字元、OVERLAP 20），存在 Qdrant collection（如 `acqpod_baseline`，4445 個）。 |
| **span（證據片段）** | 參考逐字稿裡能支持標準答案的一段**原文**，逐字複製。凍結時記下所屬集數和字元起訖位置。 |
| **group（群組）** | 一題的答案由幾個獨立事實組成，就分成幾組。**同一組裡的多個 span 互為替代**：同一件事在不同地方講過，就都放進同一組。 |
| **flag（旗標）** | 對**題目本身**的疑慮，共三種，見 §5.3。 |
| **coverage（覆蓋率）** | span 的詞有幾成出現在某個 chunk 裡，見 §6.1。 |
| **命中門檻**（hit_threshold） | coverage 達到多少才算「chunk 包含這個 span」，見 §6.2。 |

### span 的規則

- **逐字**：`text` 必須和參考稿一字不差，包括彎引號 `’`（參考稿用的是 `’`，不是 `'`）、標點和空白。
- **在該集只出現一次**：這條是為了讓「這段文字在哪」只有一個答案，才能記錄唯一的起訖位置。它**不是**在說「這件事只講過一次」。如果某句話太短、在同一集出現兩次，就把它延長到唯一為止。
- **同一件事講了好幾次**：每一處各取一段唯一的原文，**全部放進同一組**。只收一處的話，檢索撈到其他處時會被誤判成沒命中，分數會偏低。
- **span 可以來自別集**：有些題目的答案在別集也講過。chunk 必須和 span 來自**同一集**，才會被拿來比對。

---

## 3. 整體流程

```
參考逐字稿 + 80 題 QA
      │
      ▼
① candidates.py ──► candidates.jsonl（每題的候選段落，只當線索）
      │                evidence_draft.json 空殼（只建一次，不覆蓋）
      ▼
② 標註者讀候選、搜逐字稿 ──► evidence_draft.json（span、群組、旗標、note）
      │
      ▼
③ review.py render ──► evidence_review.md（每個 span 加前後文，方便人看）
      │
      ▼
④ 使用者逐題審查、修改、設 confirmed: true          ◄── 人工關卡（ticket 13）
      │
      ▼
⑤ review.py freeze ──► eval/acqpod/frozen/evidence.jsonl（凍結的證據）
      │                  eval/results/01-setup/evidence/flagged.json（被標旗標的題目）
      ▼
⑥ overlap 分析 ──► 決定並凍結命中門檻 frozen/config.json          （ticket 14）
      │
      ▼
⑦ RAG 跑 80 題 ──► 每題前 k 名 chunk ──► 計分：命中名次、hit@k、MRR   （ticket 15–16）
```

**candidates 只用在 ①→②**，幫標註者縮小範圍。從 ⑤ 開始，所有評估只讀凍結的 `evidence.jsonl`。

---

## 4. 搜尋候選段落（candidates）

程式：[eval/acqpod/evidence/candidates.py](../eval/acqpod/evidence/candidates.py)
執行：`.\eval\docker_eval.ps1 eval.acqpod.evidence.candidates`
輸出：`eval/results/01-setup/evidence/candidates.jsonl`，一題一行。

每題產生兩種候選：

### 4.1 本集視窗（`own_windows`）

在**題目所屬那一集**的參考稿裡找：

1. **斷句**：遇到 `.` `?` `!` 加空白就切成一句。
2. **視窗**：連續 3 句為一個視窗，每次往後滑一句，所以每一句都會出現在 3 個視窗裡。
3. **計分**：取題目和標準答案的**內容詞**（去掉 the、is、what 等停用詞後的所有詞），算每個視窗含有其中幾個不同的詞。
4. **排序**：分數高的在前，同分取較早出現的；保留前 5 名。

### 4.2 跨集命中（`cross_hits`）

在**其他 26 集**裡找答案是否也出現過：

1. **關鍵詞**：只取標準答案裡**大寫開頭或含數字**的詞（人名、公司名、年份、金額），例如 `December`、`2020`、`68`。
2. 在別集搜第一個關鍵詞（不分大小寫），取前後各 300 字元；**這段範圍內所有關鍵詞都出現**才列為候選。
3. 最多列 10 筆。

### 4.3 候選的限制

候選分數只是「關鍵詞出現幾個」，**不代表那段真的在回答問題**。排第一名的常常只是剛好詞彙多。所以候選只是線索，不能直接當證據。

---

## 5. 產生證據草稿（evidence_draft.json）

檔案：`eval/results/01-setup/evidence/evidence_draft.json`

### 5.1 怎麼標的

草稿由 Claude（實驗 session）逐題人工判讀產生，**不是演算法輸出**：

1. 讀這題的本集視窗和跨集命中，判斷哪一段真的回答了題目。有時是第一名，有時是後面幾名。
2. 候選裡沒有合適的，就用關鍵詞直接搜參考稿。
3. 答案有幾個獨立要點就分幾組，每組挑一段原文。同一件事在別處也講過，就把那段放進同一組當替代。
4. 題目本身有問題就加旗標，理由寫在 `note`。
5. 用程式確認每個 span 都逐字存在、在該集只出現一次。

標註過程中修過錯，例如 q75 原本挑的段落其實沒有包含答案，後來換掉了。因此需要人工確認。

### 5.2 格式

```json
{
  "qid": "q03",
  "question": "Why does market fragmentation work for airline industry but could't work for Airbnb",
  "human_answer": "...",
  "file_name": "airbnb",
  "groups": [
    [ {"file_name": "airbnb", "text": "It’s actually different from the airline industry, ..."} ],
    [ {"file_name": "airbnb", "text": "But you still have room for these regional players ..."} ]
  ],
  "flags": [],
  "note": "",
  "confirmed": false
}
```

- `groups` 是「組的清單」，每組是「span 的清單」。上例有兩組：一組講航空業的跨地域網路，一組講區域業者為何仍有空間。**兩組都要被撈到**，這題才算命中。
- 若某組裡放了兩個 span，代表兩者是同一件事的不同說法，撈到任一個即可。
- `file_name` 不含副檔名，必須是 27 集之一。

### 5.3 三種旗標

旗標針對的是**題目或標準答案的品質**，跟 span 出現幾次無關。

| 旗標 | 意思 | 例子 |
|---|---|---|
| `answer_not_in_transcript` | 逐字稿裡沒有支持 human_answer 的內容 | q15 問牛仔靴和夾克，逐字稿只提到靴子 |
| `answer_not_unique` | 有其他同樣合理的答案，RAG 答了另一個會被 judge 判錯 | q12 標準答案是 Nokia，但瑞典的 Ericsson 也合理 |
| `ambiguous_wording` | 題目可以合理理解成別的問題 | 開放式「how」題，judge 難以判定哪些細節必須答到 |

目前草稿共 80 題，12 題有旗標：

- `ambiguous_wording`：q11、q32、q57、q63、q72
- `answer_not_unique`：q12、q37、q61、q69
- `answer_not_in_transcript`：q15、q54、q62（q62 沒有任何證據組）

依 spec 5.3，**有旗標的題目在後續比較中排除、分開報告**，不改寫題目；排除名單在第 1d 步開始前凍結。

---

## 6. 評估指標

程式：[eval/acqpod/rag/hit.py](../eval/acqpod/rag/hit.py)

### 6.1 覆蓋率（coverage）：一個 chunk 是否包含一個 span

```
coverage(span, chunk) = Σ_w min(span 中 w 的次數, chunk 中 w 的次數) / span 的總詞數
```

- **正規化**：兩邊都先用 ASR 計分的同一套 `tokens()`（[metrics.py](../eval/acqpod/asr/metrics.py)）：轉小寫、去標點、去 um/uh 等語助詞、去講者標籤（`Ben:`、`David:`），`%` 轉成 percent、`&` 轉成 and，連字號和斜線拆開。
- **計次數**：span 裡 `the` 出現 3 次，chunk 裡只有 1 次，就只算 1 次符合。
- **不看順序**：只比詞，不比詞序，所以 chunk 從哪裡切開都不影響。
- 範圍是 0 到 1；span 只要有一部分落在 chunk 裡，就會得到部分分數。

**例子**

- span（參考稿）：`they priced the IPO at $68 a share`
  - 正規化後：they, priced, the, ipo, at, 68, a, share，共 8 個詞（`$` 被去掉）
- chunk（ASR 稿）：`... Airbnb priced its IPO at $68 per share ...`
  - 對得上的詞：priced, ipo, at, 68, share，共 5 個
- coverage = 5 / 8 = **0.625**

### 6.2 命中門檻（hit_threshold）

- coverage ≥ 門檻，就算「這個 chunk 包含這個 span」。
- spec 建議 0.5，但**還沒凍結**。ticket 14 會先算每個 span 在 baseline ASR chunk 上的分布：
  - **最佳 coverage**：門檻太高會「誤殺」明明撈得到的 span，因為 ASR 錯字會壓低覆蓋率。
  - **非相鄰 chunk 的最高 coverage**（runner-up）：門檻太低會讓「只是詞彙相似」的 chunk 被誤判命中。
- 兩種錯誤各有幾個 span 都會寫明，門檻寫進 `eval/acqpod/frozen/config.json`，凍結後不再調整。

### 6.3 命中名次（first hit rank）：一題什麼時候算找到

輸入：這題的證據組、檢索結果（前 k 名 chunk，每個帶集數名和文字）、門檻。

1. 對**每一組**找出它第一次被滿足的名次：該名次的 chunk 和組裡**任一個** span 同一集，而且 coverage ≥ 門檻。
2. **任何一組**在前 k 名內都沒被滿足，這題就是**沒命中**（None）。
3. 否則這題的命中名次 = **各組名次中最大的那個**，也就是「到第幾名為止，所有要點都齊了」。

**例子**（q03，兩組）

| 名次 | chunk 集數 | 組 0 coverage | 組 1 coverage |
|---|---|---|---|
| 1 | airbnb | 0.31 | 0.12 |
| 2 | airbnb | **0.84** | 0.20 |
| 3 | doordash | — | — |
| 4 | airbnb | 0.40 | **0.77** |
| 5 | airbnb | 0.10 | 0.05 |

門檻 0.5：組 0 第一次滿足在第 2 名，組 1 在第 4 名，命中名次 = max(2, 4) = **4**。doordash 那個 chunk 集數不同，不拿來比。

### 6.4 整體指標

設 80 題扣掉排除題後剩 n 題：

- **hit@k** = 命中名次 ≤ k 的題數 / n，k = 1、3、5。上例那題對 hit@5 算命中，對 hit@1、hit@3 不算。
- **MRR** = 每題 1/命中名次的平均，沒命中算 0。上例那題貢獻 1/4 = 0.25。

不計分的題目：沒有證據的題目，以及在排除名單裡的題目（`--skip-flagged`）。摘要會一併記錄 skipped 題數和使用的門檻。

### 6.5 指標的用途

依 spec：

- **主指標是 hit@5**：產品的 `RAG_TOP_K = 5`，LLM 讀的就是前 5 名，證據在裡面才答得出來。比較兩版時用雙尾 exact McNemar 檢定。
- **MRR 是輔助指標**：看排序的細微改善，用成對 bootstrap 算 95% 信賴區間。
- **答案正確性是護欄**：由另開的 Claude Code judge 評分，不能顯著變差。這部分不在本文範圍。

### 6.6 已知限制

- 覆蓋率不看詞序，一個 chunk 只要湊到夠多相同的詞，即使意思不同也可能被判命中。runner-up 分析就是用來估這種風險。
- ASR 錯字（尤其專有名詞）會壓低覆蓋率，可能造成漏判。門檻要在這兩種錯誤之間取捨。
- 證據只標了標註者找到的地方。漏標的替代位置會讓分數偏低，所以人工審查時要特別補。
- 索引只有 27 集，干擾比真實情況少，hit@k 的絕對值會偏高。拿來比較版本之間的差異沒問題，但不能當成產品實際的準確率。

---

## 7. 人工驗證（ticket 13）

### 7.1 檔案在哪

| 檔案 | 用途 | 你要動嗎 |
|---|---|---|
| `eval/results/01-setup/evidence/evidence_review.md` | **閱讀用**：每題的題目、標準答案、每個 span 加前後各 200 字元，span 本身加粗，還有旗標和 note | 不用改，改了也會被重新產生覆蓋 |
| `eval/results/01-setup/evidence/evidence_draft.json` | **編輯用**：真正的標註 | ✅ 在這裡改 |
| `eval/results/01-setup/evidence/candidates.jsonl` | 原始候選，想找替代位置時可參考 | 不用改 |
| `eval/datasets/acqpod/acquired-individual-transcripts/acquired-individual-transcripts/<集數>.txt` | 參考逐字稿，要補 span 時從這裡複製 | 不能改 |

### 7.2 每題要檢查什麼

1. **span 對不對**：這段原文是否真的支持 human_answer？是否太短，看不出在講什麼？
2. **有沒有漏**：這件事在同一集或別集還有沒有講過？有的話，把那段加進**同一組**。
3. **分組對不對**：答案有幾個獨立要點就該有幾組；不該拆的就合併，該拆的就拆開。
4. **旗標合不合理**：這 12 題該不該標？其他題要不要加標？理由寫在 `note`。

都沒問題就把該題的 `"confirmed": false` 改成 `true`。

### 7.3 怎麼改

- **補 span**：打開參考逐字稿，**直接複製**原文貼進 `text`。不要手打，彎引號 `’` 和全形符號很容易打錯。
- **加替代**：在同一組的陣列裡多加一個 `{"file_name": "...", "text": "..."}`。
- **加一組**：在 `groups` 裡多加一個陣列。
- **旗標**：只能用 §5.3 的三個值。沒有旗標的題目至少要有一組，而且每組至少要有一個 span。

### 7.4 驗證工具

程式：[eval/acqpod/evidence/review.py](../eval/acqpod/evidence/review.py)，在 repo 根目錄用 PowerShell 執行：

```powershell
# 改完 draft 後重新產生閱讀檔，確認新 span 找得到、前後文正確
.\eval\docker_eval.ps1 eval.acqpod.evidence.review render

# 全部確認後凍結
.\eval\docker_eval.ps1 eval.acqpod.evidence.review freeze
```

- `render`：找不到的 span 會在閱讀檔裡標 `⚠️ 參考稿裡找不到`，可以邊改邊用它檢查。
- `freeze` 會一次列出**所有**問題，每行一個 `qid: 原因`，全部通過才會寫檔：
  - `not confirmed`：還沒設 `confirmed: true`
  - `unknown flags [...]`：旗標拼錯
  - `no flag, so every question needs at least one group ...`：沒旗標卻沒有證據
  - `group N: episode 'x' is not an evaluated episode`：集數名不對
  - `group N: span '...' not found in x`：不是逐字原文
  - `group N: span '...' found 2 times in x`：太短、不唯一，要延長
- 通過後產生 `eval/acqpod/frozen/evidence.jsonl`（每個 span 一行，帶 qid、集數、組號、原文、起訖位置）和 `flagged.json`。

凍結後，證據就是之後所有 retrieval 分數的基準，不再修改。

---

## 8. 檔案總覽

| 路徑 | 內容 |
|---|---|
| [eval/acqpod/dataset.py](../eval/acqpod/dataset.py) | 27 集清單、讀 QA（q01–q80）、讀參考逐字稿 |
| [eval/acqpod/evidence/candidates.py](../eval/acqpod/evidence/candidates.py) | 候選段落搜尋 |
| [eval/acqpod/evidence/review.py](../eval/acqpod/evidence/review.py) | render 閱讀檔、freeze 凍結與檢查 |
| [eval/acqpod/rag/hit.py](../eval/acqpod/rag/hit.py) | coverage、命中名次、hit@k / MRR、讀凍結證據與設定 |
| [eval/acqpod/asr/metrics.py](../eval/acqpod/asr/metrics.py) | `tokens()` 正規化（與 ASR 計分共用） |
| `eval/results/01-setup/evidence/` | candidates.jsonl、evidence_draft.json、evidence_review.md、flagged.json |
| `eval/acqpod/frozen/` | evidence.jsonl、config.json（命中門檻） |
| `tests/eval/test_evidence.py`、`test_evidence_review.py`、`test_hit.py` | 對應的測試 |

注意：candidates、草稿、閱讀檔、凍結證據和 ASR 稿都含有 Kaggle 資料集的題目或逐字稿內容。推到公開 remote 前，先確認授權是否允許。

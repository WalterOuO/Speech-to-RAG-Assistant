# 第 2 步：speech RAG baseline

這是之後第 3、4 步所有比較的起點：產品的 ASR 稿直接接上原本的 RAG 系統，用 RAGAS 評分。依據是 spec 第 2 步（`docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`）。

## 設定

| 環節 | 設定 |
|---|---|
| 逐字稿 | 1b 的 baseline turbo 稿（`eval/results/02-baseline/transcripts/`），27 集，沒有任何修飾 |
| 索引 | collection `acqpod_baseline`，4,445 個 chunk；`CHUNK_SIZE=1000`、`CHUNK_OVERLAP=20` |
| 檢索 | Qdrant 混合檢索（`bge-small-en-v1.5` dense 加 BM25 sparse，RRF 融合），前 5 名 |
| 生成 | `qwen3:8b`（Ollama），`num_ctx=8192`、不開推理模式，**temperature 0、seed 42** |
| 評分 | RAGAS 0.4.4（collections API）；judge 是 Groq 上的 `openai/gpt-oss-120b`，temperature 0、`reasoning_effort="low"`、`max_tokens=4096` |
| Answer Correctness | 0.75 × 事實 F1 + 0.25 × 語意相似度（`bge-small-en-v1.5`） |
| 題目 | 80 題排除 10 題（見下方），計 70 題 |

設定的原始紀錄：`run.json`（RAG）、`ragas_meta.json`（評分）。

## 結果

| 指標 | 平均 | n |
|---|---|---|
| Context Precision | 0.6457 | 70 |
| Context Recall | 0.8167 | 70 |
| Faithfulness | 0.8119 | 67 |
| Answer Correctness | 0.5904 | 70 |

- 逐題的分數、judge 的判斷理由（`judge_replies`）和各組的 token 用量，都在 `ragas.jsonl`。q01、q02 是試跑時評的，當時還沒有記錄理由和用量的功能，所以只有分數。
- **拒答 7 題**（q06、q28、q34、q40、q43、q49、q80）：qwen3:8b 都回答「The answer cannot be found in the documents.」。
- **Faithfulness 少 3 題（q28、q40、q80）**：這 3 題的拒答拆不出任何陳述，Faithfulness 是 0 ÷ 0，RAGAS 回傳 NaN。依 spec 5.2，比較時這 3 題的 Faithfulness 兩版都不計。
- **Answer Correctness 的事後修訂（2026-11-29）**：q06、q28、q34、q40、q49、q80 的拒答拆不出陳述，RAGAS 原本把事實分數當成 1.0，AC 約 0.87。修正後事實分數算 0，AC 平均從 0.6547 變成 0.5904。規則見 spec 5.4；原始分數保留在 `answer_correctness_ragas`。
- 沒有空答案。

## 排除的題目（10 題）

使用者確認後凍結，名單和理由在 `eval/acqpod/frozen/excluded.json`。

| 理由 | 題目 |
|---|---|
| 答案不唯一（`answer_not_unique`） | q12、q37、q61、q69 |
| 逐字稿裡沒有答案（`answer_not_in_transcript`） | q15、q54、q62 |
| 題目用詞會誤解（`ambiguous_wording`） | q57、q63、q72 |

## 用量

- 每題平均 tokens（不含 q01、q02）：

  | 組 | 指標 | 每題平均 |
  |---|---|---|
  | 檢索 | Context Precision、Context Recall | 約 10,500 |
  | Faithfulness | Faithfulness | 約 3,200 |
  | Answer Correctness | Answer Correctness | 約 3,400 |

  檢索這組最貴，因為 Context Precision 要對 5 個 chunk 各判斷一次。
- 總計約 122 萬 tokens（含試跑和補評），用了 8 把 Groq 免費 key，都在 2026-11-28（UTC）同一天。

## 已知限制

- **judge 沒有驗證**：沒有拿資料集的標籤比對，直接相信 RAGAS 和 `gpt-oss-120b`。
- **沒有做穩定性檢查**：temperature 0 在 Groq 上仍可能不完全一樣。快取讓輸入相同的題目不會被重評。
- **沒有保留測試集**：所有選擇都用同一組題目，最終數字會稍微樂觀。
- **索引只有 27 集**：干擾比 200 集少，Context Recall 可能偏高。
- **取樣固定**：評估時的取樣是固定的，和產品的預設取樣不同。

# acqpod 第 2 步：speech RAG baseline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 用 baseline turbo 逐字稿和現有模型跑完 RAG，以 RAGAS 評完排除後的 70 題，結果放在 `eval/results/02-baseline/`，作為第 3、4 步所有比較的起點。

**Architecture:** 不寫新程式，只用第 1 步做好的工具：
- `eval.acqpod.rag.run` 產生 contexts 和答案。已經跑完，在 `eval/results/01-setup/baseline_run1/answers.jsonl`。
- `eval.acqpod.judge.score` 分批評分，8 把 key 自動輪替。目前在背景跑。
- 評完後把整個資料夾移到第 2 步的目錄，在新位置用同一個指令重跑一次。所有題目都會命中快取，不花額度，但會重寫摘要。

**Tech Stack:** 第 1 步的評估工具（`eval/acqpod/`）、Docker（`eval/docker_eval.ps1`）、Groq `openai/gpt-oss-120b`。

**Spec:** `docs/superpowers/specs/2026-11-28-acqpod-speech-rag-eval-design.md`（第 2 步、5.1、5.2 已知限制、5.3、5.4）。

## Global Constraints

- 模型：`bge-small-en-v1.5`、`qwen3:8b`（使用者決定不另做模型選型）；逐字稿：1b 的 baseline turbo 稿，不做任何修飾；collection `acqpod_baseline`。
- 答案生成固定 temperature 0、seed 42；judge temperature 0。
- 排除 `eval/acqpod/frozen/excluded.json` 的 10 題，不再改動。
- 不呼叫 Anthropic API。`.env` 不 commit。
- `git add` 只加任務列出的路徑；commit 訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`。
- 結果含 Kaggle 的題目、答案和逐字稿片段，push 到公開 remote 前要先問使用者。

## Review Focus

1. **評分中途全部 key 額度不足（exit 3）**：要停下來把每把 key 的用量交給使用者，等額度重置後用同一個指令續跑，不能重評已評過的題目。（Task 1 Step 2）
2. **有題目評分失敗（NaN）**：要列在摘要的失敗清單裡，不能悄悄算進平均。（Task 1 Step 3）
3. **移動資料夾後快取失效**：在新位置重跑時，如果有任何題目又花了 tokens，代表快取沒命中，要查原因，不能直接接受新的分數。（Task 2 Step 2）

---

### Task 1: 跑完 speech RAG baseline 的評分

**Files:**
- 產出（已存在或執行中）：
  - `eval/results/01-setup/baseline_run1/answers.jsonl`、`run.json`
  - `eval/results/01-setup/baseline_run1/ragas.jsonl`、`ragas_meta.json`、`ragas.json`、`ragas.md`
  - `eval/results/eval_cache.json`、`eval/results/groq_usage.json`

- [ ] **Step 1: 確認答案已產生。**
  - `answers.jsonl` 有 80 行，每行 5 個 contexts、答案不是空的。
  - `run.json` 的 `collection` 是 `acqpod_baseline`，`points` 是 4445，`sampling` 是 temperature 0、seed 42。
  - 都已在第 1 步確認過，這裡只再看一次。
- [ ] **Step 2: 等背景評分跑完**（指令：`.\eval\docker_eval.ps1 eval.acqpod.judge.score eval/results/01-setup/baseline_run1 --metrics all --batch-size 5`）。
  - exit 0：往下做。
  - exit 3：所有 key 今天的額度都不夠下一批。把印出的每把 key 用量交給使用者，等 UTC 午夜重置或使用者加 key，再用同一個指令續跑。
  - 其他錯誤：把訊息原文交給使用者。
- [ ] **Step 3: 確認完整。** `ragas.json` 裡四個指標的 `n` 加上失敗數要等於 70，`excluded` 是凍結的 10 題。有失敗時，列出 qid 和指標，並看 `ragas.jsonl` 裡該題的 `judge_replies` 找出原因。
- [ ] **Step 4: 記下用量。** 從 `ragas.jsonl` 的 `usage` 算出三組的每題平均 tokens（只算 `cached: false` 的），和每把 key 當天的用量。這些數字給 Task 2 的 README 和第 4 步的計畫用。

### Task 2: 移到第 2 步的目錄，寫結論並 commit

**Files:**
- Move: `eval/results/01-setup/baseline_run1/` → `eval/results/02-baseline/`
- Create: `eval/results/02-baseline/README.md`

- [ ] **Step 1: 移動資料夾。** 評分已完全結束（沒有程序還在寫入）後，把 `eval/results/01-setup/baseline_run1/` 整個移到 `eval/results/02-baseline/`。這個資料夾還沒被 git 追蹤，直接移動即可。
- [ ] **Step 2: 在新位置重寫摘要。** 執行 `.\eval\docker_eval.ps1 eval.acqpod.judge.score eval/results/02-baseline --metrics all --batch-size 5`。
  - 預期：`this run used 0 tokens in 0 requests`、`tokens spent this run per group: none (all cached)`，exit 0。
  - `ragas.md` 的標題變成 `02-baseline`，四個平均值和 Task 1 一樣。
  - 只要有任何 tokens 被用掉，就代表快取沒命中，停下來查原因。
- [ ] **Step 3: 寫 `eval/results/02-baseline/README.md`**（給之後讀報告的人）：
  - 設定：逐字稿來源、collection 和 chunk 數、檢索方式和 top-k、LLM 和取樣、judge、RAGAS 版本、Answer Correctness 的權重和 embedding。
  - 結果：四個指標的平均值和 n、失敗清單、排除名單和理由（引用 `eval/acqpod/frozen/excluded.json`）。
  - 用量：三組的每題平均 tokens、總 tokens、用了幾把 key。
  - 已知限制（spec 5.2、5.4）：
    - judge 沒有驗證、沒做穩定性檢查（temperature 0 在 Groq 上仍可能不完全一樣）
    - 沒有保留測試集
    - 索引只有 27 集，Context Recall 可能偏高
    - 評估時的取樣固定，和產品的預設取樣不同
- [ ] **Step 4: Commit。**
  - `git add eval/results/02-baseline eval/results/eval_cache.json eval/results/groq_usage.json`
  - 訊息 `feat(eval): step 2 speech RAG baseline scored with RAGAS`
  - 回報使用者：四個平均值、用量。這一步結束後，下一個是第 3 步的計畫。

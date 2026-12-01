# 25: baseline 跑 3 次、檢查檢索穩定、打 3 個評分包

**What to build:** 在 `acqpod_baseline` 上用固定取樣跑 3 次 RAG 評估並各自計分，確認檢索在 3 次之間完全一致，再為 3 次的答案各打一個盲評包供使用者評分。

Source plan: Task 13 Step 3–5

**Blocked by:** 09, 14, 21, 24

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不重複跑 3 次；baseline 改成分批跑一次 RAGAS

- [ ] 跑之前確認沒有 ASR 在跑、Ollama 開著
- [ ] run1–run3 各有 answers、run.json、retrieval 三件
- [ ] `retrieval_differences` 為空；不為空就停下查原因並回報，不繼續
- [ ] 產生 qg-run1-01、qg-run2-01、qg-run3-01
- [ ] commit 結果

# 27: baseline 摘要和 1a–1c 結論 README（1c 完成）

**What to build:** run1 的檢索結果合併 run1 的判定，產出排除名單以外題目的 hit@1/3/5、MRR、答案正確率（標明 n）。`01-setup/README.md` 寫出 1a–1c 的結論：turbo 上線與 baseline 轉錄耗時、證據標註與命中門檻、judge 驗證結果、不穩定題數與評分次數、排除名單與理由、已知限制（沒有保留測試集、索引只有 27 集所以 hit@k 偏高、judge 一致率是對資料集標籤）。

Source plan: Task 13 Step 10–13

**Blocked by:** 26

**Status:** **待改寫**（spec RAGAS 修訂，2026-11-28）：摘要改成四個 RAGAS 指標

- [ ] run1/summary.json、summary.md
- [ ] eval/results/01-setup/README.md
- [ ] `DTEST tests/` 全部通過
- [ ] commit `feat(eval): question quality gate, freeze the exclusion list before model selection`
- [ ] 停下來回報，等使用者確認 1d 候選名單

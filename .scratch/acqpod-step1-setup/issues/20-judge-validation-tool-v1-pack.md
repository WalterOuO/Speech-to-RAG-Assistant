# 20: Judge 驗證程式和 v1 評分包

**What to build:** 用資料集裡 GPT-4 的 160 個答案（with / without transcript 各 80）驗證 judge：產生一個 160 筆、不用快取的評分包放進 judge 資料夾；讀回後和資料集標籤比對，PARTIAL 標籤的 8 筆不計入門檻但另外列出，並列出所有不一致項目和理由、with/without 分組數字。

Source plan: Task 11 Step 1–3

**Blocked by:** 01, 17, 19

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不做 judge 驗證

- [ ] `test_validation_items_cover_both_sets`（160 筆、key 不重複）通過
- [ ] `test_score_validation_excludes_partial_from_thresholds` 通過
- [ ] `validate pack --prompt v1` 和 `validate score --pack <id>` CLI
- [ ] 已產生 `judge-validation-v1-01` 包
- [ ] `DTEST tests/` 全部通過；commit

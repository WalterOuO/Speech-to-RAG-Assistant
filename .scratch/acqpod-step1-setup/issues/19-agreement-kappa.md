# 19: 一致率和 kappa

**What to build:** 比較 judge 判定和標準標籤（只限 CORRECT/INCORRECT），算出整體一致率、Cohen's kappa（pe == 1 時：po == 1 → 1.0，否則 0.0）、CORRECT 類和 INCORRECT 類各自的一致率，並判斷是否過實驗前固定的門檻（overall ≥ 0.80、kappa ≥ 0.6、兩類各 ≥ 0.70）。

Source plan: Task 10 的 agreement.py

**Blocked by:** None (can start immediately)

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：不做 judge 驗證

- [ ] `test_agreement_and_kappa`、`test_agreement_constant_judge_has_zero_kappa` 通過
- [ ] `passes` 邊界值有測試
- [ ] `DTEST tests/` 全部通過；commit `feat(eval): blind judge packs, strict read-back, verdict cache, agreement metrics`（若 17、18 已各自 commit，訊息改成只描述本票）

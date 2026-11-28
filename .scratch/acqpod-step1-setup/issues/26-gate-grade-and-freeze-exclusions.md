# 26: 🧑 人工關卡：3 次評分、讀回、確認並凍結排除名單

**What to build:** 使用者為 3 個包各開一個全新 session 評分；讀回後產出不穩定題目、排除提案和評分次數建議。使用者確認（可刪減或補理由）排除提案後凍結成 `frozen/excluded_questions.json`，並把 `judge_votes` 寫進 config。之後不再改排除名單。

Source plan: Task 13 Step 6–9

**Blocked by:** 25

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：排除名單改由 12 題旗標確認後凍結

- [ ] 告知使用者評分方式後停下
- [ ] `collect` 產出 unstable.json、exclusion_proposal.json，README 寫 votes 建議；有缺漏就補評
- [ ] 停下等使用者確認提案
- [ ] `freeze` 完成；config.json 有 `judge_votes`
- [ ] commit

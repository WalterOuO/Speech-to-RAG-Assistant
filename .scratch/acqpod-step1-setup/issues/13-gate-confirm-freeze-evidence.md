# 13: 🧑 人工關卡：使用者確認證據並凍結

**What to build:** 使用者對照審查檔逐題確認或修改證據、群組、flags，並把 confirmed 設為 true；之後凍結成 `frozen/evidence.jsonl` 和 flagged 清單，審查檔重新 render 以和凍結版一致。

Source plan: Task 7 Step 8–10

**Blocked by:** 12

**Status:** **廢除**（spec RAGAS 修訂，2026-11-28）：改成 spec 5.3 的題目篩選關卡，見新計畫

- [ ] 告知使用者審查方式後停下，使用者改完前不往下做
- [ ] 跑 freeze；有 EvidenceError 時把訊息原文交給使用者，不自行修改使用者確認過的內容
- [ ] 成功後重跑 render
- [ ] commit `feat(eval): freeze user-confirmed evidence labels`

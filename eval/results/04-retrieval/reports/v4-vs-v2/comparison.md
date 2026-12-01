# 第 4 步採用規則（不要求顯著）：v2 → v4

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0238 | [-0.1095, +0.0619] | 0.1714 | 70 | same | - |
| context_precision | +0.0697 | [-0.0129, +0.1508] | 0.1637 | 70 | same | - |
| answer_correctness | +0.0195 | [-0.0513, +0.0924] | 0.1436 | 70 | same | - |
| faithfulness | +0.0276 | [-0.0525, +0.1089] | 0.1614 | 65 | same | q09, q25, q34, q49, q75 |

- context_recall: most improved q53, q25, q02, q52, q22; most worsened q10, q11, q45, q60, q67
- context_precision: most improved q25, q79, q73, q40, q34; most worsened q60, q31, q11, q80, q51
- answer_correctness: most improved q67, q25, q77, q50, q29; most worsened q75, q60, q79, q49, q11
- faithfulness: most improved q50, q08, q05, q30, q53; most worsened q67, q79, q51, q03, q11

**Decision: adopt** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

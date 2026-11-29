# 第 4 步採用規則（不要求顯著）：v1 → v2

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | +0.0857 | [+0.0071, +0.1643] | 0.1571 | 70 | better | - |
| context_precision | +0.0292 | [-0.0494, +0.1102] | 0.1596 | 70 | same | - |
| answer_correctness | +0.0276 | [-0.0391, +0.0975] | 0.1366 | 70 | same | - |
| faithfulness | +0.0001 | [-0.0861, +0.0855] | 0.1716 | 66 | same | q09, q25, q34, q49 |

- context_recall: most improved q71, q60, q48, q46, q43; most worsened q02, q13
- context_precision: most improved q71, q28, q11, q16, q18; most worsened q73, q40, q75, q02, q52
- answer_correctness: most improved q43, q14, q01, q28, q49; most worsened q67, q50, q29, q34, q19
- faithfulness: most improved q67, q43, q28, q14, q01; most worsened q31, q50, q30, q71, q53

**Decision: adopt** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

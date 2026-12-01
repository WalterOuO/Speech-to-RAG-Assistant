# 第 4 步採用規則（不要求顯著）：v3 → v2

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | +0.1167 | [+0.0190, +0.2167] | 0.1976 | 70 | better | - |
| context_precision | +0.0156 | [-0.0780, +0.1105] | 0.1885 | 70 | same | - |
| answer_correctness | +0.0432 | [-0.0317, +0.1213] | 0.1530 | 70 | same | - |
| faithfulness | +0.0583 | [-0.0450, +0.1627] | 0.2077 | 63 | same | q09, q16, q25, q34, q49, q60, q68 |

- context_recall: most improved q67, q60, q49, q48, q45; most worsened q02, q25, q22, q52, q24
- context_precision: most improved q60, q31, q28, q16, q11; most worsened q25, q45, q34, q40, q73
- answer_correctness: most improved q16, q43, q28, q60, q31; most worsened q67, q25, q29, q23, q30
- faithfulness: most improved q67, q58, q51, q43, q28; most worsened q05, q31, q50, q30, q53

**Decision: adopt** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

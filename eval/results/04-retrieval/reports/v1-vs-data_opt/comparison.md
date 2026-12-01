# 第 4 步採用規則（不要求顯著）：02-baseline → v1

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0190 | [-0.1262, +0.0857] | 0.2119 | 70 | same | - |
| context_precision | +0.0457 | [-0.0477, +0.1371] | 0.1849 | 70 | same | - |
| answer_correctness | -0.0083 | [-0.0916, +0.0729] | 0.1645 | 70 | same | - |
| faithfulness | -0.0105 | [-0.0962, +0.0750] | 0.1711 | 65 | same | q25, q28, q40, q49, q80 |

- context_recall: most improved q80, q79, q45, q40, q34; most worsened q01, q25, q43, q51, q53
- context_precision: most improved q40, q59, q75, q60, q27; most worsened q01, q25, q71, q55, q16
- answer_correctness: most improved q06, q80, q40, q79, q19; most worsened q77, q25, q53, q71, q27
- faithfulness: most improved q71, q34, q06, q33, q29; most worsened q08, q09, q14, q70, q01

**Decision: adopt** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

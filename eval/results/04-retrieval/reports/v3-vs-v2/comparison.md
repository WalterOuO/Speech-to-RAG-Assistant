# 第 4 步採用規則（不要求顯著）：v2 → v3

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.1167 | [-0.2167, -0.0190] | 0.1976 | 70 | worse | - |
| context_precision | -0.0156 | [-0.1105, +0.0780] | 0.1885 | 70 | same | - |
| answer_correctness | -0.0432 | [-0.1213, +0.0317] | 0.1530 | 70 | same | - |
| faithfulness | -0.0583 | [-0.1627, +0.0450] | 0.2077 | 63 | same | q09, q16, q25, q34, q49, q60, q68 |

- context_recall: most improved q25, q02, q52, q22, q24; most worsened q08, q16, q28, q31, q34
- context_precision: most improved q25, q45, q34, q40, q73; most worsened q16, q28, q31, q60, q11
- answer_correctness: most improved q67, q25, q29, q23, q30; most worsened q16, q43, q28, q60, q31
- faithfulness: most improved q50, q31, q05, q30, q53; most worsened q03, q11, q28, q43, q51

**Decision: keep** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

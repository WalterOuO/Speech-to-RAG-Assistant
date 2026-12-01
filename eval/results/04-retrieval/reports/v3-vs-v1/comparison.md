# 第 4 步採用規則（不要求顯著）：v1 → v3

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0310 | [-0.1286, +0.0643] | 0.1929 | 70 | same | - |
| context_precision | +0.0136 | [-0.0592, +0.0896] | 0.1488 | 70 | same | - |
| answer_correctness | -0.0156 | [-0.0940, +0.0603] | 0.1544 | 70 | same | - |
| faithfulness | -0.0487 | [-0.1454, +0.0459] | 0.1913 | 65 | same | q16, q25, q49, q60, q68 |

- context_recall: most improved q71, q46, q25, q01, q52; most worsened q08, q16, q31, q34, q45
- context_precision: most improved q71, q25, q77, q55, q18; most worsened q60, q02, q27, q31, q53
- answer_correctness: most improved q14, q25, q01, q30, q52; most worsened q16, q60, q50, q19, q31
- faithfulness: most improved q14, q09, q05, q01, q47; most worsened q03, q11, q19, q51, q58

**Decision: keep** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

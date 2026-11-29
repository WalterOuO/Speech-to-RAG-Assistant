# 第 4 步採用規則（不要求顯著）：v1 → v4

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | +0.0619 | [-0.0357, +0.1643] | 0.2000 | 70 | same | - |
| context_precision | +0.0989 | [+0.0184, +0.1830] | 0.1646 | 70 | better | - |
| answer_correctness | +0.0471 | [-0.0293, +0.1241] | 0.1534 | 70 | same | - |
| faithfulness | +0.0418 | [-0.0493, +0.1343] | 0.1836 | 67 | same | q25, q49, q75 |

- context_recall: most improved q71, q53, q48, q46, q43; most worsened q10, q45, q67, q75, q11
- context_precision: most improved q71, q28, q25, q43, q77; most worsened q60, q02, q10, q03, q67
- answer_correctness: most improved q43, q14, q25, q77, q01; most worsened q75, q60, q79, q23, q45
- faithfulness: most improved q43, q28, q14, q09, q08; most worsened q31, q71, q79, q51, q03

**Decision: adopt** (step 4 rule: CR or CP mean up, the other down <= 0.025, AC not significantly worse; no significance required; rules fixed before the experiment)

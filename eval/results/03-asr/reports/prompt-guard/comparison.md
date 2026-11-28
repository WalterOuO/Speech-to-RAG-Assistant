# 第 3 步 RAG 護欄：02-baseline → prompt

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0107 | [-0.0894, +0.0679] | 0.1572 | 70 | same | - |
| context_precision | -0.0175 | [-0.0910, +0.0555] | 0.1465 | 70 | same | - |
| answer_correctness | +0.0206 | [-0.0507, +0.0920] | 0.1428 | 70 | same | - |
| faithfulness | -0.0034 | [-0.0910, +0.0841] | 0.1752 | 67 | same | q28, q40, q80 |

- context_recall: most improved q40, q34, q06, q41, q13; most worsened q01, q03, q43, q51, q14
- context_precision: most improved q75, q20, q66, q65, q59; most worsened q01, q03, q68, q78, q46
- answer_correctness: most improved q06, q40, q49, q41, q32; most worsened q16, q53, q27, q01, q14
- faithfulness: most improved q71, q49, q06, q05, q41; most worsened q08, q14, q70, q79, q38

**Decision: adopt** (step 3 RAG guard; rules fixed before the experiment)

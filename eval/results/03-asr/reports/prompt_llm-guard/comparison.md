# 第 3 步 RAG 護欄：02-baseline → prompt_llm

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0500 | [-0.1429, +0.0357] | 0.1786 | 70 | same | - |
| context_precision | -0.0539 | [-0.1341, +0.0275] | 0.1616 | 70 | same | - |
| answer_correctness | -0.0158 | [-0.1028, +0.0699] | 0.1726 | 70 | same | - |
| faithfulness | +0.0484 | [-0.0443, +0.1457] | 0.1900 | 66 | same | q08, q28, q40, q80 |

- context_recall: most improved q40, q34, q06, q41; most worsened q01, q08, q14, q23, q31
- context_precision: most improved q34, q33, q20, q44, q66; most worsened q01, q73, q68, q29, q02
- answer_correctness: most improved q43, q06, q40, q41, q49; most worsened q67, q16, q08, q53, q27
- faithfulness: most improved q77, q67, q49, q43, q06; most worsened q31, q70, q79, q23, q09

**Decision: adopt** (step 3 RAG guard; rules fixed before the experiment)

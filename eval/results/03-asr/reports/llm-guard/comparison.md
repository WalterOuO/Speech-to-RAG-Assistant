# 第 3 步 RAG 護欄：02-baseline → llm

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0071 | [-0.0214, +0.0000] | 0.0214 | 70 | same | - |
| context_precision | -0.0049 | [-0.0639, +0.0539] | 0.1178 | 70 | same | - |
| answer_correctness | -0.0270 | [-0.0720, +0.0111] | 0.0831 | 70 | same | - |
| faithfulness | +0.0340 | [-0.0306, +0.1043] | 0.1348 | 66 | same | q28, q40, q68, q80 |

- context_recall: most improved -; most worsened q41
- context_precision: most improved q60, q44, q65, q45, q31; most worsened q73, q78, q55, q05, q16
- answer_correctness: most improved q52, q60, q09, q14, q30; most worsened q50, q42, q53, q71, q23
- faithfulness: most improved q77, q41, q05, q10, q47; most worsened q08, q02, q32, q09, q19

**Decision: adopt** (step 3 RAG guard; rules fixed before the experiment)

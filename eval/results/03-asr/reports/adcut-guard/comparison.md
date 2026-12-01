# 第 3 步 RAG 護欄：02-baseline → adcut

| metric | mean diff (new − old) | 95% CI | CI width | n | verdict | dropped |
|---|---|---|---|---|---|---|
| context_recall | -0.0333 | [-0.1071, +0.0381] | 0.1452 | 70 | same | - |
| context_precision | +0.0085 | [-0.0684, +0.0853] | 0.1537 | 70 | same | - |
| answer_correctness | -0.0257 | [-0.0851, +0.0309] | 0.1160 | 70 | same | - |
| faithfulness | -0.0007 | [-0.1035, +0.1035] | 0.2070 | 66 | same | q28, q40, q75, q80 |

- context_recall: most improved q45, q34, q22, q13; most worsened q18, q43, q73, q11, q32
- context_precision: most improved q11, q38, q20, q45, q44; most worsened q18, q32, q35, q71, q46
- answer_correctness: most improved q49, q47, q52, q60, q34; most worsened q53, q75, q23, q14, q18
- faithfulness: most improved q71, q49, q41, q34, q05; most worsened q14, q18, q21, q31, q42

**Decision: adopt** (step 3 RAG guard; rules fixed before the experiment)

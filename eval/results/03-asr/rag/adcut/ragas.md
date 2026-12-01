# RAGAS scores: adcut

Judge: {'model': 'openai/gpt-oss-120b', 'ragas_version': '0.4.4', 'temperature': 0.0, 'reasoning_effort': 'low'}  
Embedding: BAAI/bge-small-en-v1.5, Answer Correctness weights [0.75, 0.25]  
Scored at: 2026-11-29T03:24:09.083265+00:00

| metric | mean | n |
|---|---|---|
| context_precision | 0.6542 | 70 |
| context_recall | 0.7833 | 70 |
| faithfulness | 0.7963 | 67 |
| answer_correctness | 0.5647 | 70 |

Excluded questions (10): q12, q15, q37, q54, q57, q61, q62, q63, q69, q72
Empty generated answers, not judged (0): none
Failed scores (3): q40 faithfulness, q75 faithfulness, q80 faithfulness

# RAGAS scores: v2

Judge: {'model': 'openai/gpt-oss-120b', 'ragas_version': '0.4.4', 'temperature': 0.0, 'reasoning_effort': 'low'}  
Embedding: BAAI/bge-small-en-v1.5, Answer Correctness weights [0.75, 0.25]  
Scored at: 2026-11-29T11:41:26.309979+00:00

| metric | mean | n |
|---|---|---|
| context_precision | 0.7206 | 70 |
| context_recall | 0.8833 | 70 |
| faithfulness | 0.8168 | 67 |
| answer_correctness | 0.6097 | 70 |

Excluded questions (10): q12, q15, q37, q54, q57, q61, q62, q63, q69, q72
Empty generated answers, not judged (0): none
Failed scores (3): q09 faithfulness, q25 faithfulness, q34 faithfulness

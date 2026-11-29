# RAGAS scores: v3

Judge: {'model': 'openai/gpt-oss-120b', 'ragas_version': '0.4.4', 'temperature': 0.0, 'reasoning_effort': 'low'}  
Embedding: BAAI/bge-small-en-v1.5, Answer Correctness weights [0.75, 0.25]  
Scored at: 2026-11-29T12:11:55.777729+00:00

| metric | mean | n |
|---|---|---|
| context_precision | 0.7050 | 70 |
| context_recall | 0.7667 | 70 |
| faithfulness | 0.7508 | 66 |
| answer_correctness | 0.5665 | 70 |

Excluded questions (10): q12, q15, q37, q54, q57, q61, q62, q63, q69, q72
Empty generated answers, not judged (0): none
Failed scores (4): q16 faithfulness, q49 faithfulness, q60 faithfulness, q68 faithfulness

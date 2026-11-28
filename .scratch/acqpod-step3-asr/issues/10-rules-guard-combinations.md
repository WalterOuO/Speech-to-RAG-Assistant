# 10: 規則 1、RAG 護欄、組合

**What to build:**
- 對四個變體跑規則 1。
- 通過規則 1 的變體：建 collection、跑 RAG、用 RAGAS 評分，再用 `compare --rule asr` 和第 2 步的 baseline 比較。
- 有兩個以上通過時做組合（前處理加後處理），並重新過規則 1、2。

Source plan: Task 10

**Blocked by:** 06, 07, 08, 09；**第 2 步 baseline 完成**（需要 `eval/results/02-baseline/`，而且評分器一次只能跑一個）

**Status:** ready-for-agent

- [ ] `reports/<variant>.md`；通過者的 `rag/<variant>/` 和 `reports/<variant>-guard/`
- [ ] commit

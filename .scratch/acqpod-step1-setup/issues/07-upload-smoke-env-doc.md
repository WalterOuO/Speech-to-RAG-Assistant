# 07: 完整上傳流程 smoke test 和環境文件更新（1a 完成）

**What to build:** 在重建好的 stack 上，使用者上傳音檔、等到 completed、提問得到正確回答、重複上傳被擋下；上傳靜音檔也是 completed 且 collection 的 point 數不變。環境參考文件反映新的 GPU worker、worktree 要加 `-p rag-demo`、已知的顯存共用限制。

Source plan: Task 4 Step 7–10

**Blocked by:** 05, 06

**Status:** ready-for-agent

- [ ] 照 `docs/environment-reference.md` 第 3 節（改用 `-p rag-demo`）：回答含 `1937`；重複上傳回 `Audio already uploaded and indexed.`
- [ ] 若 Ollama 因顯存不足失敗，restart worker 後再問，並記進文件
- [ ] 靜音檔上傳：completed、point 數沒增加
- [ ] 環境文件的「GPU in Docker」「Full stack」、測試數、Last verified 已更新
- [ ] commit `feat(worker): run turbo ASR on the GPU, one task at a time; smoke-tested`

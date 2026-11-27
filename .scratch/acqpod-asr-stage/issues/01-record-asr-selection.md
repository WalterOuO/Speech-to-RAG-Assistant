# 01: 第 0 步收尾：記錄 ASR 選型並 commit 既有改動

**What to build:** 第 0 步的 ASR 選型結論（採用 whisper-large-v3-turbo）以結果目錄的 README 形式留存，內容與 spec 第 6 節「第 0 步」一致；同時把目前已完成但未 commit 的文件與程式改動（環境參考文件改名、評估 spec、統計說明、計畫、speech task 改動）一起 commit。這也建立 `eval/results/<stage>/` 的目錄慣例。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 1）

**Blocked by:** None (can start immediately)

**Status:** done

- [x] 第 0 步結果 README 存在，內容從 spec 原樣複製，不含其他模型的執行細節
- [x] 全部既有測試在 Docker 中通過（35 passed）
- [x] 計畫列出的路徑已 commit；使用者工具檔（`.agents/` 等）仍未追蹤

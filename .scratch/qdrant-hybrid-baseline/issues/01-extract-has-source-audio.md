# 01: 將「音檔是否已建索引」檢查抽成 has_source_audio()

**What to build:** 上傳音檔時的重複檢查不再由 speech service 直接呼叫 Chroma 專屬的 `get(where=...)`，而是呼叫向量庫模組提供的 `has_source_audio(filename) -> bool`。本 ticket 仍以 Chroma 實作該 helper，對使用者而言行為完全不變（已上傳過的音檔回 "Audio already uploaded and indexed."，新音檔照常派送 Celery 任務）。目的是讓之後換成 Qdrant 時只需改 helper 內部。

Source spec: `docs/superpowers/specs/2026-11-27-qdrant-hybrid-baseline-design.md`

**Blocked by:** None (can start immediately)

**Status:** done

- [x] 向量庫模組對外提供 `has_source_audio(filename) -> bool`，以 Chroma 實作
- [x] speech service 的重複檢查只透過 `has_source_audio()`，不再直接存取 vector store
- [x] 測試的 fake 向量庫模組提供 `has_source_audio`；speech 測試改為 patch 這個 helper（重複 / 新檔兩種情境）
- [x] 全部測試通過

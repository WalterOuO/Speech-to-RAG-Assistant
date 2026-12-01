# 03: 切段和寫入拆成 split_transcript 和 index_transcript

**What to build:** 逐字稿切段和寫入 vector store 變成兩個可 import 的函式，評估程式可以把任意逐字稿寫進指定 collection。chunk metadata 是 `{"source_audio": filename, "chunk_id": i}`（i 從 0 起）。空白逐字稿回傳 0 且不碰 vector store；上傳任務遇到沒有語音的音檔時標為 completed、不寫任何 chunk。這張還不換 ASR 引擎。

Source plan: Task 2 的 split/index 與 process_audio_task 部分；Review Focus 3（單元測試部分）

**Blocked by:** 02

**Status:** done

另外先抽出 `transcribe(audio_path)`（仍是 Whisper），task 測試改 patch 它，04 只需換掉 `transcribe` 的內部。

- [x] `split_transcript` 用設定的 CHUNK_SIZE / CHUNK_OVERLAP，chunk_id 連續編號
- [x] `index_transcript` 寫入指定 collection 並回傳 chunk 數；`""`、`"   \n"` 回 0 且不呼叫 vector store
- [x] `process_audio_task` 改成呼叫 `index_transcript`；成功、靜音、失敗（`failed: <msg>` 並重新拋出）三種情況有測試
- [x] `DTEST tests/` 全部通過（66 passed）
- [x] commit

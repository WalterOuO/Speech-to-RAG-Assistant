# 09: 建 acqpod_baseline collection

**What to build:** 一個 CLI 把一個資料夾的 27 集逐字稿寫進指定 collection，並記錄每集 chunk 數和切段/embedding 設定。缺任何一集時一次列出所有缺的集數；collection 已有資料又沒給 `--recreate` 時拒絕。用它建出 `acqpod_baseline`。

Source plan: Task 5 的 build_index、Step 6–7

**Blocked by:** 03, 08

**Status:** done

2026-11-28：`acqpod_baseline` 共 4445 個 chunk（CHUNK_SIZE 1000、OVERLAP 20），每集 68 個以上；Qdrant exact count = 4445。

- [x] `test_load_transcripts_lists_every_missing_episode` 通過
- [x] `prepare_collection`：非空且無 recreate → ValueError；recreate → 刪除；不存在或空 → 接受，各有測試
- [x] `index_acqpod_baseline.json` 的 27 集 chunk 數都 > 0
- [x] Qdrant 查到的 point 數等於總 chunk 數
- [x] `DTEST tests/` 全部通過（99 passed）
- [x] commit

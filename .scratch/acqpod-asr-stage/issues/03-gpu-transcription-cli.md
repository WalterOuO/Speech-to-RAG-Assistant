# 03: GPU 轉錄 CLI（baseline / prompt / hotwords 變體）

**What to build:** 一支在 `rag-demo-worker` 一次性 GPU 容器內執行的轉錄 CLI，用固定的 turbo 設定轉錄指定集數，輸出每集文字與 timing（音長、ASR 秒數、RTFx、峰值 VRAM）。prompt / hotwords 變體使用由 metadata 與「4 集以外」逐字稿建立的 glossary，glossary 建構時若收到評估集數的逐字稿會直接拒絕（防止偷看答案）。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 3）

**Blocked by:** 02

**Status:** done

- [x] glossary 與 prompt 的測試通過，評估集數作為來源時丟 ValueError
- [x] smoke 片段轉錄結果含 `1937` 與 `Paris`，RTFx > 20
- [x] 模型載入時間不計入 ASR 秒數
- [x] commit

Notes（與計畫的差異）:
- glossary 依「其他集數逐字稿中的出現次數」由多到少排序（計畫寫「排序」）。prompt 只取前 60 個詞，照字母排序的話只會留下 A 開頭的詞，沒有意義。
- 句中大寫次數沒有超過小寫次數的字（例如 It、Its）不算專有名詞；標題裡的虛詞（The、of…）也排除。
- 部分集數的 `blog_title` 其實是爬蟲留下的 "Related Episodes"（bitcoin、spacex 也是），這種情況 prompt 改用 `post_title`。
- 音檔原本是大寫開頭（Qualcomm.mp3），找檔案時不分大小寫；之後 4 個檔都改成小寫（`<file_name>.mp3`），改成直接用檔名。
- 新增 `.gitattributes`，讓 `*.sh` 固定用 LF。
- Smoke 結果：baseline 的 rtfx 是 42.0，文字含 1937 和 Paris；prompt / hotwords 兩個變體也都跑得起來。

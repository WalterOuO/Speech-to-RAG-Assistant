# 02: ASR 計分模組（正規化、WER 加固定排除區段、專有名詞、關鍵詞召回率）

**What to build:** 給定參考逐字稿與 ASR 轉錄稿，可以算出：沿用既有正規化規則的字詞序列、「連續 ≥ 30 字對不上」的排除區段、扣除凍結排除區段後的 WER（S/D/I 分開）、專有名詞的 unique 與 occurrence 召回率、答案關鍵詞是否以連續片語出現。另外提供讀取 QA 檔（Mac Roman）並篩出 ASR 子集 4 集 20 題的功能。

Source plan: `docs/superpowers/plans/2026-11-28-acqpod-asr-stage.md`（Task 2，含 Review Focus 1、2）

**Blocked by:** 01

**Status:** done

- [x] 彎撇號（U+2018/U+2019）與直撇號正規化結果相同
- [x] 句中的講者標籤被移除，下一個字視為句首
- [x] 凍結的排除區段可套用到不同的轉錄稿
- [x] 專有名詞計數略過句首、I 系列字、排除區段
- [x] 用真實 QA 檔驗證題數為 qualcomm 6、spacex 5、enron 5、bitcoin 4
- [x] 計畫中的所有測試在 Docker 中通過，並 commit

Note: 沒有建立 `tests/eval/__init__.py`（計畫原列）：有它的話 pytest 會把 `tests/eval` 匯入成名為 `eval` 的套件，遮蔽真正的 `eval` 套件。

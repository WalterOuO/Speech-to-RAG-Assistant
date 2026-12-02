# 面試簡報產生器

用 python-pptx 從原始簡報 `C:\Users\User\rag-demo\docs\phison_interview.pptx` 產生 `phison_interview_v2.pptx`（兩個簡報檔都在主 checkout 的 `docs/`，不在 git 裡）。

## 檔案

| 檔案 | 用途 |
|---|---|
| `build.py` | 只用前 404 行：共用工具函式（標題、文字、表格、卡片、分隔頁、長條圖、統一樣式 `restyle`）和資料載入。後面是舊版（retrieval_opt = V2）的投影片，已不使用 |
| `slides3.py` | 第 2 頁「個人專案」第一點、專案段落（第 3–35 頁，第 12–13 頁是 RAG 元件選型和架構設計的考量）和 Thank You（第 74 頁）之後的 14 頁補充（第 75–88 頁：VAD 切段、VAD 方法比較、系統實測、RAGAS 四個指標各一頁、陳述拆分的變動，再接原本的 6 頁） |
| `assemble3.py` | 重做分隔頁、統一其他頁的樣式和白底、排定頁序、存檔 |
| `build3.py` | 組合好的產生器：`build.py` 前 404 行 + `slides3.py` + `assemble3.py` |
| `grid.py` | 把渲染出的頁面圖片拼成縮圖總表 |
| `survey.py` | 列出每頁的元件、字型和文字，用來檢查 |

## 建置

改了 `slides3.py`、`assemble3.py` 或 `build.py` 前 404 行之後，先重新組合 `build3.py`：

```bash
head -n 404 build.py > build3.py && cat slides3.py assemble3.py >> build3.py
```

在 Docker 映像 `deck-tools`（python:3.11-slim + python-pptx、LibreOffice、poppler、Noto CJK 字型）裡執行。工作資料夾掛在 `/w`，repo 掛在 `/repo`（讀取評分結果）。先把原始簡報複製成工作資料夾裡的 `original.pptx`：

```bash
W="<工作資料夾，Windows 路徑>"
cp "C:/Users/User/rag-demo/docs/phison_interview.pptx" "$W/original.pptx"
MSYS_NO_PATHCONV=1 docker run --rm -v "$W:/w" \
  -v "C:/Users/User/rag-demo/.claude/worktrees/speech-rag-start-plan:/repo:ro" -w /w deck-tools \
  bash -c "python build3.py original.pptx out3.pptx /repo && soffice --headless --convert-to pdf out3.pptx"
```

- 結構驗證用 pptx skill 的 `scripts/office/validate.py out3.pptx --original original.pptx`，要顯示 All validations PASSED。
- 看圖：`pdftoppm -r 45 -jpeg out3.pdf r/p && python grid.py r p g 12 3`。
- 確認無誤後，把 `out3.pptx` 複製成 `C:\Users\User\rag-demo\docs\phison_interview_v2.pptx`。
- 在 Git Bash 下，`-v` 要寫 Windows 路徑（`C:/Users/...`）並加 `MSYS_NO_PATHCONV=1`；用 `$PWD` 會變成 `/c/...` 而失敗。
- 輸出檔（`original.pptx`、`out3.pptx`、PDF、圖片）不要放進這個資料夾，以免進 git。

## v4：在使用者手改的 v3 上修改

`docs/phison_interview_v3.pptx` 有使用者手動的修改，不能再從原始簡報重建。改用 `v3_head.py`、build3.py 的版面函式、`v3_edit.py` 組成 `build_v4.py`，直接修改 v3：第 13 頁換成 4 頁「系統架構設計」、重寫第 15 頁的 RAGAS 指標表、刪掉第 16 頁。

```bash
cat v3_head.py > build_v4.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v4.py
cat v3_edit.py >> build_v4.py
# 在 deck-tools 裡：python build_v4.py v3.pptx v4.pptx，輸出複製成 docs/phison_interview_v4.pptx
```

## v5：在 v4 上處理審閱意見

`v4_edit.py` 接在同一份表頭和版面函式後面，組成 `build_v5.py`，輸入 v4、輸出 v5（`docs/phison_interview_v5.pptx`）。內容：data_opt 全面改稱 ASR_opt、第 9 頁資料集概況、規則 1 加 baseline、新增拒答頁、分數頁（含交叉驗證 3 組）與成對比較頁、交叉驗證移到評估指標後、ASR_opt 與 retrieval_opt 結論頁重做、2×2 驗證和上傳期間提問的實測移到補充頁。開頭的 `expect` 檢查 v4 的頁碼和標題，對不上就停下。

```bash
cat v3_head.py > build_v5.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v5.py
cat v4_edit.py >> build_v5.py
# 在 deck-tools 裡：python build_v4.py v3.pptx v4.pptx && python build_v5.py v4.pptx v5.pptx
```

## v6：在使用者手改的 v5 上加一頁

使用者手改過 `docs/phison_interview_v5.pptx`，所以 v6 直接修改它，不從 v4 重建。`v5_edit.py` 在第 41 頁（initial prompt）後面新增補充頁「BM25 稀疏向量：TF 和 IDF 怎麼算」：先寫公式，再說明 TF 和 IDF 怎麼算，最後是 FastEmbed 產生向量的流程。開頭的 `expect` 會檢查第 17、41、42 頁的標題。

```bash
cat v3_head.py > build_v6.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v6.py
cat v5_edit.py >> build_v6.py
# 在 deck-tools 裡：python build_v6.py v5.pptx v6.pptx，輸出複製成 docs/phison_interview_v6.pptx
```

## v7：使用者手改的 v6，設計頁串成五步、上限移到部署

使用者在 v6 把 ASR 選型和 RAG 元件選型移到系統架構設計中間。`v6_edit.py`：
- 第 6–11 頁改成「系統架構設計 1–5」，標題上方加五步進度條（需求、硬體預算、選模型、實測配置、同步／非同步）；ASR 選型兩頁是 3a、3b。
- 刪掉 v6 第 9 頁（RAG 元件選型）：評分 LLM 的理由移到「評估指標 2：RAGAS」的 judge 框，其他模型的理由移到「系統架構設計 4」的講者備註。
- 第 6 頁拿掉「輸入最大多少」；第 11 頁的「每集摘要」換成 Qdrant（摘要要等 V4 選定才有）。
- 實測配置頁的 embedding 和 BM25 分成兩列，填 2026-12-01 的實測值。
- v6 第 12 頁改名「部署：輸入與記憶體上限」，移到「結論」之後、QA Time 之前。
- 第 5 頁的測試數 294 改成 309（2026-12-01 在 Docker 裡實跑全部通過）。

開頭的 `expect` 檢查 v6 第 5–13、17、36、37 頁的標題，最後再檢查輸出的頁序。

```bash
cat v3_head.py > build_v7.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v7.py
cat v6_edit.py >> build_v7.py
# 在 deck-tools 裡：python build_v7.py v6.pptx v7.pptx，輸出複製成 docs/phison_interview_v7.pptx
```

## v8：使用者手改的 v7，處理審閱意見

使用者手改過 `docs/phison_interview_v7.pptx`（2026-12-02），`v7_edit.py` 直接修改它：
- 第 9 頁刪掉下方兩個框；表格改成「元件、模型、選型理由（表現／硬體）、實測高峰、放哪裡、放哪的理由」六欄，刪掉「隨輸入成長？」欄（turbo 的 RAM 會隨時長成長，改在實測高峰格用紅字標出）；「GPU 加總放不下」移到補充頁「系統實測：上傳期間提問的延遲」（第 43 頁），和「為什麼沒有 OOM」並排。
- 第 10 頁上傳（非同步）和提問（同步）左右對調，並移到第 6 頁後面，讓 web 和 worker 先出場：五步改成需求、硬體預算、同步／非同步、選模型（4a、4b）、實測配置，進度條、標題、編號和文字裡的步驟引用跟著改。
- 第 11 頁拿掉「每集摘要」那行（移到第 28 頁），黃色說明加上 overlap 20 字元。
- 第 12 頁下方框改寫成混合檢索的 dense 和 sparse 兩半。
- 第 18 頁標題改成「優化階段」。
- 第 20 頁底部說明詞表怎麼建；「字數」改成「單字數」。
- 第 21 頁刪「專有名詞（次數）」欄，「占全部次數」改名「專有名詞答對比例」，表格放大。
- 第 22、23、24、26 頁拿掉 adcut；第 26 頁刪「交叉驗證」「成本」兩點，表格放大。
- 第 25 頁拿掉「1 題次待定」，改寫「34 題次，33 題次可判讀」。
- 第 27 頁四個數字換成「CR 沒滿分的 15 題 × 前 5 名中來自正確那一集的 chunk 數」表（2026-12-02 重算）。
- 第 28 頁「刷掉的點子」移到新補充頁「retrieval_opt 更多點子」（第 58 頁），空出的位置寫每集摘要的做法。
- 第 43 頁後新增兩頁補充頁「改進方向 1：提問為什麼慢，先從模型下手」「改進方向 2：系統設計，提問優先」（第 44、45 頁）。是設計，還沒實作和實測，省量是推估。
- 第 58 頁後新增五頁補充頁「換模型」（第 59–63 頁）：四條限制、RAM 只夠換一個、chunk 長度被 qwen 卡住、牽制關係、目前硬體只能二選一。是討論，還沒實測，和 findings 的「換模型的牽制關係」一節一致。

```bash
cat v3_head.py > build_v8.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v8.py
cat v7_edit.py >> build_v8.py
# 在 deck-tools 裡：python build_v8.py v7.pptx v8.pptx，輸出複製成 docs/phison_interview_v8.pptx
```

## v9：使用者手改的 v8（存成 v7），結論頁改三欄

使用者把手改過的 v8 存成 `docs/phison_interview_v7.pptx`（2026-12-02 07:35，157 頁）。`v8_edit.py` 只改第 36 頁「結論」：兩欄改成三欄「成果、心得、展望」，心得加上統計顯著的判準和記憶體配置順序，展望列五個方向；講者備註跟著重寫，保留使用者寫的標準差算式（修正平方和那行）。

```bash
cat v3_head.py > build_v9.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v9.py
cat v8_edit.py >> build_v9.py
# 在 deck-tools 裡：python build_v9.py v7.pptx v9.pptx，輸出複製成 docs/phison_interview_v9.pptx
```

## v10：使用者手改的 v9（2026-12-02 19:07），加 ASR 重測頁

`v9_edit.py` 直接修改使用者上傳的 v9：
- 第 54 頁「系統實測：上傳與提問的時間」的講者備註加上 ASR 速度：55 秒轉完 96 分鐘，約每分鐘音檔 0.57 秒（約 105 倍速），並說明只有 ASR 大致和長度成正比，短音檔不能用它換算總時間。
- 第 38 頁「評分總表」後新增補充頁「ASR 重測：prompt 放在 V4 上」（第 39 頁）：事前凍結的規則、四個指標和以集數重抽的區間、判定不成功。和 findings 的同名一節一致。
- 頁碼引用跟著後移：第 36 頁的提問優先設計改成第 57–58 頁，「改進方向 1」引用的實測頁改成第 56 頁（v9 裡已經差一頁）。

```bash
cat v3_head.py > build_v10.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v10.py
cat v9_edit.py >> build_v10.py
# 在 deck-tools 裡：python build_v10.py v9.pptx v10.pptx，輸出複製成 docs/phison_interview_v10.pptx
```

## v11：v10 加 AC 拆陳述的實例

`v10_edit.py` 修改 v10：
- 第 47 頁「AC 怎麼算」：只列問題的那一行換成灰框，列出 RAGAS 範例的問題、LLM 的回答和完整標準答案（文字取自 ragas 0.4.4 的 `metrics/_answer_correctness.py`）；表格、說明和「實際計算」框往下移，講者備註也補上完整的回答和標準答案。
- 第 47 頁「AC 怎麼算」後新增「實例：標準答案拆 3 條或 5 條」（第 48 頁）。用 q24 的問題、標準答案，以及 V3、V4 兩次 qwen 的回答。兩次都是 2 條 TP、1 條 FP，但 judge 把同一份標準答案拆成 5 條和 3 條，recall 是 28.6% 和 50.0%，AC 是 47.3% 和 59.3%，差 12.0 個百分點。數字來自 `eval/results/eval_cache.json` 裡的 judge 回覆。
- 原第 48 頁「陳述拆多細」變成第 49 頁：q01 那列註明是標準答案，分母的例子改指向上一頁的 q24，講者備註改成接續上一頁的說法。
- 頁碼引用往後移一頁：第 36 頁改成第 58–59 頁，「改進方向 1」改成第 57 頁。
- 第 53 頁「刪廣告偵測器的三個版本」換成「為什麼 70 題不夠」（使用者要求）：用 V2 對 baseline 的 CR 實際算一次。① 每題差值的分布（+100 ×9、+50 ×2、0 ×52、−33.3 ×1、−50 ×2、−100 ×4），平均 466.7 ÷ 70 = +6.7，一題翻轉動 100 ÷ 70 = 1.4；② SD 44.7、標準誤 44.7 ÷ √70 = 5.35、半寬 1.96 × 5.35 = 10.5、區間 [−3.8, +17.1]，其他比較半寬 7～11（以集數重抽 6～13）；③ +6.7 < 10.5 所以不顯著，要看出 5 個百分點約要 (1.96 × 44.7 ÷ 5)² ≈ 307 題。頁數不變。

```bash
cat v3_head.py > build_v11.py
sed -n 50,367p build3.py | sed 's/== "Evaluation"/== TITLE0/' >> build_v11.py
cat v10_edit.py >> build_v11.py
# 在 deck-tools 裡：python build_v11.py v10.pptx v11.pptx，輸出複製成 docs/phison_interview_v11.pptx
```

## 規則

- 原始簡報第 3–14 頁以外的頁面：文字和圖片不能改，只統一樣式。
- 數值一律用百分比；差值寫「個百分點」。
- Thank You 之後的補充頁，標題不寫「附錄」。
- 每頁都要有中文講者備註。
- 內容依據 `docs/acqpod-experiment-findings.md`；專案範圍到 retrieval_opt（V4）為止。

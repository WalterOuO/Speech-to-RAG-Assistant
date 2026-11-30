# 面試簡報產生器

用 python-pptx 從原始簡報 `C:\Users\User\rag-demo\docs\phison_interview.pptx` 產生 `phison_interview_v2.pptx`（兩個簡報檔都在主 checkout 的 `docs/`，不在 git 裡）。

## 檔案

| 檔案 | 用途 |
|---|---|
| `build.py` | 只用前 404 行：共用工具函式（標題、文字、表格、卡片、分隔頁、長條圖、統一樣式 `restyle`）和資料載入。後面是舊版（retrieval_opt = V2）的投影片，已不使用 |
| `slides3.py` | 第 2 頁「個人專案」第一點、專案段落（第 3–35 頁，第 12–13 頁是 RAG 元件選型和架構設計的考量）和 Thank You（第 74 頁）之後的 12 頁補充（第 75–86 頁：系統實測、RAGAS 四個指標各一頁、陳述拆分的變動，再接原本的 6 頁） |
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

## 規則

- 原始簡報第 3–14 頁以外的頁面：文字和圖片不能改，只統一樣式。
- 數值一律用百分比；差值寫「個百分點」。
- Thank You 之後的補充頁，標題不寫「附錄」。
- 每頁都要有中文講者備註。
- 內容依據 `docs/acqpod-experiment-findings.md`；專案範圍到 retrieval_opt（V4）為止。

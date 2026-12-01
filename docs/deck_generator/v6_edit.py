
# ---------------------------------------------------------------- v7: the user's v6, design slides 6–11 as one chain, limits moved to deployment
from copy import deepcopy

EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # numbering of the user's v6


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


expect = {5: "開發方法：SDD + TDD", 6: "系統架構設計 1：需求與硬體預算", 7: "ASR 選型 1：排行榜初選", 8: "ASR 選型 2：實測",
          9: "RAG 元件選型", 10: "系統架構設計 2：先實測，再決定放哪裡", 11: "系統架構設計 3：切開同步和非同步路徑",
          12: "系統架構設計 4：輸入與記憶體上限", 13: "API：上傳與入庫", 17: "評估指標 2：RAGAS",
          36: "retrieval_opt 結論：選擇 V4", 37: "結論"}
for n, t in expect.items():
    assert title_of(sl(n)).startswith(t), (n, title_of(sl(n)))


def _frames(s):
    for sh in s.shapes:
        if sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    yield cell.text_frame
        elif sh.has_text_frame:
            yield sh.text_frame
    yield s.notes_slide.notes_text_frame


def rep(s, old, new):
    """Replace text exactly once on the slide (shapes, table cells, notes). The first run's format is kept."""
    hits = 0
    for tf in _frames(s):
        for p in tf.paragraphs:
            runs = p.runs
            joined = "".join(r.text for r in runs)
            if old not in joined:
                continue
            hits += 1
            one = next((r for r in runs if old in r.text), None)
            if one is not None:
                one.text = one.text.replace(old, new)
            else:
                runs[0].text = joined.replace(old, new)
                for r in runs[1:]:
                    r.text = ""
    assert hits == 1, (old, hits)


def set_title(s, t):
    runs = title_box(s).text_frame.paragraphs[0].runs
    runs[0].text = t
    for r in runs[1:]:
        r.text = ""


def set_lines(tf, lines, clone=0):
    """Rewrite a text frame as one paragraph per line; new paragraphs copy paragraph `clone`'s format.
    A line is a str or a list of run texts (copies the runs of the cloned paragraph in order)."""
    src = deepcopy(tf.paragraphs[clone]._p)
    ps = tf.paragraphs
    for p in ps[len(lines):]:
        p._p.getparent().remove(p._p)
    while len(tf.paragraphs) < len(lines):
        tf.paragraphs[-1]._p.addnext(deepcopy(src))
    for p, line in zip(tf.paragraphs, lines):
        texts = [line] if isinstance(line, str) else line
        runs = p.runs
        for i, r in enumerate(runs):
            r.text = texts[i] if i < len(texts) else ""


def tbl(s):
    return next(sh for sh in s.shapes if sh.has_table).table


def badge_num(s, old, new):
    sh = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == old and sh.width / EMU < 0.4)
    sh.text_frame.paragraphs[0].runs[0].text = new


def note_add(s, para):
    tf = s.notes_slide.notes_text_frame
    tf.paragraphs[-1]._p.addnext(deepcopy(tf.paragraphs[-1]._p))
    runs = tf.paragraphs[-1].runs
    runs[0].text = para
    for r in runs[1:]:
        r.text = ""


def shift(s, dy, below):
    for sh in s.shapes:
        if sh.top / EMU >= below and sh.top / EMU < 5.1:
            sh.top = int(sh.top + Inches(dy))


STEPS = ["需求", "硬體預算", "選模型", "實測配置", "同步／非同步"]


def tracker(s, current):
    """Five chips above the title; current steps yellow, finished steps soft yellow, later steps grey."""
    w, gap = 1.62, 0.075
    for i, label in enumerate(STEPS, start=1):
        x = 0.8 + (i - 1) * (w + gap)
        if i in current:
            fill, color, bold = YELLOW, DARK, True
        elif i < min(current):
            fill, color, bold = YELLOW_SOFT, DARK, False
        else:
            fill, color, bold = ROW_ALT, MUTED, False
        box(s, x, 0.16, w, 0.25, fill=fill, line=None, radius=0.5, name=f"step{i}")
        text(s, x, 0.16, w, 0.25, [(f"{i}  {label}", {"bold": bold, "color": color})], size=8.5,
             anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, gap=0, name=f"step{i} label")


# ---- 5: test count (309 passed in Docker, 2026-12-01)
s = sl(5)
num = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip() == "294")
num.text_frame.paragraphs[0].runs[0].text = "309"
rep(s, "目前 294 個測試", "目前 309 個測試")

# ---- 6: steps 1–2; the maximum input moves to deployment (the dataset is not introduced yet)
s = sl(6)
set_title(s, "系統架構設計 1–2：需求與硬體預算")
tracker(s, {1, 2})
t = tbl(s)
assert t.cell(3, 0).text_frame.text.startswith("輸入最大多少")
t._tbl.remove(t._tbl.tr_lst[3])
shift(s, -0.27, 3.2)
rep(s, "模型只能在本機跑，硬體預算固定", "模型只能在本機跑，硬體預算固定 → 第 3 步在預算內選模型")
rep(s, "最長的一集是 4.29 小時，決定了時長上限。", "")
rep(s, "系統架構設計我分成幾步，每一步都從約束推出設定。",
    "系統架構設計我分成五步，上面的進度條標出現在在哪一步；每一步都從前一步的約束推出設定。輸入和記憶體的上限要等專案做完、部署時才設，放在後面講。")
rep(s, "另外 Ollama 跑在 Windows 上，不佔 WSL2 的額度。",
    "另外 Ollama 跑在 Windows 上，不佔 WSL2 的額度。預算定了，第三步就在這個預算裡選模型。")

# ---- 7, 8: step 3, ASR
s = sl(7)
set_title(s, "系統架構設計 3a：ASR 排行榜初選")
tracker(s, {3})
rep(s, "支援英語、符合硬體限制（RTX 5060 8GB）、WER 低優先、穩定度高",
    "支援英語、放得進第 2 步的顯存預算（約 7.4–7.8 GB）、WER 低優先、穩定度高")
rep(s, "ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選",
    "第三步是在預算裡選模型，先選最關鍵的 ASR。ASR 模型先從 Hugging Face 的 Open ASR Leaderboard 初選")
rep(s, "8GB 顯卡跑得動", "放得進第二步算出的約 7.4 到 7.8 GB 顯存")

s = sl(8)
set_title(s, "系統架構設計 3b：ASR 實測")
tracker(s, {3})
sel_box = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.40) < 0.05)
sel_txt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("選擇："))
sel_box.width, sel_box.height = Inches(8.4), Inches(0.66)
sel_txt.width, sel_txt.height = Inches(8.2), Inches(0.6)
set_lines(sel_txt.text_frame, [["選擇：", "openai/whisper-large-v3-turbo（產品用 faster-whisper 版本）"],
                               ["依據：", "WER 最低、專有名詞最準、顯存最省；parakeet 峰值 7.6 GB，貼著第 2 步的可用顯存"]])
rep(s, "parakeet 最快，但 WER 和顯存都比較差。",
    "parakeet 最快，但 WER 比較差，而且峰值顯存 7,746 MiB，已經貼著第二步算出的可用顯存，沒有餘裕。")

# ---- 9 is deleted below; its judge row goes to 17, the other models' reasons to 10's notes
s9 = sl(9)

# ---- 10: step 4, with a measured embedding row and a separate BM25 row (measured 2026-12-01)
s = sl(10)
tracker(s, {4})
badge_num(s, "3", "4")
rep(s, "系統架構設計 2：先實測，再決定放哪裡", "系統架構設計 4：先實測，再決定放哪裡")
rep(s, "資源實測與裝置配置", "實測選出的模型，決定放 GPU 還是 CPU")
t = tbl(s)
t._tbl.tr_lst[4].addnext(deepcopy(t._tbl.tr_lst[4]))
set_lines(t.cell(2, 1).text_frame, ["顯存：常駐 2.3 GB，轉錄中 2.6–3.2 GB（推算）；RAM：0.2 + 每小時 1.06 GB"])
for c, v in enumerate(["embedding", "提問 RAM 0.6 GB；入庫顯存 0.3 GB", "固定", "CPU／GPU",
                       "提問在 web（CPU）；入庫在 worker，自動用 GPU"]):
    set_lines(t.cell(4, c).text_frame, [v])
for c, v in enumerate(["BM25", "RAM 增加 < 1 MiB", "固定", "CPU", "只有斷詞和 hash"]):
    set_lines(t.cell(5, c).text_frame, [v])
for sh in s.shapes:  # the two boxes under the table: 0.25 lower, 0.15 shorter
    y = sh.top / EMU
    if 3.8 <= y < 5.1:
        sh.top = int(sh.top + Inches(0.25))
        if sh.shape_type == 1:
            sh.height = Inches(1.0)
        elif y > 4.1:
            sh.height = Inches(0.66)
rep(s, "（符合需求 1）", "（符合第 1 步的需求）")
rep(s, "這個斜率決定了第 5 步的時長上限和 worker 記憶體上限", "這個斜率決定部署時的時長上限和 worker 記憶體上限")
rep(s, "第三步，先實測每個元件，再決定它放 GPU 還是 CPU。",
    "第四步，把選出的模型逐一實測，再決定它放 GPU 還是 CPU。ASR 前面講過，這頁一起交代其他模型為什麼選它。")
rep(s, "reranker 和 embedding 放 CPU，reranker 每題 1.32 秒，在 2 秒門檻內，也不和 qwen 搶顯卡。",
    "reranker 放 CPU，每題 1.32 秒，在 2 秒門檻內，也不和 qwen 搶顯卡。")
rep(s, "而這個斜率決定了後面的上限。", "而這個斜率決定了部署時的上限。")
for para in [
    "LLM 選 qwen3:8b：量化後 5.23 GB，要和 turbo 輪流用 8 GB 顯卡，8B 是放得下的最大尺寸，14B 量化後約 9 GB 就放不下了；用 Ollama 在本機跑，資料不出本機。代價是 8B 比較保守，用詞稍有不同就拒答，這是後面拒答分析看到的問題。",
    "embedding 用 bge-small 英文版，因為資料是英文 podcast。我實測了它：提問時在 web 容器的 CPU 上算，載入加運算 RAM 約 0.6 GB，一題 14 毫秒；上傳入庫時在 worker 容器，程式沒指定裝置，sentence-transformers 看得到 GPU 就用 GPU，顯存峰值約 0.3 GB，241 個 chunk 0.4 秒。",
    "BM25 用 FastEmbed 算，只有斷詞、詞幹和 hash，不是神經網路，RAM 增加量不到 1 MiB，量不出來。",
    "reranker 是 cross-encoder，把問題和 chunk 一起讀，比單純比向量準；它讓 Context Recall 顯著提升 8.6 個百分點。",
]:
    note_add(s, para)

# ---- 11: step 5; Qdrant replaces the per-episode summary (the summary only exists after V4 is chosen)
s = sl(11)
tracker(s, {5})
badge_num(s, "4", "5")
rep(s, "系統架構設計 3：切開同步和非同步路徑", "系統架構設計 5：切開同步和非同步路徑")
rep(s, "背景處理 → 轉錄、切塊、寫摘要都放這裡", "背景處理 → 轉錄、切塊、算向量都放這裡")
t = tbl(s)
assert t.cell(4, 0).text_frame.text.startswith("每集摘要")
set_lines(t.cell(4, 0).text_frame, ["Qdrant 用 server 模式，獨立一個容器"])
set_lines(t.cell(4, 1).text_frame, ["web 和 worker 兩個程序要同時讀寫同一個索引；原生支援 dense + BM25 混合檢索和伺服器端 RRF"])
set_lines(t.cell(2, 1).text_frame, ["第 4 步：8 GB 顯卡一次只承受一個 turbo"])
rep(s, "第四步才輪到大家熟悉的架構元件", "第五步才輪到大家熟悉的架構元件")
rep(s, "每集的摘要在上傳時就用 qwen 寫好存進索引，提問時不用再多呼叫 LLM，所以摘要不會讓提問變慢。",
    "向量庫選 Qdrant，用 server 模式獨立一個容器，因為 web 和 worker 兩個程序要同時讀寫同一個索引；它也原生支援 dense 加 BM25 的混合檢索，在伺服器端做 RRF 融合。")

# ---- 12 → deployment, placed after 結論: the input maximum and the limits are set once V4 is chosen
s = sl(12)
set_title(s, "部署：輸入與記憶體上限")
badge_num(s, "5", "1")
badge_num(s, "6", "2")
rep(s, "最長一集 4.29 小時；worker RAM 高峰", "評估資料最長一集 4.29 小時（Acquired 27 集）；worker RAM 高峰")
rep(s, "第五步，從目前的情況推導輸入上限，把會跟著輸入成長的東西關起來。最長一集是 4.29 小時，",
    "專案做完、選定 V4 之後才部署，這時才設上限，把會跟著輸入成長的東西關起來。先問輸入最大多少：評估資料 Acquired 的 27 集裡，最長一集是 4.29 小時；")
rep(s, "第六步把每個容器的上限算出來", "接著把每個容器的上限算出來")

# ---- 17: the judge model's reasons, from the deleted slide 9
s = sl(17)
jb = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.15) < 0.05 and sh.left / EMU < 1)
jt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("judge 設定"))
db = next(sh for sh in s.shapes if sh.shape_type == 1 and abs(sh.top / EMU - 4.15) < 0.05 and sh.left / EMU > 4)
dt = next(sh for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.startswith("派發與評分時間"))
for sh in (jb, jt, db, dt):
    sh.top = int(Inches(4.12))
jb.width, jb.height = Inches(5.25), Inches(1.0)
jt.width, jt.height = Inches(5.05), Inches(0.98)
db.left, db.width, db.height = Inches(6.2), Inches(3.0), Inches(1.0)
dt.left, dt.width, dt.height = Inches(6.3), Inches(2.85), Inches(0.98)
set_lines(jt.text_frame, ["judge：Groq 上的 gpt-oss-120b",
                          "為什麼選它：比被評的 8B 強很多、又是不同家族，不偏袒自己；117B 的 MoE 每次只用 5.1B，快又便宜（每百萬 tokens 輸入 0.15、輸出 0.6 美元）",
                          "設定：temperature 0、top_p 0.1、reasoning_effort low、max_tokens 4096",
                          "代價：只在評估時用外部 API；MoE 重跑有雜訊"], clone=1)
for p in jt.text_frame.paragraphs[1:]:
    for r in p.runs:
        r.font.size = Pt(9)
for p in dt.text_frame.paragraphs[1:]:
    for r in p.runs:
        r.font.size = Pt(9)
rep(s, "下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b，和被評的 qwen 是不同的模型；",
    "下面是評分的設定。judge 是 Groq 上的 gpt-oss-120b。它要比被評的模型強很多，而且不能是同一家族，避免偏袒自己；120B 在本機跑不動，所以用 Groq 的 API，這也是整個專案唯一用外部 API 的地方。gpt-oss-120b 是 MoE，每次只啟用約 50 億參數，所以又快又便宜；")

# ---- order: delete 9, move 12 after 結論
sld = prs.slides._sldIdLst
ids = list(sld)
el9, el12, el_end = ids[8], ids[11], ids[36]
prs.part.drop_rel(el9.rId)
sld.remove(el9)
sld.remove(el12)
el_end.addnext(el12)

final = list(prs.slides)
want = {6: "系統架構設計 1–2", 7: "系統架構設計 3a", 8: "系統架構設計 3b", 9: "系統架構設計 4", 10: "系統架構設計 5",
        11: "API：上傳與入庫", 15: "評估指標 2：RAGAS", 34: "retrieval_opt 結論", 35: "結論", 36: "部署：輸入與記憶體上限"}
for n, t in want.items():
    assert title_of(final[n - 1]).startswith(t), (n, title_of(final[n - 1]))
for s in final[5:10] + [final[35]]:
    assert len(s.notes_slide.notes_text_frame.text.strip()) > 20
prs.save(OUT)
print(f"saved {OUT}: {len(prs.slides)} slides (was {len(S)})")

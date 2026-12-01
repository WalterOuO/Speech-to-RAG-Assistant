
# ---------------------------------------------------------------- v6: one appendix slide on the user's hand-edited v5
EMU = 914400
S = list(prs.slides)
sl = lambda n: S[n - 1]  # numbering of the user's v5


def title_box(s):
    return next(sh for sh in s.shapes if sh.has_text_frame and abs(sh.top / EMU - 0.49) < 0.05 and abs(sh.left / EMU - 0.79) < 0.05)


def title_of(s):
    return title_box(s).text_frame.text.strip()


expect = {17: "評估指標 1：ASR", 41: "ASR_opt：initial prompt 怎麼用", 42: "系統實測：上傳與提問的時間"}
for n, t in expect.items():
    assert title_of(sl(n)).startswith(t), (n, title_of(sl(n)))

# ---- new appendix slide after the initial-prompt slide: how the BM25 sparse vector is built
bm = new_slide("BM25 稀疏向量：TF 和 IDF 怎麼算")
text(bm, 0.8, 1.2, 8.4, 0.3, [("每個 chunk 同時存 dense 向量（bge-small）和 BM25 稀疏向量；TF 在容器裡算好存進去，IDF 由 Qdrant 在查詢時補上", {"size": 10.5, "color": MUTED})])

box(bm, 0.8, 1.5, 8.4, 0.7, fill=WHITE)
text(bm, 0.92, 1.53, 8.2, 0.66, [
    ([("BM25 分數　", {"bold": True, "color": DARK}), ("score(q, d) = Σ IDF(qᵢ) × TF(qᵢ, d)", {"bold": True}), ("　查詢 q 的每個詞 qᵢ 加總", {"size": 9.5, "color": MUTED})], {}),
    ([("TF　", {"bold": True, "color": DARK}), ("TF(qᵢ, d) = f × (k + 1) ÷ [ f + k × (1 − b + b × |d| ÷ avg_len) ]", {"bold": True})], {}),
    ([("IDF　", {"bold": True, "color": DARK}), ("IDF(qᵢ) = ln( (N − n + 0.5) ÷ (n + 0.5) + 1 )", {"bold": True})], {}),
], size=10.5, gap=1)

for i, (h, body) in enumerate([
    ("TF：這個詞在這個 chunk 有多重要", [
        ("f = 出現次數；|d| = chunk 的詞數（去停用詞後）", {"bullet": True}),
        ("k = 1.2：次數多快飽和。例（|d| = 60）：f = 1 → 1.46，2 → 1.75，5 → 2.00", {"bullet": True}),
        ("b = 0.75、avg_len = 256：chunk 越長分數越低。例：f = 2、|d| = 200 → 1.47", {"bullet": True}),
    ]),
    ("IDF：這個詞在整個索引有多罕見", [
        ("N = chunk 總數；n = 含這個詞的 chunk 數", {"bullet": True}),
        ("例（N = 12,752，V4 評估索引）：n = 10 → 7.10，500 → 3.24，6,000 → 0.75", {"bullet": True}),
        ("專有名詞罕見、權重高；常見詞接近 0。依目前資料計算，新上傳一集自動更新", {"bullet": True}),
    ]),
]):
    x = 0.8 + i * 4.3
    box(bm, x, 2.28, 4.1, 1.17, fill=ROW_ALT)
    text(bm, x + 0.1, 2.31, 3.9, 0.28, [(h, {"bold": True, "size": 11, "color": DARK})])
    text(bm, x + 0.1, 2.58, 3.9, 0.85, body, size=9, gap=1)

text(bm, 0.8, 3.5, 8.4, 0.25, [("每個 chunk 怎麼變成 BM25 向量（FastEmbed 的 Bm25，在 web／worker 容器的 CPU 上）", {"bold": True, "size": 10.5, "color": DARK})])
steps = [("斷詞", "去標點、切成詞"), ("過濾", "小寫、去停用詞"), ("Snowball 詞幹", "running → run"),
         ("mmh3 hash", "詞 → 維度 id"), ("算 TF", "每詞一個值"), ("寫入 Qdrant", "modifier = IDF")]
for i, (h, sub) in enumerate(steps):
    x = 0.8 + i * 1.44
    node(bm, x, 3.77, 1.2, 0.6, h, sub, fill=YELLOW_SOFT if i == 5 else WHITE, head_size=10.5, sub_size=8.5)
    if i < 5:
        arrow(bm, x + 1.21, 4.07, x + 1.43, 4.07)

box(bm, 0.8, 4.45, 8.4, 0.7, fill=YELLOW_SOFT)
text(bm, 0.92, 4.48, 8.2, 0.66, [
    ([("工具：", {"bold": True}), ("FastEmbed 0.9.1（Qdrant 開源的輕量 embedding 函式庫），經 langchain_qdrant 的 FastEmbedSparse 呼叫。「Qdrant/bm25」不是神經網路，只是停用詞表等設定檔", {})], {"bullet": True}),
    ([("查詢時：", {"bold": True}), ("問題走同樣的前 4 步，每個詞的權重都是 1；Qdrant 乘上 IDF、和 chunk 的 TF 做內積，就是 BM25 分數，再和 dense 的結果用 RRF 融合", {})], {"bullet": True}),
], size=9, gap=2)

notes(bm, """補充：混合檢索裡 BM25 那一半是怎麼來的。
先看公式。BM25 分數是查詢裡每個詞的 IDF 乘上它在這個 chunk 的 TF，全部加總。
TF 衡量這個詞在這個 chunk 有多重要。f 是出現次數，但不是線性加分：k 等於 1.2 決定多快飽和，例如 chunk 有 60 個詞時，出現 1 次是 1.46，2 次 1.75，5 次也才 2.00。b 等於 0.75 再依 chunk 長度調整，chunk 越長、分數越被壓低，因為長段落本來就容易碰到這個詞。
IDF 衡量這個詞在整個索引有多罕見。N 是 chunk 總數，n 是含這個詞的 chunk 數。以 V4 評估索引的 12,752 個 chunk 為例，只出現在 10 個 chunk 的詞 IDF 是 7.10，出現在 6,000 個 chunk 的常見詞只有 0.75。所以公司名、人名這種罕見詞權重很高，這正是 dense 向量比較弱的地方。
產生方式：用 Qdrant 開源的 FastEmbed 函式庫，模型名叫 Qdrant/bm25，但它不是神經網路，只是停用詞表等設定檔。每個 chunk 先斷詞、轉小寫去停用詞、用 Snowball 做詞幹還原，再用 mmh3 把每個詞 hash 成一個整數，當作稀疏向量的維度，值就是 TF。這些都在 web 和 worker 容器的 CPU 上算。
IDF 要知道整個 collection 有多少 chunk 含這個詞，單一 chunk 算不出來，所以 collection 建立時設定 modifier 等於 IDF，由 Qdrant 依目前存的資料在查詢時算；新上傳一集，IDF 自動更新。
查詢時，問題走同樣的斷詞、過濾、詞幹、hash，每個詞權重是 1；Qdrant 乘上 IDF、和 chunk 的 TF 做內積，就是 BM25 分數，最後和 dense 的結果用 RRF 融合。""")
bm.background.fill.solid()
bm.background.fill.fore_color.rgb = WHITE

# ---- order: the new slide right after the initial-prompt slide (v5 slide 41)
sld_ids = prs.slides._sldIdLst
el = list(sld_ids)[-1]
sld_ids.remove(el)
sld_ids.insert(41, el)
assert title_of(list(prs.slides)[41]).startswith("BM25 稀疏向量")
assert title_of(list(prs.slides)[42]).startswith("系統實測：上傳與提問的時間")
prs.save(OUT)
print(f"saved {OUT}: {len(prs.slides)} slides (was {len(S)})")

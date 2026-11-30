# ---------------------------------------------------------------- assemble (v3)
DIVIDERS = {
    15: dict(title="碩論&會議文章", sub=["基於自我介紹任務與圖片描述任務之", "輕度認知功能障礙檢測:使用語音與語言學特徵"]),
    23: dict(kicker=["Experiment 1:"], title="MMSE-based and MoCA-based Classification", title_size=30, lines=2),
    36: dict(kicker=["國際會議文章", "Experiment 2:"], title="Cross Corpus Comparison", title_size=30),
    46: dict(title="個人專案", sub=["Make + Dify", "台股盤前資訊自動化系統"]),
    53: dict(title="Thank You!", title_size=44),
    69: dict(num="6", title="Conclusion"),
    73: dict(num="7", title="Future Work"),
    78: dict(num="4", title="Methodology"),
    91: dict(title="Automatic Feature Selection", title_size=30),
    105: dict(title="Thank You!", title_size=44),
}
all_text = lambda sl: " ".join(sh.text_frame.text for sh in sl.shapes if sh.has_text_frame).replace(" ", "")
new_div = {}
for n, kw in DIVIDERS.items():
    assert kw["title"].replace(" ", "") in all_text(old[n]), (n, kw["title"])
    new_div[n] = divider(src=old[n], **kw)

body = lambda n: new_div.get(n, old[n])
for n in range(1, len(slides) + 1):
    if n not in DIVIDERS and not 3 <= n <= 14:
        restyle(old[n])

PROJECT_ORDER = ["p_cover", "overview", "arch_ingest", "arch_query", "method", "roadmap", "dataset", "asr1", "asr2",
                 "models", "arch_design", "metrics_asr", "ragas", "ragas_calc", "stats", "baseline", "data_exps", "rule1", "rule2", "refusal",
                 "reshuffle", "groups", "data_decision", "r_problem", "r_strategy", "r_variants", "r_scores",
                 "r_pairwise", "r_vs_base", "r_ablation", "r_refusal", "r_decision", "conclusion"]
order = [old[1], old[2]] + [made[k] for k in PROJECT_ORDER]
order += [body(n) for n in range(15, 54)]  # up to and including Thank You
order += appendix
order += [body(n) for n in range(54, len(slides) + 1)]

for sl in order:  # one background for the whole deck
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb = WHITE

sld_ids = prs.slides._sldIdLst
by_slide = {s.slide_id: el for el, s in zip(list(sld_ids), prs.slides)}
order_ids = [s.slide_id for s in order]
keep_ids = set(order_ids)
dropped = [s for s in prs.slides if s.slide_id not in keep_ids]
assert all(s in slides for s in dropped), "a slide made here is missing from the order"
drop_parts = [s.part for s in dropped]
for el in list(sld_ids):
    sld_ids.remove(el)
for sid in order_ids:
    sld_ids.append(by_slide[sid])
for part in drop_parts:
    rid = next(r for r, rel in prs.part.rels.items() if rel.target_part is part)
    prs.part.drop_rel(rid)

prs.save(OUT)
print(f"saved {OUT}: {len(order)} slides; project = slides 3..{2 + len(PROJECT_ORDER)}; "
      f"after Thank You: {len(appendix)} extra slides")

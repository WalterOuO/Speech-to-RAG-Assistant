"""Compare two ASR scores files and apply the step 3 rule 1 (27-episode totals).

python -m eval.acqpod.asr.report --baseline FILE --candidate FILE --name NAME --out FILE
Writes the Markdown report to --out and {"name", "adopt", "reasons", ...} next to it as .json.
"""
import argparse
import json
from pathlib import Path

from eval.acqpod.asr.decide import Decision, decide


def term_changes(baseline: dict, candidate: dict) -> dict[str, dict[str, list[str]]]:
    """Per episode: proper nouns the candidate now finds (gained) and newly misses (lost)."""
    b_miss, c_miss = baseline["total"]["missed_terms"], candidate["total"]["missed_terms"]
    out = {}
    for ep in sorted(set(b_miss) | set(c_miss)):
        b, c = set(b_miss.get(ep, [])), set(c_miss.get(ep, []))
        out[ep] = {"gained": sorted(b - c), "lost": sorted(c - b)}
    return out


def _pct(x: float) -> str:
    return f"{x * 100:.2f}%"


def _occ(total: dict) -> str:
    return f"{total['pn_occ_found']}/{total['pn_occ_total']} ({total['pn_occ'] * 100:.1f}%)"


def asr_report(name: str, baseline: dict, candidate: dict) -> tuple[Decision, str]:
    decision = decide(baseline["total"], candidate["total"])
    b, c = baseline["total"], candidate["total"]
    n = len(candidate["per_episode"])
    lines = [f"# ASR 比較：{name} vs baseline", "",
             f"## {n} 集合計", "",
             "| 指標 | baseline | " + name + " | 差 |", "|---|---|---|---|",
             f"| WER | {_pct(b['wer'])} | {_pct(c['wer'])} | {(c['wer'] - b['wer']) * 100:+.2f} 點 |",
             f"| 專有名詞 unique | {b['pn_found']}/{b['pn_total']} | {c['pn_found']}/{c['pn_total']} "
             f"| {c['pn_found'] - b['pn_found']:+d} |",
             # pn_occ is a ratio; pn_occ_found / pn_occ_total are the counts behind it (score_dir)
             f"| 專有名詞 occurrence | {_occ(b)} | {_occ(c)} | {c['pn_occ_found'] - b['pn_occ_found']:+d} |",
             f"| 答案關鍵詞（ASR 稿） | {b['kw_found']}/{b['kw_total']} | {c['kw_found']}/{c['kw_total']} "
             f"| {c['kw_found'] - b['kw_found']:+d} |",
             f"| 答案關鍵詞（參考稿） | {b['kw_found_in_reference']}/{b['kw_total']} "
             f"| {c['kw_found_in_reference']}/{c['kw_total']} | |",
             "", "## 逐集", "",
             "| 集 | WER baseline | WER " + name + " | 專有名詞 baseline | 專有名詞 " + name + " |",
             "|---|---|---|---|---|"]
    bp = baseline["per_episode"]
    for ep, p in candidate["per_episode"].items():
        q = bp.get(ep)
        b_wer = _pct(q["wer"]) if q else "—"
        b_pn = f"{q['pn_found']}/{q['pn_total']}" if q else "—"
        lines.append(f"| {ep} | {b_wer} | {_pct(p['wer'])} | {b_pn} | {p['pn_found']}/{p['pn_total']} |")

    lines += ["", "## 專有名詞變化", "", "| 集 | 多對 | 少對 |", "|---|---|---|"]
    changes = term_changes(baseline, candidate)
    for ep, ch in changes.items():
        if ch["gained"] or ch["lost"]:
            lines.append(f"| {ep} | {', '.join(ch['gained']) or '—'} | {', '.join(ch['lost']) or '—'} |")
    if not any(ch["gained"] or ch["lost"] for ch in changes.values()):
        lines.append("| （無變化） | | |")

    lines += ["", "## 規則 1 判定", "",
              f"**{'採用' if decision.adopt else '不採用'}**（採用標準事先固定：WER 下降 ≥ 0.3 個百分點或"
              "專有名詞 unique 多對 ≥ 2 個；而且 WER 上升 < 0.2 個百分點、專有名詞少對 ≤ 1 個、"
              "答案關鍵詞少對 0 個）", ""]
    lines += [f"- {r}" for r in decision.reasons]
    return decision, "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True, type=Path)
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    candidate = json.loads(args.candidate.read_text(encoding="utf-8"))
    decision, md = asr_report(args.name, baseline, candidate)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    result = {"name": args.name, "adopt": decision.adopt, "reasons": decision.reasons,
              "baseline": str(args.baseline), "candidate": str(args.candidate),
              "term_changes": term_changes(baseline, candidate)}
    args.out.with_suffix(".json").write_text(json.dumps(result, indent=1, ensure_ascii=False),
                                             encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

"""Score one ASR variant against the reference transcripts with the frozen exclusion regions.

python -m eval.acqpod.asr.score --variant NAME
Reads eval/results/01-asr/<NAME>/*.txt, writes eval/results/01-asr/<NAME>/scores.json.
"""
import argparse
import json
from pathlib import Path

from eval.acqpod.asr.dataset import ASR_EPISODES, transcript_path
from eval.acqpod.asr.metrics import keyword_recall, proper_noun_terms, term_recall, tokens, wer_excluding

DATA_ROOT = Path("eval/datasets/acqpod")
RESULTS = Path("eval/results/01-asr")
HERE = Path(__file__).parent


def score(variant: str) -> dict:
    regions = json.loads((HERE / "excluded_regions.json").read_text(encoding="utf-8"))
    keywords = json.loads((HERE / "answer_keywords.json").read_text(encoding="utf-8"))
    per, refs, hyps = {}, {}, {}
    for ep in ASR_EPISODES:
        ref = refs[ep] = tokens(transcript_path(DATA_ROOT, ep).read_text(encoding="utf-8"))
        hyp = hyps[ep] = tokens((RESULTS / variant / f"{ep}.txt").read_text(encoding="utf-8"))
        reg = [tuple(r) for r in regions[ep]]
        w = wer_excluding(ref, hyp, reg)
        terms = proper_noun_terms(ref, reg)
        rec = term_recall(terms, hyp)
        per[ep] = {"wer": w.wer, "sub": w.substitutions, "del": w.deletions, "ins": w.insertions,
                   "ref_words": w.ref_words, "pn_found": len(rec.found), "pn_total": len(terms),
                   "pn_occ": rec.occurrences, "missed_terms": sorted(rec.missed)}

    kw_found = kw_ref = kw_total = 0
    per_question = []
    for q in keywords:
        in_hyp = keyword_recall(q["keywords"], hyps[q["file_name"]])
        in_ref = keyword_recall(q["keywords"], refs[q["file_name"]])
        kw_found, kw_ref, kw_total = kw_found + sum(in_hyp), kw_ref + sum(in_ref), kw_total + len(in_hyp)
        per_question.append({"question": q["question"], "file_name": q["file_name"],
                             "keywords": q["keywords"], "in_asr": in_hyp, "in_reference": in_ref})

    errors = sum(p["sub"] + p["del"] + p["ins"] for p in per.values())
    total = {"wer": errors / sum(p["ref_words"] for p in per.values()),
             "pn_found": sum(p["pn_found"] for p in per.values()),
             "pn_total": sum(p["pn_total"] for p in per.values()),
             "kw_found": kw_found, "kw_total": kw_total, "kw_found_in_reference": kw_ref,
             "missed_terms": {ep: per[ep].pop("missed_terms") for ep in per}}
    return {"per_episode": per, "total": total, "keywords": per_question}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", required=True)
    args = ap.parse_args()
    s = score(args.variant)
    (RESULTS / args.variant / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False),
                                                       encoding="utf-8")
    for ep, p in s["per_episode"].items():
        print(f"{ep:9} WER {p['wer']:.4f}  PN {p['pn_found']}/{p['pn_total']}")
    t = s["total"]
    print(f"TOTAL     WER {t['wer']:.4f}  PN {t['pn_found']}/{t['pn_total']}  "
          f"KW asr {t['kw_found']}/{t['kw_total']}  reference {t['kw_found_in_reference']}/{t['kw_total']}")


if __name__ == "__main__":
    main()

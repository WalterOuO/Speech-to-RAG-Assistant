"""Score one transcript folder against the 27 reference transcripts with the frozen exclusion regions.

python -m eval.acqpod.asr.score --transcripts DIR --out FILE
Reads DIR/<episode>.txt for every episode plus the two frozen files, writes the scores JSON to FILE.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from eval.acqpod.dataset import DATA_ROOT, EPISODES, transcript_path
from eval.acqpod.asr.metrics import (keyword_recall, keyword_tokens, proper_noun_terms, term_recall, tokens,
                                     wer_excluding)

FROZEN_REGIONS = Path("eval/acqpod/frozen/asr_regions.json")
FROZEN_KEYWORDS = Path("eval/acqpod/frozen/answer_keywords.json")


def score_dir(transcripts: Path, regions: dict[str, list[list[int]]], keywords: list[dict],
              root: Path = DATA_ROOT) -> dict:
    missing = [ep for ep in EPISODES if not (transcripts / f"{ep}.txt").is_file()]
    if missing:
        raise FileNotFoundError(f"{transcripts} is missing {len(missing)} episode(s): {', '.join(missing)}")

    per, kw_refs, kw_hyps = {}, {}, {}
    for ep in EPISODES:
        ref_text = transcript_path(root, ep).read_text(encoding="utf-8")
        hyp_text = (transcripts / f"{ep}.txt").read_text(encoding="utf-8")
        ref, hyp = tokens(ref_text), tokens(hyp_text)
        # answer keywords are matched with numbers unified; WER and proper nouns keep the spec's normalization
        kw_refs[ep], kw_hyps[ep] = keyword_tokens(ref_text), keyword_tokens(hyp_text)
        reg = [tuple(r) for r in regions[ep]]
        w = wer_excluding(ref, hyp, reg)
        terms = proper_noun_terms(ref, reg)
        rec = term_recall(terms, hyp)
        hyp_counts = Counter(t.lower for t in hyp)
        occ_found = sum(min(hyp_counts[w], n) for w, n in terms.items())
        occ_total = sum(terms.values())
        per[ep] = {"wer": w.wer, "sub": w.substitutions, "del": w.deletions, "ins": w.insertions,
                   "ref_words": w.ref_words, "pn_found": len(rec.found), "pn_total": len(terms),
                   "pn_occ": rec.occurrences, "pn_occ_found": occ_found,
                   "pn_occ_total": occ_total, "missed_terms": sorted(rec.missed)}

    kw_found = kw_ref = kw_total = 0
    per_question = []
    for q in keywords:
        in_hyp = keyword_recall(q["keywords"], kw_hyps[q["file_name"]])
        in_ref = keyword_recall(q["keywords"], kw_refs[q["file_name"]])
        kw_found, kw_ref, kw_total = kw_found + sum(in_hyp), kw_ref + sum(in_ref), kw_total + len(in_hyp)
        per_question.append({"qid": q["qid"], "file_name": q["file_name"],
                             "keywords": q["keywords"], "in_asr": in_hyp, "in_reference": in_ref})

    errors = sum(p["sub"] + p["del"] + p["ins"] for p in per.values())
    occ_found = sum(p["pn_occ_found"] for p in per.values())
    occ_total = sum(p["pn_occ_total"] for p in per.values())
    total = {"wer": errors / sum(p["ref_words"] for p in per.values()),
             "pn_found": sum(p["pn_found"] for p in per.values()),
             "pn_total": sum(p["pn_total"] for p in per.values()),
             "pn_occ": occ_found / occ_total if occ_total else 0.0,
             "pn_occ_found": occ_found, "pn_occ_total": occ_total,
             "kw_found": kw_found, "kw_total": kw_total, "kw_found_in_reference": kw_ref,
             "missed_terms": {ep: per[ep].pop("missed_terms") for ep in per}}
    return {"per_episode": per, "total": total, "keywords": per_question}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--transcripts", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    regions = json.loads(FROZEN_REGIONS.read_text(encoding="utf-8"))
    keywords = json.loads(FROZEN_KEYWORDS.read_text(encoding="utf-8"))
    s = score_dir(args.transcripts, regions, keywords)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
    for ep, p in s["per_episode"].items():
        print(f"{ep[:40]:40} WER {p['wer']:.4f}  PN {p['pn_found']}/{p['pn_total']}  "
              f"occ {p['pn_occ_found']}/{p['pn_occ_total']}")
    t = s["total"]
    print(f"{'TOTAL':40} WER {t['wer']:.4f}  PN {t['pn_found']}/{t['pn_total']}  "
          f"occ {t['pn_occ_found']}/{t['pn_occ_total']}  "
          f"KW asr {t['kw_found']}/{t['kw_total']}  reference {t['kw_found_in_reference']}/{t['kw_total']}")


if __name__ == "__main__":
    main()

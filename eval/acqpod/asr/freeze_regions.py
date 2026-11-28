"""Draft the exclusion regions from the turbo baseline, for the user to review once and then freeze.

python -m eval.acqpod.asr.freeze_regions --baseline eval/results/01-setup/asr/baseline
Writes eval/results/03-asr/regions_draft.json and eval/results/03-asr/regions_review.md. After review the
user copies the draft to eval/acqpod/frozen/asr_regions.json.
"""
import argparse
import difflib
import json
from pathlib import Path

from eval.acqpod.dataset import DATA_ROOT, EPISODES, transcript_path
from eval.acqpod.asr.metrics import tokens

OUT_DIR = Path("eval/results/03-asr")
MIN_LEN = 30


def _snippet(toks, n=40) -> str:
    return " ".join(t.cased for t in toks[:n]) + (" …" if len(toks) > n else "") if toks else "(none)"


def draft_regions(baseline: Path, root: Path = DATA_ROOT) -> tuple[dict, str]:
    """Every run of >= MIN_LEN unmatched words, as reference word positions [start, end), plus a review page."""
    regions, lines = {}, ["# 排除區段審查（baseline，連續 ≥ 30 字對不上）", "",
                          "逐列確認是否為廣告或片頭片尾。不是的請從 `regions_draft.json` 移除。", ""]
    for ep in EPISODES:
        ref = tokens(transcript_path(root, ep).read_text(encoding="utf-8"))
        hyp = tokens((baseline / f"{ep}.txt").read_text(encoding="utf-8"))
        sm = difflib.SequenceMatcher(None, [t.lower for t in ref], [t.lower for t in hyp], autojunk=False)
        rows = [(i1, i2, j1, j2) for op, i1, i2, j1, j2 in sm.get_opcodes()
                if op != "equal" and max(i2 - i1, j2 - j1) >= MIN_LEN]
        regions[ep] = [[i1, i2] for i1, i2, _, _ in rows]
        lines += [f"## {ep}（參考稿 {len(ref)} 字，轉錄稿 {len(hyp)} 字）", "",
                  "| # | 參考稿位置 | 參考稿字數 | 轉錄稿字數 | 參考稿（前 40 字） | 轉錄稿（前 40 字） |",
                  "|---|---|---|---|---|---|"]
        for k, (i1, i2, j1, j2) in enumerate(rows, 1):
            lines.append(f"| {k} | [{i1}, {i2}) | {i2 - i1} | {j2 - j1} | {_snippet(ref[i1:i2])} | "
                         f"{_snippet(hyp[j1:j2])} |")
        lines.append("")
    return regions, "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", type=Path, required=True)
    args = ap.parse_args()
    regions, review = draft_regions(args.baseline)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "regions_draft.json").write_text(json.dumps(regions, indent=1), encoding="utf-8")
    (OUT_DIR / "regions_review.md").write_text(review, encoding="utf-8")
    print({ep: len(r) for ep, r in regions.items()})


if __name__ == "__main__":
    main()

"""Evidence draft review and freeze.

python -m eval.acqpod.evidence.review render   -> eval/results/01-setup/evidence/evidence_review.md
python -m eval.acqpod.evidence.review freeze   -> eval/acqpod/frozen/evidence.jsonl and
                                                  eval/results/01-setup/evidence/flagged.json

Draft entry: {"qid", "question", "human_answer", "file_name",
              "groups": [[{"file_name", "text"}, ...], ...], "flags": [], "note": "", "confirmed": false}
A question needs one span from every group; spans in one group are alternative wordings of one fact.
"""
import argparse
import json
from dataclasses import asdict
from pathlib import Path

from eval.acqpod.dataset import DATA_ROOT, EPISODES, load_reference
from eval.acqpod.rag.hit import Span

OUT = Path("eval/results/01-setup/evidence")
FROZEN = Path("eval/acqpod/frozen")
DRAFT = OUT / "evidence_draft.json"

# spec 5.3: the three question-quality checks
FLAGS = {"answer_not_in_transcript", "answer_not_unique", "ambiguous_wording"}
CRITERIA = {
    "answer_not_in_transcript": "答案不在逐字稿裡（逐字稿沒有支持 human_answer 的內容）",
    "answer_not_unique": "答案不唯一（逐字稿裡有其他同樣合理的答案）",
    "ambiguous_wording": "題目措辭有歧義（可以合理理解成別的問題）",
}
CONTEXT = 200


class EvidenceError(ValueError):
    """Every problem in the draft, one "qid: reason" per line."""


def freeze(draft: list[dict], transcripts: dict[str, str]) -> list[Span]:
    problems, spans = [], []
    for e in draft:
        qid = e["qid"]
        if e.get("confirmed") is not True:
            problems.append(f"{qid}: not confirmed")
        unknown = sorted(set(e.get("flags", [])) - FLAGS)
        if unknown:
            problems.append(f"{qid}: unknown flags {unknown}")
        groups = e.get("groups", [])
        if not e.get("flags") and (not groups or any(not g for g in groups)):
            problems.append(f"{qid}: no flag, so every question needs at least one group and every group a span")
        for g, group in enumerate(groups):
            for s in group:
                ep, text = s["file_name"], s["text"]
                if ep not in EPISODES:
                    problems.append(f"{qid}: group {g}: episode {ep!r} is not an evaluated episode")
                    continue
                n = transcripts[ep].count(text)
                if n != 1:
                    where = "not found" if n == 0 else f"found {n} times"
                    problems.append(f"{qid}: group {g}: span {text[:60]!r} {where} in {ep}")
                    continue
                start = transcripts[ep].find(text)
                spans.append(Span(qid, ep, g, text, start, start + len(text)))
    if problems:
        raise EvidenceError("\n".join(problems))
    return spans


def render_review(draft: list[dict], transcripts: dict[str, str]) -> str:
    lines = ["# 證據標註審查", "",
             "對照每題的 span 和上下文，在 `evidence_draft.json` 確認或修改 span、群組、flags，",
             "確認後把該題的 `confirmed` 改成 `true`。span 必須逐字取自參考稿，且在該集只出現一次。", "",
             "檢查標準（spec 5.3），有問題就加 flag：", ""]
    lines += [f"- `{k}`：{v}" for k, v in CRITERIA.items()]
    for e in draft:
        lines += ["", "---", "", f"## {e['qid']}（{e['file_name']}）{'✅' if e.get('confirmed') else ''}", "",
                  f"**題目：** {e['question']}", "", f"**human_answer：** {e['human_answer']}", ""]
        if not e.get("groups"):
            lines.append("_（沒有證據）_")
        for g, group in enumerate(e.get("groups", [])):
            lines.append(f"**群組 {g}**")
            for s in group:
                t = transcripts.get(s["file_name"], "")
                i = t.find(s["text"])
                if i < 0:
                    lines.append(f"- `{s['file_name']}`：⚠️ 參考稿裡找不到：{s['text']}")
                    continue
                before = t[max(0, i - CONTEXT):i].replace("\n", " ")
                after = t[i + len(s["text"]):i + len(s["text"]) + CONTEXT].replace("\n", " ")
                lines.append(f"- `{s['file_name']}`：…{before}**{s['text']}**{after}…")
            lines.append("")
        lines.append(f"**flags：** {', '.join(e.get('flags', [])) or '（無）'}")
        if e.get("note"):
            lines += ["", f"**note：** {e['note']}"]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["render", "freeze"])
    args = ap.parse_args()
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))
    transcripts = {ep: load_reference(DATA_ROOT, ep) for ep in EPISODES}
    if args.command == "render":
        (OUT / "evidence_review.md").write_text(render_review(draft, transcripts), encoding="utf-8")
        print(f"-> {OUT / 'evidence_review.md'}")
        return
    spans = freeze(draft, transcripts)
    FROZEN.mkdir(parents=True, exist_ok=True)
    with open(FROZEN / "evidence.jsonl", "w", encoding="utf-8") as f:
        for s in spans:
            f.write(json.dumps(asdict(s), ensure_ascii=False) + "\n")
    flagged = [{"qid": e["qid"], "flags": e["flags"], "note": e.get("note", "")} for e in draft if e.get("flags")]
    (OUT / "flagged.json").write_text(json.dumps(flagged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(spans)} spans -> {FROZEN / 'evidence.jsonl'}; {len(flagged)} flagged -> {OUT / 'flagged.json'}")


if __name__ == "__main__":
    main()

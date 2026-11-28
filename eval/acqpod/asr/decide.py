"""The ASR adoption rule (rule 1), fixed before the experiments (27-episode totals).

Adopt when WER drops >= 0.3 points OR >= 2 more unique proper nouns are found, AND nothing gets worse
beyond the tolerances: WER rises < 0.2 points, <= 1 fewer proper noun, 0 fewer answer keywords.
"""
from dataclasses import dataclass, field


@dataclass
class Decision:
    adopt: bool
    reasons: list[str] = field(default_factory=list)


def decide(baseline_total: dict, candidate_total: dict) -> Decision:
    # compare in percentage points, rounded to 4 places so 0.3 does not become 0.29999
    wer_drop = round((baseline_total["wer"] - candidate_total["wer"]) * 100, 4)
    pn_gain = candidate_total["pn_found"] - baseline_total["pn_found"]
    kw_gain = candidate_total["kw_found"] - baseline_total["kw_found"]

    gains, harms = [], []
    if wer_drop >= 0.3:
        gains.append(f"WER 下降 {wer_drop:.2f} 個百分點（≥ 0.3）")
    if pn_gain >= 2:
        gains.append(f"專有名詞多對 {pn_gain} 個（≥ 2）")
    if -wer_drop >= 0.2:
        harms.append(f"WER 上升 {-wer_drop:.2f} 個百分點（需 < 0.2）")
    if pn_gain <= -2:
        harms.append(f"專有名詞少對 {-pn_gain} 個（需 ≤ 1）")
    if kw_gain < 0:
        harms.append(f"答案關鍵詞少對 {-kw_gain} 個（需 0）")
    if not gains:
        gains_missing = [f"WER 變化 {-wer_drop:+.2f} 個百分點、專有名詞 {pn_gain:+d}，未達採用門檻"]
        return Decision(False, gains_missing + harms)
    return Decision(not harms, gains + harms)

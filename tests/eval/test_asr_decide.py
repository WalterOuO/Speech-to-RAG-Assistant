from eval.acqpod.asr.decide import decide

B = {"wer": 0.1200, "pn_found": 300, "kw_found": 40}


def test_adopt_on_wer_drop_of_0_3_points():
    assert decide(B, {**B, "wer": 0.1170}).adopt is True


def test_reject_wer_drop_below_0_3_points():
    assert decide(B, {**B, "wer": 0.1172}).adopt is False


def test_adopt_on_two_more_proper_nouns():
    assert decide(B, {**B, "pn_found": 302}).adopt is True


def test_reject_when_any_keyword_is_lost():
    assert decide(B, {"wer": 0.1100, "pn_found": 305, "kw_found": 39}).adopt is False


def test_reject_when_wer_rises_0_2_points_even_with_proper_noun_gain():
    assert decide(B, {**B, "wer": 0.1220, "pn_found": 305}).adopt is False


def test_allow_one_proper_noun_loss_when_wer_improves():
    assert decide(B, {**B, "wer": 0.1160, "pn_found": 299}).adopt is True


def test_reject_two_proper_noun_losses():
    assert decide(B, {**B, "wer": 0.1160, "pn_found": 298}).adopt is False

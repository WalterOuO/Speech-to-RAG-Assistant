from eval.acqpod.retrieval.latency import MAX_MEAN_S, summary, time_reranks


def test_only_the_rerank_call_is_timed():
    ticks = iter([0.0, 1.5, 10.0, 10.5])
    calls = []
    seconds = time_reranks(["a", "b"], lambda q: [q], lambda q, docs: calls.append((q, docs)),
                           clock=lambda: next(ticks))
    assert seconds == [1.5, 0.5] and calls == [("a", ["a"]), ("b", ["b"])]


def test_summary():
    s = summary("m", [1.0] * 9 + [3.0])
    assert s["mean_s"] == 1.2 and s["p90_s"] == 3.0 and s["n"] == 10 and s["max_mean_s"] == MAX_MEAN_S == 2.0

from pathlib import Path

import yaml


def test_compose_worker_runs_one_task_with_gpu():
    # two uploads at once must not run two transcriptions on the 8 GB GPU
    w = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))["services"]["worker"]
    assert "--concurrency=1" in w["command"]
    dev = w["deploy"]["resources"]["reservations"]["devices"][0]
    assert dev["driver"] == "nvidia" and dev["capabilities"] == ["gpu"]
    assert w["deploy"]["resources"]["limits"]["memory"] == "6G"


def test_compose_web_has_room_for_the_reranker():
    # measured 2026-11-30 with V4 defaults: 1.5G is OOM-killed on a 512-token rerank, peak ~1.6 GB
    web = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))["services"]["web"]
    assert web["deploy"]["resources"]["limits"]["memory"] == "3G"

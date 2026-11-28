from pathlib import Path

import yaml


def test_compose_worker_runs_one_task_with_gpu():
    # two uploads at once must not run two transcriptions on the 8 GB GPU
    w = yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))["services"]["worker"]
    assert "--concurrency=1" in w["command"]
    dev = w["deploy"]["resources"]["reservations"]["devices"][0]
    assert dev["driver"] == "nvidia" and dev["capabilities"] == ["gpu"]
    assert w["deploy"]["resources"]["limits"]["memory"] == "6G"

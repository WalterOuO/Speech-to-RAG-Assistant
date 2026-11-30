import tomllib
from pathlib import Path

import yaml


def services():
    return yaml.safe_load(Path("docker-compose.yml").read_text(encoding="utf-8"))["services"]


def limit(name):
    return services()[name]["deploy"]["resources"]["limits"]["memory"]


def test_compose_worker_runs_one_task_with_gpu():
    # two uploads at once must not run two transcriptions on the 8 GB GPU
    w = services()["worker"]
    assert "--concurrency=1" in w["command"]
    dev = w["deploy"]["resources"]["reservations"]["devices"][0]
    assert dev["driver"] == "nvidia" and dev["capabilities"] == ["gpu"]


def test_compose_worker_fits_the_longest_allowed_audio():
    # measured: anon peak = 0.2 GB + 1.06 GB per hour; the 4.29 h episode peaked at 5.1 GB under 7G
    assert limit("worker") == "7G"


def test_compose_web_has_room_for_the_reranker():
    # measured 2026-11-30 with V4 defaults: 1.5G is OOM-killed on a 512-token rerank, peak ~1.6 GB
    assert limit("web") == "3G"


def test_compose_frontend_is_capped():
    # Streamlit holds a 500 MB upload in memory and requests builds a second copy to send it
    assert limit("frontend") == "2G"


def test_compose_limits_fit_the_wsl2_share():
    # WSL2 gets about half of the 32 GB host (~15.8 GB); leave ~15% headroom
    gb = {"M": 1 / 1024, "G": 1}
    total = sum(float(v[:-1]) * gb[v[-1]] for v in (limit(s) for s in ("redis", "qdrant", "web", "worker", "frontend")))
    assert total == 13.5


def test_streamlit_accepts_uploads_up_to_500_mb():
    cfg = tomllib.loads(Path(".streamlit/config.toml").read_text(encoding="utf-8"))
    assert cfg["server"]["maxUploadSize"] == 500

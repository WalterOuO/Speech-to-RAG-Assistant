from app.config import settings


def test_settings_defaults():
    assert settings.ASR_MODEL == "large-v3-turbo"
    assert settings.ASR_BATCH_SIZE == 16
    assert "BGE" in settings.EMBEDDING_MODEL or "bge" in settings.EMBEDDING_MODEL


def test_retrieval_defaults_are_retrieval_opt():
    # retrieval_opt = V4 (step 4): the product runs exactly the settings that were evaluated
    from app.config import Settings
    from eval.acqpod.retrieval.variants import VARIANTS
    s = Settings(_env_file=None)
    assert {key: getattr(s, key) for key in VARIANTS["v4"]} == VARIANTS["v4"]


def test_settings_env_override(monkeypatch):
    # We test the class itself since the singleton 'settings' is already instantiated
    from app.config import Settings
    monkeypatch.setenv("ASR_MODEL", "medium")
    assert Settings().ASR_MODEL == "medium"

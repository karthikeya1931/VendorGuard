from vendorguard.config import load_local
from vendorguard.semantic import Settings
import os


def test_local_key_alias(tmp_path, monkeypatch):
    for name in ("GROQ_API_KEY", "LLM_API_KEY", "LLM_ENABLED", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / ".env"
    path.write_text("GROQ_API_KEY='example-only'", encoding="utf-8-sig")
    assert load_local(path)
    assert os.environ["LLM_API_KEY"] == "example-only"
    assert not Settings().enabled
    monkeypatch.setenv("LLM_API_KEY", "explicit")
    assert load_local(path)
    assert os.environ["LLM_API_KEY"] == "explicit"

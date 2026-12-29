import os
from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest
from vendorguard.public_demo import Meter, safe_environment, shared_meter


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    defaults = {
        "DB_PATH": str(tmp_path / "unused.db"),
        "LLM_ENABLED": "false",
        "EMAIL_ENABLED": "false",
        "LLM_MAX_CALLS": "3",
        "MAX_PDF_BYTES": "5242880",
        "MAX_PDF_PAGES": "5",
        "LLM_MODEL": "openai/gpt-oss-20b",
        "LLM_API_KEY": "",
    }
    for key, default in defaults.items():
        monkeypatch.setenv(key, os.environ.get(key, default))
    shared_meter.clear()
    yield
    shared_meter.clear()


@pytest.mark.parametrize(
    "size,pages", [("5242880", "5"), ("99999999", "99"), ("100", "1")]
)
def test_public_limits_cannot_enable_paid_services(monkeypatch, size, pages):
    for key, value in {
        "LLM_ENABLED": "true",
        "EMAIL_ENABLED": "true",
        "LLM_MAX_CALLS": "6",
        "MAX_PDF_BYTES": size,
        "MAX_PDF_PAGES": pages,
    }.items():
        monkeypatch.setenv(key, value)
    safe_environment()
    assert os.environ["LLM_ENABLED"] == os.environ["EMAIL_ENABLED"] == "false"
    assert os.environ["LLM_MAX_CALLS"] == "0"
    assert int(os.environ["MAX_PDF_BYTES"]) <= 5242880
    assert int(os.environ["MAX_PDF_PAGES"]) <= 5


def test_meter_is_bounded_and_window_recovers():
    meter = Meter()
    assert meter.allow(2, 60, lambda: 0)
    assert meter.allow(2, 60, lambda: 1)
    assert not meter.allow(2, 60, lambda: 2)
    assert meter.allow(2, 60, lambda: 61)
    assert len(meter.events) == 1


def test_shared_meter_is_shared_but_not_cross_purpose():
    shared_meter.clear()
    assert shared_meter("login") is shared_meter("login")
    assert shared_meter("login") is not shared_meter("reruns")
    shared_meter.clear()


def test_cloud_gate_and_real_application_handoff(tmp_path, monkeypatch):
    shared_meter.clear()
    monkeypatch.setenv("DB_PATH", str(tmp_path / "cloud.db"))
    monkeypatch.setenv("PUBLIC_DEMO_ACCESS_CODE", "unit-review-code-only-not-real-0001")
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", "unit-proc-code-only-not-real-0002")
    monkeypatch.setenv("LLM_ENABLED", "true")
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    app = AppTest.from_file(
        "community_cloud/streamlit_app.py", default_timeout=30
    ).run()
    assert not app.exception and not (tmp_path / "cloud.db").exists()
    assert not app.radio
    app.text_input[0].set_value("wrong")
    app.button[0].click().run()
    assert app.error and not app.radio
    app.text_input[0].set_value("unit-review-code-only-not-real-0001")
    app.button[0].click().run()
    assert not app.exception
    assert any(r.label == "Workspace" for r in app.radio)
    assert os.environ["LLM_ENABLED"] == os.environ["EMAIL_ENABLED"] == "false"
    assert not (tmp_path / "cloud.db").exists()
    shared_meter.clear()


@pytest.mark.parametrize(
    "review,proc",
    [
        ("", ""),
        ("weak", ""),
        ("a" * 24, "a" * 24),
        ("REPLACE_WITH_A_PRIVATE_RANDOM_REVIEW_CODE", ""),
        ("a" * 24, "CHANGE_THIS_PROCUREMENT_CODE"),
        ("界" * 24, "界" * 24),
    ],
)
def test_bad_config_fails_closed(monkeypatch, review, proc):
    monkeypatch.setenv("PUBLIC_DEMO_ACCESS_CODE", review)
    monkeypatch.setenv("PROCUREMENT_ACCESS_CODE", proc)
    app = AppTest.from_file("community_cloud/streamlit_app.py").run()
    assert app.error and not app.radio and not app.exception


def test_cloud_dependency_file_reuses_hash_lock():
    text = Path("community_cloud/requirements.txt").read_text()
    assert "--require-hashes" in text and "../requirements.lock" in text

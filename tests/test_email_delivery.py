from contextlib import closing
import sqlite3
import pytest
from vendorguard import email_delivery as mail, portal
from vendorguard.database import connect
from tests.test_m4 import draft
from tests.test_m3 import rows


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / "email.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("LLM_ENABLED", "false")
    return path


@pytest.fixture
def smtp(monkeypatch):
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    monkeypatch.setenv("SMTP_HOST", "smtp.test.invalid")
    monkeypatch.setenv("SMTP_FROM", "procurement@test.invalid")
    monkeypatch.setenv("SMTP_USERNAME", "unit-user")
    monkeypatch.setenv("SMTP_PASSWORD", "unit-password")
    monkeypatch.setenv("SMTP_SECURITY", "starttls")
    sent = []
    monkeypatch.setattr(
        mail,
        "smtp_send",
        lambda message, cfg: (sent.append(message) or ("accepted", None)),
    )
    return sent


def test_mail_after_commit_and_retry_dedup(db, smtp, monkeypatch):
    review = draft()
    values = review["form"] | {"email": "vendor@inbox.local"}
    observed = []

    def sender(message, cfg):
        assert rows(db, "SELECT count(*) FROM runs") == [(1,)]
        assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]
        with closing(connect(db)) as con:
            con.execute("BEGIN IMMEDIATE")
            con.rollback()
        observed.append(message)
        return "accepted", None

    monkeypatch.setattr(mail, "smtp_send", sender)
    result = portal.submit(review, values, True)
    assert result.status == "APPROVED" and len(observed) == 1
    body = observed[0].get_body(preferencelist=("plain",)).get_content()
    assert result.application_id in body and "APPROVED" in body
    assert review["resume_token"] not in body
    assert "000000000101" not in body
    persisted = rows(db, "SELECT body,status,attempts FROM email_outbox")[0]
    assert review["resume_token"] not in persisted[0]
    assert persisted[1:] == ("accepted", 1)
    assert portal.submit(review, values, True).replayed and len(observed) == 1


def test_pending_mail_has_correction_instructions(db, smtp):
    review = draft("C1")
    result = portal.submit(
        review, review["form"] | {"email": "vendor@inbox.local"}, True
    )
    assert result.status == "PENDING"
    assert (
        "corrected corporate PAN"
        in smtp[0].get_body(preferencelist=("plain",)).get_content()
    )
    assert (
        result.application_id
        in smtp[0].get_body(preferencelist=("plain",)).get_content()
    )


@pytest.mark.parametrize("state", ["failed", "unknown"])
def test_mail_failure_does_not_change_decision(db, smtp, monkeypatch, state):
    attempts = []
    monkeypatch.setattr(
        mail,
        "smtp_send",
        lambda *args: (attempts.append(1) or (state, "SyntheticFailure")),
    )
    review = draft()
    values = review["form"] | {"email": "vendor@inbox.local"}
    result = portal.submit(review, values, True)
    assert result.status == "APPROVED"
    assert mail.delivery(db, result.run_id)["status"] == state
    portal.submit(review, values, True)
    assert attempts == [1]
    assert rows(db, "SELECT count(*) FROM vendor_master") == [(1,)]


def test_no_configuration_and_later_setup(db, smtp, monkeypatch):
    monkeypatch.setenv("EMAIL_ENABLED", "false")
    review = draft()
    result = portal.submit(
        review, review["form"] | {"email": "vendor@inbox.local"}, True
    )
    assert mail.delivery(db, result.run_id)["status"] == "not_configured" and not smtp
    monkeypatch.setenv("EMAIL_ENABLED", "true")
    assert (
        mail.dispatch(db, result.run_id, review["resume_token"])["status"] == "accepted"
    )
    assert len(smtp) == 1


def test_synthetic_email_not_sent(db, smtp):
    review = draft()
    result = portal.submit(review, review["form"], True)
    assert mail.delivery(db, result.run_id)["status"] == "demo_address"
    assert not smtp


def test_rolled_back_verification_has_no_email(db, smtp):
    review = draft()
    with closing(connect(db)) as con, con:
        con.execute(
            "CREATE TRIGGER stop BEFORE INSERT ON vendor_master BEGIN SELECT RAISE(ABORT,'test'); END"
        )
    with pytest.raises(sqlite3.Error):
        portal.submit(review, review["form"] | {"email": "vendor@inbox.local"}, True)
    assert rows(db, "SELECT count(*) FROM email_outbox") == [(0,)]
    assert not smtp


@pytest.mark.parametrize(
    "phase,expected",
    [("success", "accepted"), ("send", "unknown"), ("login", "failed")],
)
def test_smtp_transport(monkeypatch, phase, expected):
    events = []

    class Server:
        def __init__(self, *args, **kwargs):
            events.append("connect")

        def ehlo(self):
            events.append("ehlo")

        def starttls(self, **kwargs):
            events.append("tls")

        def login(self, *args):
            events.append("login")
            if phase == "login":
                raise mail.smtplib.SMTPAuthenticationError(535, b"test")

        def send_message(self, message):
            events.append("send")
            if phase == "send":
                raise OSError("test")
            return {}

        def close(self):
            events.append("close")

    monkeypatch.setattr(mail.smtplib, "SMTP", Server)
    from email.message import EmailMessage

    state, _ = mail.smtp_send(
        EmailMessage(),
        {
            "security": "starttls",
            "host": "test",
            "port": 587,
            "timeout": 2,
            "user": "unit",
            "password": "unit",
        },
    )
    assert state == expected
    assert events.index("tls") < events.index("login")

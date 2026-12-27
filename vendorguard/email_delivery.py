"""Post-commit SMTP delivery. Accepted by SMTP is not proof of inbox delivery."""

import os
import smtplib
import ssl
from contextlib import closing
from email.message import EmailMessage
from pathlib import Path
from .contact import EMAIL
from .database import connect, now


def enqueue(
    db,
    run_id: str,
    recipient: str,
    application_id: str,
    version: int,
    status: str,
    message: str,
):
    # Never persist raw resume tokens, attachments or bank details in the outbox.
    subject = f"VendorGuard: {status} — application {application_id}"
    body = (
        f"Your VendorGuard application has been processed.\n\nApplication reference: {application_id}\n"
        f"Version: {version}\nStatus: {status}\n\n{message}\n\n"
        "To track or correct this application, open VendorGuard and choose "
        "'Track or correct existing application'. Paste your application reference "
        "and private resume token. For corrections, replace only the requested PDFs.\n\n"
        "This is a synthetic-data demonstration, not payment authorization."
    )
    stamp = now()
    db.execute(
        "INSERT OR IGNORE INTO email_outbox VALUES(?,?,?,?,?,0,NULL,?,?)",
        (run_id, recipient, subject, body, "pending", stamp, stamp),
    )


def configuration() -> dict:
    security = os.getenv("SMTP_SECURITY", "starttls").lower()
    return {
        "enabled": os.getenv("EMAIL_ENABLED", "false").lower() == "true",
        "host": os.getenv("SMTP_HOST", ""),
        "port": int(os.getenv("SMTP_PORT", "465" if security == "ssl" else "587")),
        "security": security,
        "sender": os.getenv("SMTP_FROM", ""),
        "user": os.getenv("SMTP_USERNAME", ""),
        "password": os.getenv("SMTP_PASSWORD", ""),
        "timeout": min(20, max(2, float(os.getenv("SMTP_TIMEOUT_SECONDS", "10")))),
    }


def smtp_send(message: EmailMessage, cfg: dict) -> tuple[str, str | None]:
    server = None
    started = False
    try:
        context = ssl.create_default_context()
        if cfg["security"] == "ssl":
            server = smtplib.SMTP_SSL(
                cfg["host"], cfg["port"], timeout=cfg["timeout"], context=context
            )
        else:
            server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=cfg["timeout"])
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
        if cfg["user"]:
            server.login(cfg["user"], cfg["password"])
        started = True
        refused = server.send_message(message)
        if refused:
            return "failed", "RecipientRefused"
        return "accepted", None
    except (
        smtplib.SMTPRecipientsRefused,
        smtplib.SMTPSenderRefused,
        smtplib.SMTPDataError,
    ) as exc:
        return "failed", type(exc).__name__
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        return ("unknown" if started else "failed"), type(exc).__name__
    finally:
        if server is not None:
            try:
                server.close()
            except OSError:
                pass


def delivery(path: Path, run_id: str) -> dict:
    with closing(connect(path)) as db:
        row = db.execute(
            "SELECT status,attempts,error_category FROM email_outbox WHERE run_id=?",
            (run_id,),
        ).fetchone()
    return (
        dict(zip(("status", "attempts", "error_category"), row))
        if row
        else {"status": "not_requested", "attempts": 0, "error_category": None}
    )


def dispatch(
    path: Path, run_id: str, resume_token: str | None = None, *, sender=None
) -> dict:
    cfg = configuration()
    if resume_token:
        from .access import authorize

        with closing(connect(path)) as db:
            app = db.execute(
                "SELECT application_id FROM runs WHERE run_id=?", (run_id,)
            ).fetchone()
        if app:
            authorize(path, app[0], resume_token)
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT recipient,subject,body,status FROM email_outbox WHERE run_id=?",
            (run_id,),
        ).fetchone()
        if not row:
            return {"status": "not_requested", "attempts": 0, "error_category": None}
        recipient, subject, body, state = row
        if state not in {"pending", "not_configured"}:
            return delivery(path, run_id)
        domain = recipient.rsplit("@", 1)[-1].lower()
        if (
            not EMAIL.fullmatch(recipient)
            or domain.endswith((".example", ".invalid", ".test"))
            or domain in {"example.com", "example.org", "example.net"}
        ):
            db.execute(
                "UPDATE email_outbox SET status='demo_address',updated_utc=? WHERE run_id=?",
                (now(), run_id),
            )
            return {"status": "demo_address", "attempts": 0, "error_category": None}
        if (
            not cfg["enabled"]
            or not cfg["host"]
            or not EMAIL.fullmatch(cfg["sender"])
            or cfg["security"] not in {"ssl", "starttls"}
        ):
            db.execute(
                "UPDATE email_outbox SET status='not_configured',updated_utc=? WHERE run_id=?",
                (now(), run_id),
            )
            return {"status": "not_configured", "attempts": 0, "error_category": None}
        if resume_token:
            body += (
                "\n\nPrivate resume token: "
                + resume_token
                + "\nKeep this token private; it grants access to your application."
            )
        portal_url = os.getenv("VENDORGUARD_URL", "").strip()
        if portal_url.startswith(
            ("https://", "http://127.0.0.1:", "http://localhost:")
        ):
            body += "\n\nVendorGuard portal: " + portal_url
        message = EmailMessage()
        message["From"] = cfg["sender"]
        message["To"] = recipient
        message["Subject"] = subject
        message["Message-ID"] = "<" + run_id + "@vendorguard.local>"
        message.set_content(body)
        db.execute(
            "UPDATE email_outbox SET status='sending',attempts=attempts+1,updated_utc=? WHERE run_id=?",
            (now(), run_id),
        )
    # No SQLite write lock is held while connecting to SMTP.
    state, error = (sender or smtp_send)(message, cfg)
    with closing(connect(path)) as db, db:
        db.execute(
            "UPDATE email_outbox SET status=?,error_category=?,updated_utc=? WHERE run_id=?",
            (state, error, now(), run_id),
        )
    return delivery(path, run_id)

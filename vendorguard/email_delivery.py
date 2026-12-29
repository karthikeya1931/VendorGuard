"""Post-commit SMTP delivery. Accepted by SMTP is not proof of inbox delivery."""

import os
from html import escape
from urllib.parse import urlsplit, urlunsplit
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
    *,
    issues=(),
    contact_name="Vendor",
    corrected=False,
):
    # Never persist raw resume tokens, attachments or bank details in the outbox.
    from .presentation import status_view

    view = status_view(status, issues)
    event = "Corrected application received ? " if corrected else ""
    subject = f"VendorGuard: {event}{view['title']} ? application {application_id}"
    body = (
        f"Hello {contact_name},\n\n{event}{view['message']}\n\n"
        f"Application reference: {application_id}\nStatus: {view['title']} ({status})\n\n"
        + "\n".join(view["actions"])
        + "\n"
        + view["action"]
        + "\n\nTo track your application, choose 'Track or correct existing application' in VendorGuard. "
        "Use your saved reference and private resume token."
    )
    contact = os.getenv("PROCUREMENT_CONTACT_EMAIL", "").strip()
    if contact and EMAIL.fullmatch(contact):
        body += "\nProcurement contact: " + contact
    body += "\n\nSynthetic-data demonstration; not payment authorization."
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
        "sender": os.getenv("EMAIL_FROM") or os.getenv("SMTP_FROM", ""),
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
        attempt = db.execute(
            "SELECT attempts FROM email_outbox WHERE run_id=?", (run_id,)
        ).fetchone()[0]
        if attempt >= 3:
            return delivery(path, run_id)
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
            or not cfg["user"]
            or not cfg["password"]
            or cfg["security"] not in {"ssl", "starttls"}
        ):
            db.execute(
                "UPDATE email_outbox SET status='not_configured',updated_utc=? WHERE run_id=?",
                (now(), run_id),
            )
            return {"status": "not_configured", "attempts": 0, "error_category": None}
        portal_url = (
            os.getenv("PUBLIC_APP_URL") or os.getenv("VENDORGUARD_URL", "")
        ).strip()
        if portal_url.startswith(
            ("https://", "http://127.0.0.1:", "http://localhost:")
        ):
            parts = urlsplit(portal_url)
            if not parts.username and not parts.password:
                body += "\n\nVendorGuard portal: " + urlunsplit(
                    (parts.scheme, parts.netloc, parts.path, "", "")
                )
        message = EmailMessage()
        message["From"] = cfg["sender"]
        message["To"] = recipient
        message["Subject"] = subject
        message["Message-ID"] = "<" + run_id + "@vendorguard.local>"
        message.set_content(body)
        message.add_alternative(
            "<html><body><h2>VendorGuard application update</h2><p>"
            + escape(body).replace("\n", "<br>")
            + "</p></body></html>",
            subtype="html",
        )
        db.execute(
            "UPDATE email_outbox SET status='sending',attempts=attempts+1,updated_utc=? WHERE run_id=?",
            (now(), run_id),
        )
        db.execute(
            "INSERT INTO email_attempts(run_id,attempt,started_utc,state) VALUES(?,?,?,?)",
            (run_id, attempt + 1, now(), "sending"),
        )
    # No SQLite write lock is held while connecting to SMTP.
    try:
        state, error = (sender or smtp_send)(message, cfg)
    except Exception:
        # A transport integration failure cannot undo the committed business decision.
        state, error = "unknown", "TransportFailure"
    if state not in {"accepted", "failed", "unknown"}:
        state, error = "unknown", "InvalidTransportState"
    error = (
        error
        if error in {"RecipientRefused", "TransportFailure", "InvalidTransportState"}
        or (error and error.isidentifier() and len(error) < 80)
        else None
    )
    with closing(connect(path)) as db, db:
        db.execute(
            "UPDATE email_outbox SET status=?,error_category=?,updated_utc=? WHERE run_id=?",
            (state, error, now(), run_id),
        )
        db.execute(
            "UPDATE email_attempts SET state=?,error_category=?,completed_utc=? WHERE run_id=? AND attempt=?",
            (state, error, now(), run_id, attempt + 1),
        )
    return delivery(path, run_id)


def retry(path, run_id, code):
    """Explicit authorized retry; uncertain or accepted sends are never resent."""
    from .access import procurement

    if not procurement(code):
        raise PermissionError("Procurement authorization required")
    with closing(connect(path)) as db, db:
        db.execute(
            "UPDATE email_outbox SET status='pending',updated_utc=? WHERE run_id=? AND status IN ('failed','not_configured') AND attempts<3",
            (now(), run_id),
        )
    return dispatch(path, run_id)


def audit(path, code):
    from .access import procurement

    if not procurement(code):
        raise PermissionError("Procurement authorization required")
    with closing(connect(path)) as db:
        rows = db.execute(
            "SELECT run_id,status,attempts,error_category,updated_utc FROM email_outbox ORDER BY updated_utc DESC"
        ).fetchall()
        attempts = db.execute(
            "SELECT run_id,attempt,started_utc,completed_utc,state,error_category FROM email_attempts ORDER BY started_utc DESC"
        ).fetchall()
    return rows, attempts

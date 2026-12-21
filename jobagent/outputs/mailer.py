from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


def _write_draft(to: str, subject: str, body: str) -> str:
    """Save a ready-to-send copy so missing SMTP credentials never lose the digest."""
    draft_path = Path(os.environ.get("EMAIL_DRAFT_PATH", "outputs/draft_email.txt"))
    draft_path.parent.mkdir(parents=True, exist_ok=True)
    user = os.environ.get("GMAIL_USER", "")
    content = f"From: {user or '[configure GMAIL_USER]'}\nTo: {to}\nSubject: {subject}\n\n{body}\n"
    draft_path.write_text(content, encoding="utf-8")
    print(f"email draft saved: {draft_path}")
    return str(draft_path)


def send(to: str, subject: str, body: str) -> bool:
    user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
    if not user or not pw:
        print("email skipped: GMAIL_USER / GMAIL_APP_PASSWORD not set")
        _write_draft(to, subject, body)
        return False

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, to, subject
    msg.set_content(body)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
            smtp.login(user, pw)
            smtp.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError, TimeoutError) as exc:
        print(f"email send failed: {type(exc).__name__}: {exc}")
        _write_draft(to, subject, body)
        return False

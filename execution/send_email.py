"""Send an email via Resend (preferred) or SMTP (fallback).

    python execution/send_email.py --to a@example.com --subject "Hi" --body "Hello"
    python execution/send_email.py --to a@example.com --subject "Report" \
        --body "<h1>Done</h1>" --html

Resend is tried first because it works identically from a laptop and from
Modal. SMTP is the fallback for anyone who'd rather not add another vendor —
Gmail requires an App Password there, not the account password.
"""

from __future__ import annotations

import argparse
import smtplib
from email.message import EmailMessage
from typing import Any

from common import ExecutionError, emit, env, fail


def _send_via_resend(
    to: list[str], subject: str, body: str, html: bool, sender: str
) -> dict[str, Any]:
    import requests

    payload = {
        "from": sender,
        "to": to,
        "subject": subject,
        ("html" if html else "text"): body,
    }
    response = requests.post(
        "https://api.resend.com/emails",
        headers={"Authorization": f"Bearer {env('RESEND_API_KEY')}"},
        json=payload,
        timeout=30,
    )
    if response.status_code >= 400:
        raise ExecutionError(
            f"Resend rejected the message ({response.status_code}): {response.text}",
            code="resend_error",
        )
    return {"provider": "resend", "id": response.json().get("id")}


def _send_via_smtp(
    to: list[str], subject: str, body: str, html: bool, sender: str
) -> dict[str, Any]:
    host, user, password = (
        env("SMTP_HOST"),
        env("SMTP_USER"),
        env("SMTP_PASSWORD"),
    )
    port = int(env("SMTP_PORT") or 587)

    message = EmailMessage()
    message["From"] = sender
    message["To"] = ", ".join(to)
    message["Subject"] = subject
    if html:
        message.set_content("This message requires an HTML-capable client.")
        message.add_alternative(body, subtype="html")
    else:
        message.set_content(body)

    try:
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(message)
    except smtplib.SMTPAuthenticationError as exc:
        raise ExecutionError(
            "SMTP authentication failed. For Gmail this must be an App Password "
            f"(not your account password): {exc}",
            code="smtp_auth_failed",
        ) from exc
    except Exception as exc:
        raise ExecutionError(f"SMTP send failed: {exc}", code="smtp_error") from exc

    return {"provider": "smtp", "host": host}


def send_email(
    to: str | list[str], subject: str, body: str, html: bool = False
) -> dict[str, Any]:
    recipients = [to] if isinstance(to, str) else list(to)
    recipients = [r.strip() for r in recipients if r and r.strip()]
    if not recipients:
        raise ExecutionError("No recipient addresses given.", code="no_recipients")

    sender = env("EMAIL_FROM") or env("SMTP_USER")
    if not sender:
        raise ExecutionError(
            "Set EMAIL_FROM (or SMTP_USER) in .env so the message has a From address.",
            code="no_sender",
        )

    if env("RESEND_API_KEY"):
        result = _send_via_resend(recipients, subject, body, html, sender)
    elif env("SMTP_HOST") and env("SMTP_USER") and env("SMTP_PASSWORD"):
        result = _send_via_smtp(recipients, subject, body, html, sender)
    else:
        raise ExecutionError(
            "No email transport configured. Set RESEND_API_KEY, or all of "
            "SMTP_HOST / SMTP_USER / SMTP_PASSWORD, in .env.",
            code="no_email_transport",
        )

    return {**result, "to": recipients, "subject": subject, "from": sender}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--to", required=True, help="Comma-separated recipients")
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body", required=True)
    parser.add_argument("--html", action="store_true", help="Send body as HTML")
    args = parser.parse_args()

    try:
        emit(send_email(args.to.split(","), args.subject, args.body, args.html))
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)


if __name__ == "__main__":
    main()

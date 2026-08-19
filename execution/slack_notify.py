"""Post a message to Slack via an incoming webhook.

    python execution/slack_notify.py --text "Deploy finished"

Used by modal_webhook.py to stream webhook activity. Notifications are
best-effort: if SLACK_WEBHOOK_URL is unset or Slack is down, post_slack()
returns False rather than raising, so a logging failure never takes down the
work it was reporting on.
"""

from __future__ import annotations

import argparse

from common import emit, env, fail


def post_slack(text: str, context: str | None = None) -> bool:
    """Post to Slack. Returns True if delivered, False otherwise."""
    url = env("SLACK_WEBHOOK_URL")
    if not url:
        return False

    import requests

    body = f"*{context}*\n{text}" if context else text
    try:
        response = requests.post(url, json={"text": body}, timeout=10)
        return response.status_code < 400
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text", required=True)
    parser.add_argument("--context", help="Bolded prefix line")
    args = parser.parse_args()

    if not env("SLACK_WEBHOOK_URL"):
        fail(
            "SLACK_WEBHOOK_URL is not set in .env — nothing to post to.",
            code="no_slack_webhook",
        )

    delivered = post_slack(args.text, args.context)
    if not delivered:
        fail("Slack rejected the message or was unreachable.", code="slack_failed")
    emit({"delivered": True})


if __name__ == "__main__":
    main()

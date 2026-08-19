"""Google API credentials, resolved for both local dev and cloud execution.

Resolution order:
  1. GOOGLE_SERVICE_ACCOUNT_JSON  — inline JSON. Use this in Modal/cloud, where
     no browser exists to complete an OAuth flow.
  2. token.json                   — cached OAuth credentials, auto-refreshed.
  3. credentials.json             — runs the browser OAuth flow, then writes
     token.json so step 2 handles every later run.

Run this file directly to perform the one-time local OAuth setup:
    python execution/google_auth.py
"""

from __future__ import annotations

import json

from common import PROJECT_ROOT, ExecutionError, emit, env, fail

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/presentations",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/calendar.readonly",
]


def get_credentials(scopes: list[str] | None = None):
    scopes = scopes or SCOPES

    inline = env("GOOGLE_SERVICE_ACCOUNT_JSON")
    if inline:
        from google.oauth2 import service_account

        try:
            info = json.loads(inline)
        except json.JSONDecodeError as exc:
            raise ExecutionError(
                f"GOOGLE_SERVICE_ACCOUNT_JSON is not valid JSON: {exc}. "
                "Paste the whole service-account key file as a single line.",
                code="bad_service_account_json",
            ) from exc
        return service_account.Credentials.from_service_account_info(
            info, scopes=scopes
        )

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token_file = PROJECT_ROOT / (env("GOOGLE_TOKEN_FILE") or "token.json")
    creds_file = PROJECT_ROOT / (env("GOOGLE_CREDENTIALS_FILE") or "credentials.json")

    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), scopes)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_file.write_text(creds.to_json(), encoding="utf-8")
        return creds

    if not creds_file.exists():
        raise ExecutionError(
            f"No Google credentials found. Either set GOOGLE_SERVICE_ACCOUNT_JSON "
            f"in .env, or download an OAuth client file to {creds_file}.",
            code="no_google_credentials",
        )

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_secrets_file(str(creds_file), scopes)
    creds = flow.run_local_server(port=0)
    token_file.write_text(creds.to_json(), encoding="utf-8")
    return creds


def sheets_service():
    from googleapiclient.discovery import build

    return build("sheets", "v4", credentials=get_credentials(), cache_discovery=False)


def slides_service():
    from googleapiclient.discovery import build

    return build(
        "slides", "v1", credentials=get_credentials(), cache_discovery=False
    )


def drive_service():
    from googleapiclient.discovery import build

    return build("drive", "v3", credentials=get_credentials(), cache_discovery=False)


def calendar_service():
    from googleapiclient.discovery import build

    return build(
        "calendar", "v3", credentials=get_credentials(), cache_discovery=False
    )


if __name__ == "__main__":
    try:
        creds = get_credentials()
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)
    emit(
        {
            "authenticated": True,
            "type": type(creds).__module__,
            "scopes": SCOPES,
        }
    )

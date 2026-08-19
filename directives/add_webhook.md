# Directive: Add a webhook

## Goal

Expose a new directive as an HTTP endpoint on Modal, scoped to only the tools it
actually needs.

## Inputs

| Input | Required | Notes |
|---|---|---|
| Trigger description | yes | What the user said should happen, and on what event |
| `slug` | yes | URL-safe, kebab-case. Derive from the description if not given. |
| Tools | yes | Subset of `send_email`, `read_sheet`, `update_sheet` |

## Steps

### 1. Write the directive

Copy `directives/_template.md` to `directives/<name>.md` and fill it in. This is
the whole spec the model gets at runtime, so be concrete: name the sheet IDs and
recipients it should use, or say explicitly that they arrive in the POST payload.

### 2. Register it

Add an entry to `execution/webhooks.json`:

```json
{
  "slug": "daily-digest",
  "directive": "daily_digest.md",
  "description": "Emails yesterday's signups every morning",
  "tools": ["read_sheet", "send_email"]
}
```

`tools` is a security boundary, not a hint. List the minimum — a webhook without
`send_email` cannot email anyone regardless of what its payload asks for.

**Optional — `defaults`.** The model sees only the POST payload, never the
environment. If a webhook must work with an empty payload (anything scheduled),
map its payload keys to env vars:

```json
"defaults": { "to": "SHUTDOWN_EMAIL_TO", "sheet_id": "OPEN_ITEMS_SHEET_ID" }
```

Resolved at request time; an explicit payload value always wins. Env vars that
are unset or blank are omitted entirely rather than passed as `""` — so a
directive can distinguish "not configured" from "configured as empty" and take
its own fallback path.

**Optional — a schedule.** For a webhook that should also fire on its own, add a
scheduled function in `modal_webhook.py`:

```python
@app.function(secrets=secrets, timeout=900,
              schedule=modal.Cron(SHUTDOWN_CRON, timezone=SHUTDOWN_TZ))
def scheduled_<name>():
    return _run_directive("<slug>", {})
```

The cron string and timezone are read **at deploy time**, on your machine — not
from the runtime Secret. Changing them in `.env` does nothing until you redeploy.

### 3. Deploy

```bash
modal deploy execution/modal_webhook.py
```

Modal prints the URL for each endpoint. The `directive` endpoint is shared —
webhooks are selected by query string, not by separate URLs.

### 4. Test

```bash
# Confirm registration
curl https://<user>--claude-orchestrator-list-webhooks.modal.run

# Fire it
curl -X POST "https://<user>--claude-orchestrator-directive.modal.run?slug=daily-digest" \
  -H 'Content-Type: application/json' \
  -d '{"date": "2026-08-16"}'
```

The response carries `summary` (what the model did) and `tool_calls` (what it
actually invoked). If `tool_calls` is empty but the summary claims work
happened, the directive was too vague — tighten it and redeploy.

## Output

- `directives/<name>.md`
- An entry in `execution/webhooks.json`
- A deployed endpoint, plus a Slack message per run if `SLACK_WEBHOOK_URL` is set

## Edge cases

- **Needs a tool that doesn't exist** — stop. Write and test the script in
  `execution/` first, add it to `_build_tools()` in `modal_webhook.py`, then
  register the webhook. Don't ship a webhook whose directive can't be executed.
- **`404` with a list of available slugs** — the deploy didn't pick up
  `webhooks.json`. Re-run `modal deploy`; the file is baked into the image at
  deploy time, not read live.
- **Credentials work locally but not deployed** — secrets are snapshotted from
  `.env` at deploy time. After changing a key, redeploy.
- **Google auth fails on Modal** — the OAuth flow needs a browser. Set
  `GOOGLE_SERVICE_ACCOUNT_JSON` in `.env` and share the target Sheet with the
  service account's email address.
- **Long-running directives** — endpoints are capped at 900s. Split work across
  several webhooks rather than raising the timeout.

## Learnings

**2026-08-16** — Anything read at module scope in `modal_webhook.py` (schedules,
labels) is evaluated on the deploying machine, where the runtime Secret does not
exist yet. `modal_webhook.py` therefore calls `load_dotenv()` at import. Symptom
if that regresses: a nightly job silently runs at 22:00 UTC instead of 22:00
local, with no error anywhere.

**2026-08-16** — A tool the model can call must be registered in **two** places:
`_build_tools()` in `modal_webhook.py`, and the webhook's `tools` list in
`webhooks.json`. Adding a script to `execution/` alone does not expose it. The
registry raises on an unknown name in `webhooks.json`, so a typo fails loudly at
request time rather than silently dropping the tool.

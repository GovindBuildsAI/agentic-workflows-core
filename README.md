# Agentic Workflows

A 3-layer system: **directives** say what to do, an **agent** decides how to
sequence it, **Python scripts** do the deterministic work. See `CLAUDE.md` for
the architecture and the rules the agent operates under.

## Attribution

The 3-layer operating model this project is built on — the `directives/` +
orchestration + `execution/` split, and the agent-instruction file mirrored as
`CLAUDE.md` / `AGENTS.md` / `GEMINI.md` — comes from a third-party template and
is not my own work. The Modal webhook harness (`execution/modal_webhook.py`,
`webhooks.json`) came with it.

What is mine is everything built on top: the directives, the execution tools,
and the pipeline logic described below. The crash-out shutdown workflow and its
tools are original.

```
directives/   SOPs in Markdown — the instruction set
execution/    Python scripts — the deterministic tools
.tmp/         Intermediates. Disposable, never committed.
.env          Secrets. Never committed.
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env      # then fill in the keys you need
```

Nothing requires every key. Fill in what a given workflow uses:

| Doing this | Needs |
|---|---|
| Scraping | nothing |
| Sending email | `RESEND_API_KEY` + `EMAIL_FROM`, or the `SMTP_*` set |
| Google Sheets | `credentials.json` locally, or `GOOGLE_SERVICE_ACCOUNT_JSON` |
| Webhooks on Modal | `ANTHROPIC_API_KEY`, plus whatever the directives use |
| Slack activity stream | `SLACK_WEBHOOK_URL` |

### Google auth

**Locally** — download an OAuth client file to `credentials.json`, then:

```bash
python execution/google_auth.py     # opens a browser, writes token.json
```

**On Modal** — there's no browser, so use a service account: paste its key JSON
into `GOOGLE_SERVICE_ACCOUNT_JSON` as one line, and share any target Sheet with
the service account's email address.

## Using the scripts

Every script is a CLI that prints one JSON object and exits 0 on success, 1 on
failure. Failures carry a machine-readable `error_code`, so the agent can tell
"the sheet isn't shared" from "the sheet doesn't exist" without parsing prose.

```bash
python execution/scrape_single_site.py --url example.com --save
python execution/read_sheet.py --sheet-id <id> --range "Sheet1!A1:D50" --as-records
python execution/update_sheet.py --sheet-id <id> --range "Sheet1!A:B" \
    --values '[["Ada","ada@example.com"]]' --append
python execution/send_email.py --to you@example.com --subject Hi --body Hello
```

Add `--help` to any of them.

## The crash-out workflow

The nightly end-of-day shutdown. At 22:00 local it reads tomorrow's calendar and
today's open items, emails a brief under 150 words, posts a sign-off to Slack,
and stops. It reports the state of the day — it never starts work at 22:00.

Spec: [`directives/crash_out.md`](directives/crash_out.md). To set it up:

```bash
# .env
SHUTDOWN_EMAIL_TO=you@example.com     # required
OPEN_ITEMS_SHEET_ID=<sheet id>        # optional — omit for a calendar-only brief
TIMEZONE=America/New_York             # resolves "tomorrow"
SHUTDOWN_CRON=0 22 * * *              # read at DEPLOY time
SHUTDOWN_TZ=America/New_York
```

Run it by hand before trusting the schedule:

```bash
curl -X POST "https://<user>--claude-orchestrator-directive.modal.run?slug=crash-out" \
  -H 'Content-Type: application/json' -d '{}'
```

An empty payload is the point — the scheduled run sends exactly that, and every
value comes from the `defaults` map in `webhooks.json`. Pass `{"day":"today"}` or
`{"to":"..."}` to override for one run.

It holds four tools — `read_calendar`, `read_sheet`, `send_email`, `post_slack`
— and deliberately not `update_sheet`. A job that runs unattended at night can
read and notify, but cannot write to your sheets.

## Webhooks

Each webhook binds one slug to one directive and an explicit tool allowlist.
Adding one means editing `execution/webhooks.json` and writing a directive — not
editing `modal_webhook.py`. Full steps: `directives/add_webhook.md`.

```bash
modal deploy execution/modal_webhook.py
```

Modal prints your endpoint URLs on deploy; they're keyed to your Modal username.

```bash
curl https://<user>--claude-orchestrator-list-webhooks.modal.run
curl -X POST "https://<user>--claude-orchestrator-directive.modal.run?slug=example-digest" \
  -H 'Content-Type: application/json' -d '{"sheet_id":"...","to":"you@example.com"}'
```

Secrets are snapshotted from `.env` at deploy time — after rotating a key, redeploy.

## Adding a tool

1. Write `execution/<name>.py`: an importable function that raises
   `ExecutionError` on failure, plus a `main()` that wraps it in `emit`/`fail`.
2. Test it from the command line, including its failure paths.
3. Only if a webhook needs it: register it in `_build_tools()` in
   `modal_webhook.py`.
4. Update the directive that uses it.

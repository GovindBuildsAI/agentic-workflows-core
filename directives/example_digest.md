# Directive: Example digest

> Reference directive wired to the `example-digest` webhook. It exists so you
> can verify the pipeline end to end before writing a real one. Delete both this
> file and its `webhooks.json` entry once you have your own.

## Goal

Read rows from a Google Sheet and email a short summary of them.

## Inputs

Taken from the POST body:

| Input | Required | Notes |
|---|---|---|
| `sheet_id` | yes | Spreadsheet ID from the URL |
| `range` | no | A1 notation. Defaults to `A:Z`. |
| `to` | yes | Recipient address |

## Tools

- `read_sheet` — pull the rows
- `send_email` — deliver the summary

## Steps

1. Read `range` from `sheet_id`.
2. Summarize: row count, the column names, and anything that stands out
   (empty required fields, obvious duplicates, values that look malformed).
3. Email the summary to `to` with the subject `Sheet digest — <row count> rows`.
4. Report what you sent and to whom.

## Output

One email. No local files.

## Edge cases

- **Sheet is empty** — still send the email, saying so. Silence is worse than a
  boring digest; the recipient can't tell "nothing to report" from "job broken".
- **`sheet_read_failed`** — usually means the sheet isn't shared with the
  service account. Report that specifically instead of retrying.
- **Missing `to` in the payload** — stop and say which field was missing. Do not
  guess a recipient.

## Learnings

_(Append dated notes here.)_

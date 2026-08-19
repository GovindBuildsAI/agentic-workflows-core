# Directive: Crash out

## Goal

Close the day down so the person can stop thinking about work. Produce one short
brief covering what's still open and what tomorrow looks like, deliver it, and go
quiet. Runs nightly, unattended.

The measure of success is that nobody has to open a laptop after reading it. A
brief that prompts "wait, what about…" has failed even if every field is correct.

## Inputs

All optional — the schedule fires with an empty payload and the defaults apply.

| Input | Default | Notes |
|---|---|---|
| `to` | `SHUTDOWN_EMAIL_TO` | Recipient of the brief |
| `sheet_id` | `OPEN_ITEMS_SHEET_ID` | Sheet holding today's open items |
| `range` | `A:Z` | A1 notation for that sheet |
| `calendar_id` | `CALENDAR_ID`, else `primary` | Calendar to read |
| `day` | `tomorrow` | Which day to brief on |

If both the payload and the environment are empty for a field, see Edge cases —
do not invent a value.

## Tools

- `read_calendar` — tomorrow's schedule
- `read_sheet` — today's open items
- `send_email` — deliver the brief
- `post_slack` — the sign-off line

## Steps

1. **Read tomorrow's calendar.** `read_calendar` with `day` and `calendar_id`.
   Note `first_event`, `event_count`, and `busy_minutes`.

2. **Read today's open items.** `read_sheet` on `sheet_id`. Treat a row as open
   unless a status column clearly marks it done (`done`, `shipped`, `closed`,
   `complete` — case-insensitive). If there's no status column, treat every row
   as open and say so in the brief rather than guessing at the schema.

3. **Pick out what actually matters.** At most three items, chosen by whether
   they block tomorrow's first meeting, are overdue, or were carried over from
   a previous day. Fewer than three is fine — pad nothing.

4. **Write the brief.** Plain text, under 150 words, in this shape:

   ```
   Tomorrow — <Weekday>, first thing at <time> (<n> meetings, <h>h booked)

   Top of the list:
     1. <item> — <why it matters tomorrow>
     2. …

   Still open: <n> other items.
   ```

   Lead with the time they have to be somewhere; it's the only thing that
   changes what they do tonight. If tomorrow is clear, say so in one line and
   stop — an empty calendar doesn't need a paragraph explaining that it's empty.

5. **Send it.** `send_email` to `to`, subject `Tomorrow: <first event time>` — or
   `Tomorrow: clear` when there are no meetings.

6. **Sign off.** `post_slack` with one line: what's on deck tomorrow and that
   you're done for the night. No detail — the email holds that.

7. **Report** which steps ran and what was sent.

## Output

- One email.
- One Slack line.
- No local files. Nothing to clean up.

## Edge cases

- **No `to` anywhere** — stop before sending anything and report the missing
  field. Never guess a recipient from calendar attendees.
- **No `sheet_id` anywhere** — skip step 2 and brief on the calendar alone.
  A calendar-only brief is useful; a failed run is not.
- **`calendar_read_failed` under a service account** — service accounts have no
  `primary` calendar. Set `CALENDAR_ID` to the real address and share the
  calendar with the service-account email.
- **Empty calendar and no open items** — still send. "Tomorrow is clear, nothing
  outstanding" is exactly the message worth going to sleep on, and silence is
  indistinguishable from a broken job.
- **Everything is on fire** — send the brief anyway. This directive reports the
  state of the day; it does not fix it, and it never starts work at 22:00.
- **`no_email_transport`** — the brief is written but undeliverable. Post it to
  Slack in full instead, so the content isn't lost, and report the failure.

## Learnings

_(Append dated notes here — recurring meetings that skew `busy_minutes`,
calendars that need explicit sharing, etc.)_

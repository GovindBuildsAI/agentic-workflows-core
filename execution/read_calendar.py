"""Read Google Calendar events for a day.

    python execution/read_calendar.py                      # tomorrow
    python execution/read_calendar.py --day today
    python execution/read_calendar.py --day 2026-08-20 --calendar-id team@example.com

Days are resolved in TIMEZONE (from .env, default UTC), not the server's local
time — a nightly job running in a UTC container must still mean "tomorrow"
where the human lives.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from common import ExecutionError, emit, env, fail
from google_auth import calendar_service


def _timezone() -> ZoneInfo:
    name = env("TIMEZONE") or "UTC"
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ExecutionError(
            f"TIMEZONE '{name}' is not a valid IANA zone (e.g. America/New_York).",
            code="bad_timezone",
        ) from exc


def _resolve_day(day: str, tz: ZoneInfo) -> date:
    today = datetime.now(tz).date()
    if day == "today":
        return today
    if day == "tomorrow":
        return today + timedelta(days=1)
    try:
        return date.fromisoformat(day)
    except ValueError as exc:
        raise ExecutionError(
            f"--day must be 'today', 'tomorrow', or YYYY-MM-DD (got '{day}').",
            code="bad_day",
        ) from exc


def read_calendar(
    day: str = "tomorrow", calendar_id: str = "primary"
) -> dict[str, Any]:
    """Return events for `day`, plus a small summary the caller can act on."""
    tz = _timezone()
    target = _resolve_day(day, tz)

    start = datetime.combine(target, time.min, tzinfo=tz)
    end = start + timedelta(days=1)

    try:
        response = (
            calendar_service()
            .events()
            .list(
                calendarId=calendar_id,
                timeMin=start.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,  # expand recurring series into instances
                orderBy="startTime",
                maxResults=100,
            )
            .execute()
        )
    except ExecutionError:
        raise  # e.g. no_google_credentials — keep the specific code
    except Exception as exc:
        raise ExecutionError(
            f"Could not read calendar '{calendar_id}' for {target}: {exc}",
            code="calendar_read_failed",
        ) from exc

    events, busy_minutes = [], 0
    for item in response.get("items", []):
        if item.get("status") == "cancelled":
            continue

        starts, ends = item.get("start", {}), item.get("end", {})
        all_day = "date" in starts

        entry: dict[str, Any] = {
            "title": item.get("summary", "(no title)"),
            "all_day": all_day,
            "start": starts.get("dateTime") or starts.get("date"),
            "end": ends.get("dateTime") or ends.get("date"),
            "location": item.get("location"),
            "attendees": len(item.get("attendees", [])),
            "link": item.get("hangoutLink"),
        }

        if not all_day and entry["start"] and entry["end"]:
            began = datetime.fromisoformat(entry["start"]).astimezone(tz)
            ended = datetime.fromisoformat(entry["end"]).astimezone(tz)
            minutes = int((ended - began).total_seconds() // 60)
            entry["local_time"] = f"{began:%H:%M}–{ended:%H:%M}"
            entry["minutes"] = minutes
            # Declined invitations still occupy a slot on the calendar but not
            # on the person, so they don't count toward the busy total.
            if not any(
                a.get("self") and a.get("responseStatus") == "declined"
                for a in item.get("attendees", [])
            ):
                busy_minutes += minutes

        events.append(entry)

    timed = [e for e in events if not e["all_day"] and e.get("local_time")]
    return {
        "day": target.isoformat(),
        "weekday": target.strftime("%A"),
        "timezone": str(tz),
        "calendar_id": calendar_id,
        "event_count": len(events),
        "busy_minutes": busy_minutes,
        "first_event": timed[0]["local_time"].split("–")[0] if timed else None,
        "last_event": timed[-1]["local_time"].split("–")[1] if timed else None,
        "events": events,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", default="tomorrow")
    parser.add_argument(
        "--calendar-id",
        default="primary",
        help="'primary', or a calendar address for service-account access",
    )
    args = parser.parse_args()

    try:
        emit(read_calendar(args.day, args.calendar_id))
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)


if __name__ == "__main__":
    main()

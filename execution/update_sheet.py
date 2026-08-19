"""Write values to a Google Sheet.

    # Overwrite a specific range
    python execution/update_sheet.py --sheet-id <id> --range "Sheet1!A1" \
        --values '[["Name","Email"],["Ada","ada@example.com"]]'

    # Append rows below the existing data
    python execution/update_sheet.py --sheet-id <id> --range "Sheet1!A:B" \
        --values '[["Ada","ada@example.com"]]' --append
"""

from __future__ import annotations

import argparse
import json
from typing import Any

from common import ExecutionError, emit, fail
from google_auth import sheets_service


def update_sheet(
    sheet_id: str,
    cell_range: str,
    values: list[list[Any]],
    append: bool = False,
    raw: bool = False,
) -> dict[str, Any]:
    """Write `values` to `cell_range`, either overwriting or appending.

    value_input_option defaults to USER_ENTERED so formulas, dates, and numbers
    are interpreted the way they would be if typed in. Pass raw=True to store
    every cell as a literal string instead.
    """
    if not isinstance(values, list) or not all(isinstance(r, list) for r in values):
        raise ExecutionError(
            "values must be a list of lists (one inner list per row).",
            code="bad_values",
        )

    api = sheets_service().spreadsheets().values()
    body = {"values": values}
    option = "RAW" if raw else "USER_ENTERED"

    try:
        if append:
            response = api.append(
                spreadsheetId=sheet_id,
                range=cell_range,
                valueInputOption=option,
                insertDataOption="INSERT_ROWS",
                body=body,
            ).execute()
            updates = response.get("updates", {})
        else:
            updates = api.update(
                spreadsheetId=sheet_id,
                range=cell_range,
                valueInputOption=option,
                body=body,
            ).execute()
    except ExecutionError:
        raise  # e.g. no_google_credentials — keep the specific code intact
    except Exception as exc:
        raise ExecutionError(
            f"Could not write to {cell_range} in sheet {sheet_id}: {exc}",
            code="sheet_write_failed",
        ) from exc

    return {
        "sheet_id": sheet_id,
        "mode": "append" if append else "update",
        "updated_range": updates.get("updatedRange", cell_range),
        "updated_rows": updates.get("updatedRows", len(values)),
        "updated_cells": updates.get("updatedCells"),
        "url": f"https://docs.google.com/spreadsheets/d/{sheet_id}",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet-id", required=True)
    parser.add_argument("--range", required=True, dest="cell_range")
    parser.add_argument(
        "--values", required=True, help="JSON array of arrays, one per row"
    )
    parser.add_argument("--append", action="store_true")
    parser.add_argument(
        "--raw", action="store_true", help="Store cells literally, don't parse them"
    )
    args = parser.parse_args()

    try:
        values = json.loads(args.values)
    except json.JSONDecodeError as exc:
        fail(f"--values is not valid JSON: {exc}", code="bad_values")

    try:
        emit(
            update_sheet(
                args.sheet_id, args.cell_range, values, args.append, args.raw
            )
        )
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)


if __name__ == "__main__":
    main()

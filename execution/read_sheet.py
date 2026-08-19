"""Read a range from a Google Sheet.

    python execution/read_sheet.py --sheet-id <id> --range "Sheet1!A1:D50"
    python execution/read_sheet.py --sheet-id <id> --range "Sheet1" --as-records
"""

from __future__ import annotations

import argparse
from typing import Any

from common import ExecutionError, emit, fail
from google_auth import sheets_service


def read_sheet(
    sheet_id: str, cell_range: str = "A:Z", as_records: bool = False
) -> dict[str, Any]:
    """Return the values in `cell_range`.

    With as_records=True the first row is treated as a header and each later
    row becomes a dict. Short rows are padded so every record has every key —
    the Sheets API truncates trailing empty cells, which would otherwise make
    records ragged.
    """
    try:
        response = (
            sheets_service()
            .spreadsheets()
            .values()
            .get(spreadsheetId=sheet_id, range=cell_range)
            .execute()
        )
    except ExecutionError:
        raise  # e.g. no_google_credentials — keep the specific code intact
    except Exception as exc:  # googleapiclient raises HttpError and friends
        raise ExecutionError(
            f"Could not read {cell_range} from sheet {sheet_id}: {exc}",
            code="sheet_read_failed",
        ) from exc

    values: list[list[str]] = response.get("values", [])
    result: dict[str, Any] = {
        "sheet_id": sheet_id,
        "range": response.get("range", cell_range),
        "row_count": len(values),
    }

    if not as_records:
        result["values"] = values
        return result

    if not values:
        result["records"] = []
        return result

    header, *rows = values
    result["header"] = header
    result["records"] = [
        {key: row[i] if i < len(row) else "" for i, key in enumerate(header)}
        for row in rows
    ]
    result["row_count"] = len(result["records"])
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet-id", required=True, help="Spreadsheet ID from the URL")
    parser.add_argument("--range", default="A:Z", dest="cell_range")
    parser.add_argument(
        "--as-records",
        action="store_true",
        help="Treat row 1 as a header and return a list of dicts",
    )
    args = parser.parse_args()

    try:
        emit(read_sheet(args.sheet_id, args.cell_range, args.as_records))
    except ExecutionError as exc:
        fail(str(exc), code=exc.code)


if __name__ == "__main__":
    main()

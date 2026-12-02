"""Single place that reads a stored dataset file into a DataFrame.

Identifiers must stay strings: type inference would drop the "+" of a phone
number or the leading zeros of a tax id before anonymization sees them.
"""

from __future__ import annotations

import io

import pandas as pd

ID_KEYWORDS = (
    "ipn",
    "tax_id",
    "edrpou",
    "phone",
    "іпн",
    "едрпоу",
    "єдрпоу",
    "рнокпп",
    "табель",
)


def is_identifier_column(name: object) -> bool:
    return any(keyword in str(name).lower() for keyword in ID_KEYWORDS)


def read_csv_content(content: bytes) -> pd.DataFrame:
    """Parse CSV bytes, detecting the encoding and the "," / ";" separator."""
    for encoding in ("utf-8-sig", "utf-8", "cp1251", "latin1"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    first_line = next(iter(text.splitlines()), "")
    sep = ";" if first_line.count(";") > first_line.count(",") else ","
    header = [column.strip().strip('"').strip("'") for column in first_line.split(sep)]
    dtypes = {column: str for column in header if is_identifier_column(column)}

    return pd.read_csv(
        io.BytesIO(content), encoding=encoding, sep=sep, dtype=dtypes or None
    )


def read_dataset_file(file_path: str, file_type: str) -> pd.DataFrame:
    """Read a stored CSV or JSON dataset."""
    if file_type.lower() == "json":
        # dtype=False keeps JSON values as written: strings stay strings.
        return pd.read_json(file_path, dtype=False)
    with open(file_path, "rb") as handle:
        return read_csv_content(handle.read())

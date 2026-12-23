"""Read a CSV file and work out what type of data each column holds."""

import csv
from datetime import datetime

MISSING = {"", "na", "n/a", "null", "none", "nan", "-", "?"}
TRUE_FALSE = {"true", "false", "yes", "no", "y", "n", "t", "f"}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d %b %Y", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S")


def read_csv(path, delimiter=None, encoding="utf-8-sig", max_rows=None):
    """Return (header, rows, more). Guesses the delimiter (, ; tab |) if not given.
    With max_rows, stops after that many rows; `more` says whether rows were left unread."""
    with open(path, newline="", encoding=encoding) as f:
        sample = f.read(64 * 1024)
        f.seek(0)
        if delimiter is None:
            try:
                delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
            except csv.Error:
                delimiter = ","
        reader = csv.reader(f, delimiter=delimiter)
        header = next(reader, None)
        if header is None:
            raise ValueError("the file is empty")
        header = [h.strip() or f"column_{i + 1}" for i, h in enumerate(header)]
        rows = []
        more = False
        for row in reader:
            if not any(cell.strip() for cell in row):
                continue
            if max_rows is not None and len(rows) >= max_rows:
                more = True
                break
            rows.append(row)
    return header, rows, more


def is_missing(value):
    return value.strip().lower() in MISSING


def to_number(value):
    """'1,250.50' -> 1250.5, '$12' -> 12.0, '45%' -> 45.0. None if not a number."""
    text = value.strip().replace(",", "").replace("$", "").replace("%", "")
    try:
        return float(text)
    except ValueError:
        return None


def to_date(value):
    text = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def infer_type(values):
    """Pick the narrowest type that fits at least 95% of the non-missing values.

    Allowing 5% stragglers means one typo ("12..5") doesn't turn a whole
    column of numbers into text; the bad values are reported as invalid.
    """
    present = [v for v in values if not is_missing(v)]
    if not present:
        return "empty"

    def share(test):
        return sum(1 for v in present if test(v)) / len(present)

    numbers = [to_number(v) for v in present]
    if share(lambda v: v.strip().lower() in TRUE_FALSE) >= 0.95 and len({v.strip().lower() for v in present}) <= 2:
        return "boolean"
    if sum(n is not None for n in numbers) / len(present) >= 0.95:
        parsed = [(v, n) for v, n in zip(present, numbers) if n is not None]
        whole = all(n.is_integer() for _, n in parsed)
        no_point = all("." not in v for v, _ in parsed)
        return "integer" if whole and no_point else "decimal"
    if share(lambda v: to_date(v) is not None) >= 0.95:
        return "date"
    return "text"

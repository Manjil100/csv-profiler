"""Work out the statistics for each column of a CSV file."""

from collections import Counter
from dataclasses import dataclass, field
import datetime
import statistics

from .infer import infer_type, is_missing, read_csv, to_date, to_number


@dataclass
class Column:
    name: str
    type: str
    count: int                 # rows in the file
    missing: int
    unique: int
    invalid: int = 0           # values that don't fit the column's type
    stats: dict = field(default_factory=dict)
    top: list = field(default_factory=list)       # [(value, count)]
    histogram: list = field(default_factory=list)  # [(low, high, count)]
    warnings: list = field(default_factory=list)

    @property
    def missing_pct(self):
        return 100 * self.missing / self.count if self.count else 0.0


@dataclass
class Profile:
    path: str
    rows: int
    columns: list
    duplicate_rows: int
    sampled: bool = False      # True when --max-rows stopped before the end of the file


def quartiles(values):
    """Q1 and Q3 using the same method as most spreadsheets."""
    if len(values) < 4:
        return min(values), max(values)
    q = statistics.quantiles(values, n=4, method="inclusive")
    return q[0], q[2]


def histogram(values, bins=10):
    low, high = min(values), max(values)
    if low == high:
        return [(low, high, len(values))]
    width = (high - low) / bins
    counts = [0] * bins
    for v in values:
        counts[min(int((v - low) / width), bins - 1)] += 1
    return [(low + i * width, low + (i + 1) * width, c) for i, c in enumerate(counts)]


def _numeric(col, present):
    numbers = [n for n in map(to_number, present) if n is not None]
    col.invalid = len(present) - len(numbers)
    if not numbers:
        return
    q1, q3 = quartiles(numbers)
    iqr = q3 - q1
    # Tukey's "far out" rule: more than 3 x IQR outside the middle half.
    # (1.5 x IQR flags too much in real data such as prices across categories.)
    low, high = q1 - 3 * iqr, q3 + 3 * iqr
    outliers = sorted((n for n in numbers if n < low or n > high), key=lambda n: -abs(n - statistics.median(numbers)))
    col.stats = {
        "min": min(numbers),
        "max": max(numbers),
        "mean": statistics.fmean(numbers),
        "median": statistics.median(numbers),
        "std": statistics.stdev(numbers) if len(numbers) > 1 else 0.0,
        "outliers": len(outliers),
    }
    col.histogram = histogram(numbers)
    # Many "outliers" usually means a second group (food vs coffee prices), not mistakes.
    if outliers and len(outliers) <= max(1, 0.05 * len(numbers)):
        col.warnings.append(f"{len(outliers)} unusual value(s), the most extreme is {outliers[0]:g}")
    if col.stats["min"] < 0 < col.stats["median"]:
        col.warnings.append("has a few negative values: check for refunds or sign errors")


# Dates that systems write when the real one is unknown.
PLACEHOLDER_DATES = {datetime.date(1900, 1, 1), datetime.date(1970, 1, 1), datetime.date(9999, 12, 31)}


def today():
    return datetime.date.today()


def _dates(col, present):
    dates = [d for d in map(to_date, present) if d is not None]
    col.invalid = len(present) - len(dates)
    if not dates:
        return
    col.stats = {"earliest": min(dates).date().isoformat(), "latest": max(dates).date().isoformat(),
                 "days_covered": (max(dates) - min(dates)).days + 1}
    placeholders = [d for d in dates if d.date() in PLACEHOLDER_DATES]
    if placeholders:
        shown = ", ".join(sorted({d.date().isoformat() for d in placeholders}))
        col.warnings.append(f"{len(placeholders)} placeholder date(s) ({shown}), which usually mean the date is unknown")
    # A date a few days ahead can be a booking; a year or more ahead is usually a typo.
    future = [d for d in dates if d.date() not in PLACEHOLDER_DATES and d.date() > today() + datetime.timedelta(days=365)]
    if future:
        col.warnings.append(f"{len(future)} date(s) more than a year in the future, the latest {max(future).date().isoformat()}: check for typos")


def profile_column(name, values):
    present = [v.strip() for v in values if not is_missing(v)]
    col = Column(name=name, type=infer_type(values), count=len(values),
                 missing=len(values) - len(present), unique=len(set(present)))

    if col.type in ("integer", "decimal"):
        _numeric(col, present)
    elif col.type == "date":
        _dates(col, present)

    if col.type in ("text", "boolean") or (col.type == "integer" and col.unique <= 12):
        col.top = Counter(present).most_common(5)

    # Things worth a second look.
    if col.type == "empty":
        col.warnings.append("column is completely empty")
    elif col.missing_pct >= 20:
        col.warnings.append(f"{col.missing_pct:.0f}% missing")
    if col.invalid:
        article = "an" if col.type[0] in "aeiou" else "a"
        col.warnings.append(f"{col.invalid} value(s) don't look like {article} {col.type}")
    if name.lower().replace(" ", "_").endswith(("id", "_id")):
        col.histogram = []  # the spread of ID numbers tells you nothing
        if col.unique < len(present):
            col.warnings.append(f"{len(present) - col.unique} repeated ID(s)")
    padded = sum(1 for v in values if not is_missing(v) and v != v.strip())
    if padded:
        col.warnings.append(f"{padded} value(s) have extra spaces at the start or end")
    if col.unique == 1 and col.count > 1:
        col.warnings.append("every row has the same value")
    if col.type == "text":
        variants = Counter(v.lower() for v in present)
        messy = sum(1 for v in variants if len({p for p in present if p.lower() == v}) > 1)
        if messy:
            col.warnings.append(f"{messy} value(s) spelt with different capitals, e.g. 'Latte' and 'latte'")
    return col


def profile_file(path, delimiter=None, columns=None, encoding="utf-8-sig", max_rows=None):
    """Profile a CSV file. Pass a list of column names to profile only those."""
    header, rows, more = read_csv(path, delimiter, encoding, max_rows)
    width = len(header)
    # Pad short rows and trim long ones so every column lines up.
    rows = [(row + [""] * width)[:width] for row in rows]
    wanted = range(width)
    if columns:
        unknown = [c for c in columns if c not in header]
        if unknown:
            raise ValueError(f"no column called {', '.join(map(repr, unknown))}. "
                             f"Columns are: {', '.join(header)}")
        wanted = [header.index(c) for c in columns]
    columns = [profile_column(header[i], [row[i] for row in rows]) for i in wanted]
    seen = Counter(tuple(r) for r in rows)
    duplicates = sum(c - 1 for c in seen.values() if c > 1)
    return Profile(path=path, rows=len(rows), columns=columns, duplicate_rows=duplicates, sampled=more)

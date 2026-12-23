"""Command line: csvprofile data.csv [--html report.html] [--json]"""

import argparse
import json
import os
import sys

from . import __version__
from .profile import profile_file
from .report import write_html

USE_COLOUR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
BOLD, DIM, YELLOW, CYAN, GREEN, RESET = "\033[1m", "\033[2m", "\033[33m", "\033[36m", "\033[32m", "\033[0m"


def paint(code, text):
    return f"{code}{text}{RESET}" if USE_COLOUR else text


def fmt(n):
    if isinstance(n, float):
        return f"{n:,.0f}" if abs(n) >= 1000 else f"{n:,.2f}".rstrip("0").rstrip(".")
    return f"{n:,}" if isinstance(n, int) else str(n)


def spark(histogram):
    """A tiny bar chart made of block characters: ▁▂▃▄▅▆▇█"""
    blocks = "▁▂▃▄▅▆▇█"
    top = max(c for _, _, c in histogram) or 1
    return "".join(blocks[0] if c == 0 else blocks[min(7, round(c / top * 7))] for _, _, c in histogram)


def summary(col):
    s = col.stats
    if col.type in ("integer", "decimal") and s:
        return f"{fmt(s['min'])} to {fmt(s['max'])}, median {fmt(s['median'])}, mean {fmt(s['mean'])}"
    if col.type == "date" and s:
        return f"{s['earliest']} to {s['latest']} ({s['days_covered']} days)"
    if col.top:
        return ", ".join(f"{v} ({c})" for v, c in col.top[:3])
    return ""


def print_report(profile, out=None):
    out = out or sys.stdout
    p = lambda *a: print(*a, file=out)
    name_w = max(6, *(len(c.name) for c in profile.columns))
    p(paint(BOLD, f"{os.path.basename(profile.path)}") +
      f"  {profile.rows:,} rows{' (first rows only, --max-rows)' if profile.sampled else ''} · "
      f"{len(profile.columns)} columns · {profile.duplicate_rows} duplicate row(s)")
    p()
    p(paint(DIM, f"{'column':<{name_w}}  {'type':<8} {'missing':>7} {'unique':>6}  {'shape':<10}  summary"))
    for col in profile.columns:
        shape = spark(col.histogram) if col.histogram else ""
        missing = f"{col.missing_pct:.0f}%" if col.missing else "-"
        p(f"{paint(CYAN, f'{col.name:<{name_w}}')}  {col.type:<8} {missing:>7} {col.unique:>6}  "
          f"{paint(GREEN, f'{shape:<10}')}  {summary(col)}")

    issues = [(c.name, w) for c in profile.columns for w in c.warnings]
    if profile.duplicate_rows:
        issues.insert(0, ("(file)", f"{profile.duplicate_rows} row(s) appear more than once"))
    p()
    if issues:
        p(paint(BOLD, f"Worth a look ({len(issues)})"))
        for name, warning in issues:
            p(f"  {paint(YELLOW, '!')} {name}: {warning}")
    else:
        p(paint(GREEN, "No problems found."))


def to_json(profile):
    return {
        "file": os.path.basename(profile.path),
        "rows": profile.rows,
        "sampled": profile.sampled,
        "duplicate_rows": profile.duplicate_rows,
        "columns": [
            {"name": c.name, "type": c.type, "missing": c.missing, "unique": c.unique, "invalid": c.invalid,
             "stats": c.stats, "top": c.top, "warnings": c.warnings}
            for c in profile.columns
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="csvprofile", description="A quick health check for any CSV file.")
    parser.add_argument("file", help="CSV file to profile")
    parser.add_argument("--delimiter", help="column separator (guessed if not given)")
    parser.add_argument("--columns", metavar="A,B", help="profile only these columns (comma separated)")
    parser.add_argument("--encoding", default="utf-8-sig",
                        help="text encoding of the file (default utf-8; Excel on Windows often saves cp1252)")
    parser.add_argument("--max-rows", type=int, metavar="N",
                        help="read only the first N rows, for a quick look at a huge file")
    parser.add_argument("--json", action="store_true", help="print the profile as JSON")
    parser.add_argument("--html", metavar="PATH", help="also write a standalone HTML report")
    parser.add_argument("--version", action="version", version=f"csvprofile {__version__}")
    args = parser.parse_args(argv)

    try:
        wanted = [c.strip() for c in args.columns.split(",") if c.strip()] if args.columns else None
        if args.max_rows is not None and args.max_rows < 1:
            print("csvprofile: --max-rows must be 1 or more", file=sys.stderr)
            return 2
        profile = profile_file(args.file, args.delimiter, wanted, args.encoding, args.max_rows)
    except UnicodeDecodeError as err:
        print(f"csvprofile: {args.file} isn't {args.encoding} text (byte {err.start} can't be read). "
              "Files saved by Excel on Windows are often cp1252: try --encoding cp1252", file=sys.stderr)
        return 1
    except LookupError:
        print(f"csvprofile: unknown encoding {args.encoding!r}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as err:
        print(f"csvprofile: {err}", file=sys.stderr)
        return 1

    if args.html:
        write_html(profile, args.html)
    if args.json:
        print(json.dumps(to_json(profile), indent=2))
    else:
        print_report(profile)
        if args.html:
            print(f"\nHTML report written to {args.html}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

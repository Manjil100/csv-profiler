# csv-profiler

A quick health check for any CSV file. Point it at a spreadsheet export and in one command it tells you what each column holds, how much is missing, how the values are spread, and which rows look wrong.

![csvprofile running on the sample café sales file](docs/demo.png)

I built it because the first ten minutes with any new dataset are always the same: open it, scroll, guess the types, and slowly find the typo that breaks every chart. This does that first pass for you.

## What it checks

- **Types:** works out whether each column is a number, decimal, date, yes/no or text, even with `$`, `%`, thousands commas or mixed date formats like `14/11/2026` and `2026-11-14`.
- **Missing values:** blanks, `NA`, `null`, `-` and similar all count as missing.
- **Spread:** min, max, median and mean, plus a small chart of how the values are spread.
- **Unusual values:** numbers far outside the middle of the data (Tukey's 3 × IQR rule), like a `980` typed instead of `9.80`.
- **Bad entries:** a word in a number column (`two`), or a date that can't exist (`31/11/2026`).
- **Typos in categories:** the same value spelt with different capitals (`Latte` and `latte`).
- **Stray spaces:** values with extra spaces at the start or end, such as `"Tauranga "`, which break lookups and joins.
- **Duplicates:** repeated rows and repeated IDs.
- **Odd signs:** negative values in a mostly positive column, which are often refunds or sign errors.
- **Suspicious dates:** placeholder dates like `1900-01-01` or `9999-12-31` that a system writes when it doesn't know the real one, and dates more than a year in the future, which are usually typos (`2062` for `2026`).

## Install

Needs Python 3.10 or newer and nothing else.

```bash
git clone https://github.com/Manjil100/csv-profiler.git
cd csv-profiler
pip install .
```

## Use

```bash
csvprofile examples/cafe_sales.csv                 # coloured report in the terminal
csvprofile examples/cafe_sales.csv --html report.html   # standalone HTML report with charts
csvprofile examples/cafe_sales.csv --json          # the same profile as JSON
csvprofile data.txt --delimiter ";"                # set the separator yourself
csvprofile examples/cafe_sales.csv --columns item,total   # only these columns
csvprofile export.csv --encoding cp1252                   # a file saved by Excel on Windows
csvprofile huge.csv --max-rows 10000                      # a quick look at the first rows of a big file
```

The separator (`,` `;` tab or `|`) is guessed if you don't give one, and blank header cells get names like `column_3`.

The HTML report is a single file with no scripts or external links, so you can email it or open it offline.

## The sample file

`examples/cafe_sales.csv` is 241 made-up orders from a café in November 2026. A few problems are planted in it on purpose, and the report finds all of them:

| Problem | Where |
| --- | --- |
| A duplicated order | one row appears twice |
| A refund | `qty` of `-2` and a negative `total` |
| A typo | a `total` of `980` |
| A word for a number | `qty` of `two` |
| An impossible date | `31/11/2026` |
| Inconsistent capitals | `latte` and `flat white` |
| Gaps | about a quarter of `rating` is blank |

## How it works

| File | Job |
| --- | --- |
| `csvprofile/infer.py` | Reads the file, guesses the separator and works out each column's type (95% of values must agree) |
| `csvprofile/profile.py` | Works out the numbers and warnings for each column |
| `csvprofile/cli.py` | The terminal report and command line options |
| `csvprofile/report.py` | The HTML report, with charts drawn as inline SVG |

## Tests

```bash
pip install pytest
pytest -q
```

Tests run on every push with GitHub Actions on Python 3.10 and 3.13.

## License

MIT

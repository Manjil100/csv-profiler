import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from csvprofile.cli import main

SAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "cafe_sales.csv")


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([SAMPLE, *args])
        return code, out.getvalue()

    def test_text_report_lists_problems(self):
        code, out = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("241 rows", out)
        self.assertIn("Worth a look", out)
        self.assertIn("980", out)

    def test_json_output(self):
        code, out = self.run_cli("--json")
        data = json.loads(out)
        self.assertEqual(data["rows"], 241)
        self.assertEqual(data["duplicate_rows"], 1)
        types = {c["name"]: c["type"] for c in data["columns"]}
        self.assertEqual(types["date"], "date")
        self.assertEqual(types["loyalty_member"], "boolean")

    def test_html_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "report.html")
            code, out = self.run_cli("--html", path)
            self.assertEqual(code, 0)
            page = open(path, encoding="utf-8").read()
        self.assertIn("<svg", page)
        self.assertIn("Worth a look", page)
        self.assertNotIn("<script", page)

    def test_columns_option(self):
        code, out = self.run_cli("--columns", "item, total", "--json")
        names = [c["name"] for c in json.loads(out)["columns"]]
        self.assertEqual(names, ["item", "total"])

    def test_unknown_column_is_explained(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main([SAMPLE, "--columns", "price"])
        self.assertEqual(code, 1)
        self.assertIn("no column called 'price'", err.getvalue())
        self.assertIn("unit_price", err.getvalue())

    def test_missing_file(self):
        self.assertEqual(main(["no_such_file.csv"]), 1)


    def test_other_encodings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "excel.csv")
            with open(path, "w", encoding="cp1252", newline="") as f:
                f.write("café,price\nflat white,5.50\ncrème brûlée,9.00\n")
            err = io.StringIO()
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                code = main([path])
            self.assertEqual(code, 1)
            self.assertIn("try --encoding cp1252", err.getvalue())

            out = io.StringIO()
            with redirect_stdout(out):
                code = main([path, "--encoding", "cp1252", "--json"])
            self.assertEqual(code, 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["columns"][0]["name"], "café")
            self.assertEqual(data["rows"], 2)

    def test_unknown_encoding(self):
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = main([SAMPLE, "--encoding", "klingon"])
        self.assertEqual(code, 2)
        self.assertIn("unknown encoding 'klingon'", err.getvalue())

    def test_max_rows_reads_only_the_start(self):
        code, out = self.run_cli("--max-rows", "50")
        self.assertEqual(code, 0)
        self.assertIn("50 rows (first rows only, --max-rows)", out)
        out = io.StringIO()
        with redirect_stdout(out):
            main([SAMPLE, "--max-rows", "50", "--json"])
        data = json.loads(out.getvalue())
        self.assertEqual(data["rows"], 50)
        self.assertTrue(data["sampled"])
        code, out = self.run_cli("--max-rows", "100000")
        self.assertIn("241 rows ·", out)  # the whole file fits, so it isn't marked as sampled

    def test_max_rows_must_be_positive(self):
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = main([SAMPLE, "--max-rows", "0"])
        self.assertEqual(code, 2)
        self.assertIn("--max-rows must be 1 or more", err.getvalue())


if __name__ == "__main__":
    unittest.main()

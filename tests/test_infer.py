import os
import tempfile
import unittest

from csvprofile.infer import infer_type, read_csv, to_number


class InferTests(unittest.TestCase):
    def test_types(self):
        self.assertEqual(infer_type(["1", "2", "30"]), "integer")
        self.assertEqual(infer_type(["1.5", "2", "$3.25"]), "decimal")
        self.assertEqual(infer_type(["2026-01-05", "2026-02-11"]), "date")
        self.assertEqual(infer_type(["yes", "no", "Yes"]), "boolean")
        self.assertEqual(infer_type(["flat white", "latte"]), "text")
        self.assertEqual(infer_type(["", "NA", "null"]), "empty")

    def test_one_typo_does_not_make_a_number_column_text(self):
        values = [str(n) for n in range(40)] + ["12..5"]
        self.assertEqual(infer_type(values), "integer")

    def test_to_number_handles_money_and_thousands(self):
        self.assertEqual(to_number("$1,250.50"), 1250.5)
        self.assertEqual(to_number("45%"), 45.0)
        self.assertIsNone(to_number("abc"))

    def test_read_csv_sniffs_semicolons_and_skips_blank_rows(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("name;price\nlatte;5.5\n;\nmocha;6\n")
        try:
            header, rows, _ = read_csv(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(header, ["name", "price"])
        self.assertEqual(rows, [["latte", "5.5"], ["mocha", "6"]])


if __name__ == "__main__":
    unittest.main()

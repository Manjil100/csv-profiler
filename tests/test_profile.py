import datetime
import os
import tempfile
import unittest

from csvprofile.profile import histogram, profile_column, profile_file


class ProfileTests(unittest.TestCase):
    def test_numeric_stats_and_outliers(self):
        col = profile_column("price", ["4", "5", "5", "6", "5", "4", "6", "95", ""])
        self.assertEqual(col.type, "integer")
        self.assertEqual(col.missing, 1)
        self.assertEqual(col.stats["min"], 4)
        self.assertEqual(col.stats["max"], 95)
        self.assertEqual(col.stats["median"], 5)
        self.assertEqual(col.stats["outliers"], 1)
        self.assertTrue(any("unusual" in w for w in col.warnings))

    def test_invalid_values_are_counted(self):
        col = profile_column("qty", [str(n) for n in range(30)] + ["lots"])
        self.assertEqual(col.type, "integer")
        self.assertEqual(col.invalid, 1)

    def test_text_capitals_warning_and_top_values(self):
        col = profile_column("item", ["Latte", "latte", "Mocha", "Latte"])
        self.assertEqual(col.top[0], ("Latte", 2))
        self.assertTrue(any("capitals" in w for w in col.warnings))

    def test_dates(self):
        col = profile_column("day", ["2026-12-01", "2026-12-14", "2026-12-05"])
        self.assertEqual(col.stats["earliest"], "2026-12-01")
        self.assertEqual(col.stats["days_covered"], 14)

    def test_placeholder_and_future_dates(self):
        from unittest import mock
        values = ["2026-12-01", "1900-01-01", "2026-12-20", "9999-12-31", "2062-12-01", "2027-01-10", "2026-11-30"]
        with mock.patch("csvprofile.profile.today", return_value=datetime.date(2026, 12, 26)):
            col = profile_column("signed_up", values)
        self.assertIn("2 placeholder date(s) (1900-01-01, 9999-12-31), which usually mean the date is unknown", col.warnings)
        # 2027-01-10 is only two weeks away, so only 2062 counts as a likely typo.
        self.assertIn("1 date(s) more than a year in the future, the latest 2062-12-01: check for typos", col.warnings)
        with mock.patch("csvprofile.profile.today", return_value=datetime.date(2026, 12, 26)):
            clean = profile_column("day", ["2026-12-01", "2026-12-14", "2026-12-05"])
        self.assertEqual(clean.warnings, [])

    def test_histogram_counts_every_value(self):
        values = [1, 2, 2, 3, 10]
        self.assertEqual(sum(c for _, _, c in histogram(values, bins=3)), len(values))

    def test_file_with_duplicates_and_ragged_rows(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("a,b,c\n1,x,9\n1,x,9\n2,y\n")
        try:
            profile = profile_file(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(profile.rows, 3)
        self.assertEqual(profile.duplicate_rows, 1)
        self.assertEqual(profile.columns[2].missing, 1)

class WhitespaceTests(unittest.TestCase):
    def test_extra_spaces_are_flagged(self):
        col = profile_column("city", ["Tauranga", "Tauranga ", " Rotorua", "Hamilton", ""])
        self.assertIn("2 value(s) have extra spaces at the start or end", col.warnings)
        self.assertEqual(col.unique, 3)

    def test_clean_values_give_no_space_warning(self):
        col = profile_column("city", ["Tauranga", "Rotorua"])
        self.assertFalse(any("spaces" in w for w in col.warnings))


if __name__ == "__main__":
    unittest.main()

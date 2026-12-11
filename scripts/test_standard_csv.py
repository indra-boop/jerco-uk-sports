"""CSV v1 contract regression using this producer's native field names."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from export_standard_csv import export


class ExportTest(unittest.TestCase):
    def test_round_trip_and_failed_snapshot(self):
        native = {
            "title": "Match, \"Live\"",
            "tanggal": "13-12-2026",
            "time WITA": "24:15",
            "channel_1": "[GB] Sky Sports",
            "channel_2": "[GB] Sky Sports 2"
        }
        with TemporaryDirectory() as tmp:
            source, out = Path(tmp) / "input", Path(tmp) / "results.csv"
            with source.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=native)
                writer.writeheader()
                writer.writerow(native)
            self.assertEqual(export(source, out), 1)
            before = out.read_bytes()
            with out.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                self.assertEqual(reader.fieldnames, (
                    "schema_version source source_event_id title sport competition home away venue "
                    "start_utc end_utc date_wita time_wita end_date_wita end_time_wita channels "
                    "is_live live_status_raw event_url source_status verification_status verified_at_utc"
                ).split())
                row, = reader
            self.assertEqual(row["title"], native["title"])
            self.assertEqual(row["schema_version"], "1")
            self.assertEqual(row["date_wita"], "2026-12-13")
            self.assertEqual(row["time_wita"], "00:15")
            self.assertEqual(row["start_utc"], "2026-12-12T16:15:00Z")
            self.assertEqual(row["end_utc"], "")
            self.assertEqual(row["is_live"], "")
            self.assertEqual(row["channels"], "[GB] Sky Sports | [GB] Sky Sports 2")
            source.write_text("invalid input", encoding="utf-8")
            with self.assertRaises(ValueError):
                export(source, out)
            self.assertEqual(out.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()

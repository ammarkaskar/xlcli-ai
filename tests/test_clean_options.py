import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from click.testing import CliRunner
from openpyxl import Workbook, load_workbook

from xlcli.cli import cli
from xlcli.data_cleaning import clean_dataframe, preview_clean_workbook


class CleanOptionTests(unittest.TestCase):
    def test_clean_dataframe_rejects_drop_and_fill_missing_together(self):
        frame = pd.DataFrame({"Value": [1, None, 3]})

        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            clean_dataframe(frame, drop_missing=True, fill_missing="Unknown")

    def test_clean_command_rejects_conflicting_options_before_writing(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.xlsx"
            output = Path(directory) / "cleaned.xlsx"
            workbook = Workbook()
            workbook.active.append(["Value"])
            workbook.active.append([None])
            workbook.save(source)

            result = CliRunner().invoke(
                cli,
                ["clean", str(source), "--drop-missing", "--fill-missing", "Unknown",
                 "--output", str(output)],
            )

            self.assertNotEqual(result.exit_code, 0)
            self.assertIn("cannot be combined", result.output)
            self.assertFalse(output.exists())

    def test_dry_run_reports_row_impact_without_creating_output(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.xlsx"
            output = Path(directory) / "source_cleaned.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["Value"])
            sheet.append(["duplicate"])
            sheet.append(["duplicate"])
            sheet.append(["keep"])
            workbook.save(source)

            self.assertEqual(
                preview_clean_workbook(source, drop_duplicates=True), (3, 2)
            )
            result = CliRunner().invoke(cli, ["clean", str(source), "--drop-duplicates", "--dry-run"])

            self.assertEqual(result.exit_code, 0, result.output)
            self.assertIn("3 to 2 rows", result.output)
            self.assertIn("No workbook was written", result.output)
            self.assertFalse(output.exists())
            saved = load_workbook(source, read_only=True, data_only=True)
            try:
                self.assertEqual(list(saved.active.values), [
                    ("Value",), ("duplicate",), ("duplicate",), ("keep",),
                ])
            finally:
                saved.close()

    def test_dry_run_rejects_output_path(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "source.xlsx"
            workbook = Workbook()
            workbook.active.append(["Value"])
            workbook.save(source)
            output = Path(directory) / "result.xlsx"

            result = CliRunner().invoke(
                cli, ["clean", str(source), "--dry-run", "--output", str(output)]
            )

            self.assertNotEqual(result.exit_code, 0)
            self.assertIn("cannot be combined", result.output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
from click.testing import CliRunner
from openpyxl import Workbook

from xlcli.cli import cli
from xlcli.data_cleaning import clean_dataframe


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


if __name__ == "__main__":
    unittest.main()

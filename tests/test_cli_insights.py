import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd
from click.testing import CliRunner
from click.utils import strip_ansi
from openpyxl import Workbook

from xlcli.cli import cli


class InsightsTests(unittest.TestCase):
    def test_reports_populated_columns_on_named_sheet_with_missing_data(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "orders.xlsx"
            workbook = Workbook()
            sheet = workbook.create_sheet("Monthly Orders")
            sheet.append(["Name", "Revenue", "Unused", "Region"])
            sheet.append(["Alice", 20, None, "East"])
            sheet.append(["Ben", None, None, "West"])
            sheet.append(["Chao", 10, None, "East"])
            workbook.save(path)
            result = CliRunner().invoke(cli, ["insights", str(path), "--sheet", "Monthly Orders"])

        self.assertEqual(result.exit_code, 0, result.output)
        output = strip_ansi(result.output)
        self.assertIn("Highest : 20 (Alice)", output)
        self.assertIn("Lowest  : 10 (Chao)", output)
        self.assertIn("Average : 15", output)
        self.assertIn("Region Distribution:", result.output)
        self.assertIn("Unused: 3 (100.0%)", output)

    def test_includes_string_dtype_but_omits_empty_distributions(self):
        frame = pd.DataFrame({
            "Region": pd.Series(["East", "East", "West"], dtype="string"),
            "Unused": pd.Series([None, None, None], dtype="string"),
        })
        with patch("xlcli.cli.load_df", return_value=frame), patch(
            "xlcli.cli.pick_excel", return_value="orders.xlsx"
        ):
            result = CliRunner().invoke(cli, ["insights", "orders.xlsx"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Region Distribution:", result.output)
        self.assertIn("(67%)", result.output)
        self.assertNotIn("Unused Distribution:", result.output)

    def test_reports_missing_value_counts_and_percentages(self):
        frame = pd.DataFrame({
            "Department": ["Sales", None, "Finance"],
            "Unused": [None, None, None],
        })
        with patch("xlcli.cli.load_df", return_value=frame), patch(
            "xlcli.cli.pick_excel", return_value="orders.xlsx"
        ):
            result = CliRunner().invoke(cli, ["insights", "orders.xlsx"])

        self.assertEqual(result.exit_code, 0, result.output)
        output = strip_ansi(result.output)
        self.assertIn("Missing Values:", output)
        self.assertIn("Department: 1 (33.3%)", output)
        self.assertIn("Unused: 3 (100.0%)", output)

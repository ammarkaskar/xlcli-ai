import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from click.testing import CliRunner
from openpyxl import Workbook, load_workbook

from xlcli.cli import cli


class CLIOutputOptionTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "sales.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Product", "Revenue"])
        sheet.append(["Pen", 10])
        sheet.append(["Book", 20])
        workbook.save(self.path)
        self.runner = CliRunner()

    def run_ask(self, output_path):
        with patch("xlcli.cli.natural_language_to_sql", return_value="SELECT Product, Revenue FROM df"):
            return self.runner.invoke(
                cli, ["ask", str(self.path), "show sales", "--output", str(output_path)]
            )

    def test_ask_exports_results_to_csv(self):
        output = Path(self.directory.name) / "results.csv"
        result = self.run_ask(output)

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Saved 2 result row(s)", result.output)
        with output.open(newline="", encoding="utf-8") as stream:
            self.assertEqual(list(csv.DictReader(stream)), [
                {"Product": "Pen", "Revenue": "10"},
                {"Product": "Book", "Revenue": "20"},
            ])

    def test_ask_exports_results_to_xlsx(self):
        output = Path(self.directory.name) / "results.xlsx"
        result = self.run_ask(output)

        self.assertEqual(result.exit_code, 0, result.output)
        workbook = load_workbook(output, read_only=True, data_only=True)
        self.addCleanup(workbook.close)
        self.assertEqual(list(workbook.active.values), [
            ("Product", "Revenue"), ("Pen", 10), ("Book", 20),
        ])

    def test_ask_rejects_unsupported_output_and_source_overwrite(self):
        unsupported = self.run_ask(Path(self.directory.name) / "results.json")
        self.assertNotEqual(unsupported.exit_code, 0)
        self.assertIn(".csv or .xlsx", unsupported.output)

        overwrite = self.run_ask(self.path)
        self.assertNotEqual(overwrite.exit_code, 0)
        self.assertIn("different from the source workbook", overwrite.output)

if __name__ == "__main__":
    unittest.main()

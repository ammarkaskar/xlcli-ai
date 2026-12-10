import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from click.testing import CliRunner
from openpyxl import Workbook, load_workbook
import pandas as pd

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

    def test_csv_export_escapes_formula_like_text_but_keeps_numbers(self):
        output = Path(self.directory.name) / "untrusted.csv"
        with patch(
            "xlcli.cli.natural_language_to_sql",
            return_value="SELECT Product, Revenue FROM df",
        ), patch(
            "xlcli.cli.run_sql_on_dataframe",
            return_value=pd.DataFrame(
                {"Product": ["=1+1", "  @SUM(A1:A2)", "safe"], "Revenue": [-12, 0, 5]}
            ),
        ):
            result = self.runner.invoke(
                cli, ["ask", str(self.path), "show sales", "--output", str(output)]
            )

        self.assertEqual(result.exit_code, 0, result.output)
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual([row["Product"] for row in rows], ["'=1+1", "'  @SUM(A1:A2)", "safe"])
        self.assertEqual([row["Revenue"] for row in rows], ["-12", "0", "5"])

    def test_xlsx_export_stores_formula_like_text_as_plain_text(self):
        output = Path(self.directory.name) / "untrusted.xlsx"
        with patch(
            "xlcli.cli.natural_language_to_sql",
            return_value="SELECT Product FROM df",
        ), patch(
            "xlcli.cli.run_sql_on_dataframe",
            return_value=pd.DataFrame({"Product": ["=1+1"]}),
        ):
            result = self.runner.invoke(
                cli, ["ask", str(self.path), "show sales", "--output", str(output)]
            )

        self.assertEqual(result.exit_code, 0, result.output)
        workbook = load_workbook(output, data_only=False)
        self.addCleanup(workbook.close)
        cell = workbook.active["A2"]
        self.assertEqual(cell.value, "'=1+1")
        self.assertEqual(cell.data_type, "s")

if __name__ == "__main__":
    unittest.main()

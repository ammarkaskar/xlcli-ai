import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from click.testing import CliRunner
from openpyxl import Workbook

from xlcli.cli import cli


class ViewLimitTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "sample.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Item"])
        sheet.append(["first"])
        sheet.append(["second"])
        workbook.save(self.path)
        self.runner = CliRunner()

    def test_view_limit_bounds_display_and_reports_omitted_rows(self):
        result = self.runner.invoke(cli, ["view", str(self.path), "--limit", "1"])

        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("first", result.output)
        self.assertNotIn("second", result.output)
        self.assertIn("Showing 1 of 2 rows", result.output)

    def test_view_rejects_nonpositive_limit(self):
        result = self.runner.invoke(cli, ["view", str(self.path), "--limit", "0"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("x>=1", result.output)


if __name__ == "__main__":
    unittest.main()

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from click.testing import CliRunner
from openpyxl import Workbook

from xlcli.cli import cli


class SheetSelectionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "sample.xlsx"
        workbook = Workbook()
        workbook.active.append(["Value"])
        workbook.active.append(["from first sheet"])
        other = workbook.create_sheet("Weekly Sales")
        other.append(["Value"])
        other.append(["from second sheet"])
        workbook.save(self.path)
        self.runner = CliRunner()

    def test_view_accepts_name_and_index(self):
        for selector in ("Weekly Sales", "1"):
            with self.subTest(selector=selector):
                result = self.runner.invoke(cli, ["view", str(self.path), "--sheet", selector])
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertIn("from second sheet", result.output)
                self.assertNotIn("from first sheet", result.output)

    def test_view_defaults_to_first_sheet(self):
        result = self.runner.invoke(cli, ["view", str(self.path)])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("from first sheet", result.output)

    def test_ask_and_chat_load_the_named_sheet(self):
        for command, arguments, input_text in (
            ("ask", ["Show the value"], None),
            ("chat", [], "Show the value\nexit\n"),
        ):
            with self.subTest(command=command), patch(
                "xlcli.cli.natural_language_to_sql", return_value="SELECT Value FROM df"
            ) as generate:
                result = self.runner.invoke(
                    cli,
                    [command, str(self.path), *arguments, "--sheet", "Weekly Sales"],
                    input=input_text,
                )
                self.assertEqual(result.exit_code, 0, result.output)
                self.assertIn("from second sheet", result.output)
                self.assertEqual(generate.call_args.args[1]["Value"].tolist(), ["from second sheet"])

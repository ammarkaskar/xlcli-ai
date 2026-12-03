import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from xlcli.data_cleaning import clean_workbook


class CleanWorkbookPreservationTests(unittest.TestCase):
    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        self.directory = Path(temporary_directory.name)

    def make_workbook(self, path):
        workbook = Workbook()
        first = workbook.active
        first.title = "Orders"
        first.append([" Item ", "Quantity"])
        first.append(["  Pen  ", 1])
        first.append(["  Pen  ", 1])
        first.append([" Book ", 2])
        first["A1"].font = Font(bold=True)
        first["B2"].number_format = "0.00"

        archive = workbook.create_sheet("Archive")
        archive.append(["Total", "Status"])
        archive["A2"] = "=1+2"
        archive["B1"].number_format = "@"
        workbook.save(path)

    def test_cleaning_preserves_workbook_sheets_formulas_and_styles(self):
        source = self.directory / "orders.xlsx"
        output = self.directory / "cleaned.xlsx"
        self.make_workbook(source)

        with self.assertWarnsRegex(UserWarning, "Formula references.*may need review"):
            result = clean_workbook(source, sheet="Orders", output=output, drop_duplicates=True)

        self.assertEqual(result, (output, 3, 2))
        original = load_workbook(source, data_only=False)
        cleaned = load_workbook(output, data_only=False)
        self.addCleanup(original.close)
        self.addCleanup(cleaned.close)
        self.assertEqual(original["Orders"]["A2"].value, "  Pen  ")
        self.assertEqual(cleaned.sheetnames, ["Orders", "Archive"])
        self.assertEqual([cleaned["Orders"].cell(1, col).value for col in (1, 2)], ["Item", "Quantity"])
        self.assertEqual(cleaned["Orders"]["A2"].value, "Pen")
        self.assertEqual(cleaned["Orders"]["A3"].value, "Book")
        self.assertTrue(cleaned["Orders"]["A1"].font.bold)
        self.assertEqual(cleaned["Orders"]["B2"].number_format, "0.00")
        self.assertEqual(cleaned["Archive"]["A2"].value, "=1+2")
        self.assertEqual(cleaned["Archive"]["B1"].number_format, "@")

    def test_cleaning_preserves_formula_cells_in_selected_sheet(self):
        source = self.directory / "formulas.xlsx"
        output = self.directory / "formulas_cleaned.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Value", "Calculated"])
        sheet.append([2, "=A2*2"])
        workbook.save(source)

        clean_workbook(source, output=output)

        cleaned = load_workbook(output, data_only=False)
        self.addCleanup(cleaned.close)
        self.assertEqual(cleaned.active["A2"].value, 2)
        self.assertEqual(cleaned.active["B2"].value, "=A2*2")

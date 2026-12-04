import unittest
from unittest.mock import patch

from xlcli.cli import pick_excel


class ExcelFileDiscoveryTests(unittest.TestCase):
    def test_finds_uppercase_excel_extension_and_skips_directories(self):
        with patch(
            "xlcli.cli.os.listdir",
            return_value=["notes.txt", "sales.XLSX", "archive.xls"],
        ), patch(
            "xlcli.cli.os.path.isfile",
            side_effect=lambda path: path == "sales.XLSX",
        ):
            selected = pick_excel()

        self.assertEqual(selected, "sales.XLSX")


if __name__ == "__main__":
    unittest.main()

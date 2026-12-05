import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import Workbook

from xlcli.cli import load_df
from xlcli.query_engine import run_sql_on_dataframe


class ColumnNormalizationTests(unittest.TestCase):
    def test_normalized_header_collisions_receive_unique_names(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "headers.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(["Gross Sales", "Gross_Sales", "Gross_Sales_2"])
            sheet.append([10, 20, 30])
            workbook.save(path)

            frame = load_df(str(path), "0")

        self.assertEqual(
            list(frame.columns), ["Gross_Sales", "Gross_Sales_3", "Gross_Sales_2"]
        )
        result = run_sql_on_dataframe(
            'SELECT "Gross_Sales", "Gross_Sales_3", "Gross_Sales_2" FROM df',
            frame,
        )
        self.assertEqual(result.iloc[0].tolist(), [10, 20, 30])


if __name__ == "__main__":
    unittest.main()

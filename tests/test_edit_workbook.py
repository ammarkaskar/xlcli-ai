from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
import pandas as pd

from xlcli.cli import get_sheet_headers, load_df, save_df


def make_workbook(path):
    workbook = Workbook()
    first = workbook.active
    first.title = "Summary"
    first.append(["Order_ID", "Customer Name"])
    first.append([1, "A"])
    first.append([2, "B"])
    first["A1"].font = Font(bold=True)

    orders = workbook.create_sheet("Orders")
    orders.append(["Order_ID", "Customer Name"])
    orders.append([1, "A"])
    orders.append([2, "B"])

    detail = workbook.create_sheet("Details")
    detail.append(["Total", "Status"])
    detail.append([10, "Open"])
    detail["A2"] = "=1+9"
    detail["B1"].number_format = "@"
    workbook.save(path)


def test_save_df_preserves_other_worksheets_and_original_headers(tmp_path):
    path = tmp_path / "orders.xlsx"
    make_workbook(path)
    headers = get_sheet_headers(path, "Orders")
    edited = load_df(path, "Orders")
    edited.loc[0, "Customer_Name"] = "Updated"

    save_df(edited, path, sheet="Orders", headers=headers)

    workbook = load_workbook(path, data_only=False)
    assert workbook.sheetnames == ["Summary", "Orders", "Details"]
    assert [cell.value for cell in workbook["Orders"][1]][:2] == ["Order_ID", "Customer Name"]
    assert workbook["Orders"]["B2"].value == "Updated"
    assert workbook["Summary"]["A1"].font.bold is True
    assert workbook["Details"]["A2"].value == "=1+9"
    assert workbook["Details"]["B1"].number_format == "@"


def test_save_df_removes_deleted_rows_only_from_selected_sheet(tmp_path):
    path = tmp_path / "orders.xlsx"
    make_workbook(path)
    headers = get_sheet_headers(path, 0)
    edited = load_df(path, 0).iloc[:1]

    save_df(edited, path, sheet=0, headers=headers)

    workbook = load_workbook(path, data_only=False)
    assert workbook["Summary"].max_row == 2
    assert workbook["Summary"]["B2"].value == "A"
    assert workbook["Details"]["A2"].value == "=1+9"


def test_save_df_rejects_header_mismatch_without_writing(tmp_path):
    path = tmp_path / "orders.xlsx"
    make_workbook(path)
    edited = pd.DataFrame({"only_one": [1]})

    try:
        save_df(edited, path, sheet=0, headers=["A", "B"])
    except ValueError as exc:
        assert "Header count" in str(exc)
    else:
        raise AssertionError("Expected a header count validation error")

    workbook = load_workbook(path, data_only=False)
    assert workbook["Summary"]["B2"].value == "A"

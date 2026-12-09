"""Data-cleaning helpers for Excel workbooks."""

from __future__ import annotations

import os
import shutil
import warnings

import pandas as pd
from openpyxl import load_workbook


def clean_dataframe(
    df: pd.DataFrame,
    *,
    trim_whitespace: bool = True,
    drop_duplicates: bool = False,
    drop_missing: bool = False,
    fill_missing: str | None = None,
) -> pd.DataFrame:
    """Return a cleaned copy of *df* using only the requested operations."""
    if drop_missing and fill_missing is not None:
        raise ValueError("--drop-missing cannot be combined with --fill-missing.")

    cleaned = df.copy()

    if trim_whitespace:
        cleaned.columns = [
            column.strip() if isinstance(column, str) else column
            for column in cleaned.columns
        ]
        for column in cleaned.select_dtypes(include=["object", "string"]).columns:
            cleaned[column] = cleaned[column].map(
                lambda value: value.strip() if isinstance(value, str) else value
            )

    if drop_duplicates:
        cleaned = cleaned.drop_duplicates()
    if drop_missing:
        cleaned = cleaned.dropna()
    if fill_missing is not None:
        cleaned = cleaned.fillna(fill_missing)

    return cleaned


def _resolve_sheet_name(workbook, sheet: str | int) -> str:
    if isinstance(sheet, int):
        if sheet < 0 or sheet >= len(workbook.sheet_names):
            raise ValueError(
                f"Sheet index {sheet} is out of range; workbook has "
                f"{len(workbook.sheet_names)} sheet(s)."
            )
        return workbook.sheet_names[sheet]
    if sheet not in workbook.sheet_names:
        raise ValueError(
            f"Sheet '{sheet}' not found. Available sheets: "
            + ", ".join(workbook.sheet_names)
        )
    return sheet


def preview_clean_workbook(
    excel_file: str,
    *,
    sheet: str | int = 0,
    trim_whitespace: bool = True,
    drop_duplicates: bool = False,
    drop_missing: bool = False,
    fill_missing: str | None = None,
) -> tuple[int, int]:
    """Return row counts before and after cleaning without writing a file."""
    if not os.path.isfile(excel_file):
        raise FileNotFoundError(f"Excel file not found: {excel_file}")
    if drop_missing and fill_missing is not None:
        raise ValueError("--drop-missing cannot be combined with --fill-missing.")

    with pd.ExcelFile(excel_file) as workbook:
        selected_sheet = _resolve_sheet_name(workbook, sheet)
        frame = pd.read_excel(workbook, sheet_name=selected_sheet)

    cleaned = clean_dataframe(
        frame,
        trim_whitespace=trim_whitespace,
        drop_duplicates=drop_duplicates,
        drop_missing=drop_missing,
        fill_missing=fill_missing,
    )
    return len(frame), len(cleaned)


def _clean_xlsx_workbook(
    excel_file: str,
    output_file: str,
    selected_sheet: str,
    *,
    trim_whitespace: bool,
    drop_duplicates: bool,
    drop_missing: bool,
    fill_missing: str | None,
) -> tuple[str, int, int]:
    """Clean one sheet in a copy, retaining workbook structure and cell styles."""
    frame = pd.read_excel(excel_file, sheet_name=selected_sheet)
    cleaned = clean_dataframe(
        frame,
        trim_whitespace=trim_whitespace,
        drop_duplicates=drop_duplicates,
        drop_missing=drop_missing,
        fill_missing=fill_missing,
    )
    kept_rows = set(cleaned.index)

    shutil.copy2(excel_file, output_file)
    workbook = load_workbook(output_file, data_only=False)
    try:
        worksheet = workbook[selected_sheet]
        formula_cells = {
            (row_index, column_index)
            for row_index in kept_rows
            for column_index in range(len(frame.columns))
            if worksheet.cell(row=row_index + 2, column=column_index + 1).data_type == "f"
        }

        removed_rows = sorted(set(frame.index) - kept_rows, reverse=True)
        if removed_rows and any(
            cell.data_type == "f"
            for sheet_worksheet in workbook.worksheets
            for row in sheet_worksheet.iter_rows()
            for cell in row
        ):
            warnings.warn(
                "Rows were removed from a workbook containing formulas. "
                "Formula references are preserved as text but may need review "
                "because row deletion does not update them.",
                UserWarning,
                stacklevel=2,
            )
        for row_index in removed_rows:
            worksheet.delete_rows(row_index + 2, 1)

        for column_index in range(len(cleaned.columns)):
            header_cell = worksheet.cell(row=1, column=column_index + 1)
            header = header_cell.value
            if trim_whitespace and isinstance(header, str):
                header_cell.value = header.strip()

        for new_row_index, (source_row_index, row) in enumerate(cleaned.iterrows(), start=2):
            for column_index, value in enumerate(row, start=1):
                if (source_row_index, column_index - 1) in formula_cells:
                    continue
                if pd.isna(value):
                    value = None
                elif hasattr(value, "item"):
                    value = value.item()
                worksheet.cell(row=new_row_index, column=column_index, value=value)

        workbook.save(output_file)
    finally:
        workbook.close()

    return output_file, len(frame), len(cleaned)


def clean_workbook(
    excel_file: str,
    *,
    sheet: str | int = 0,
    output: str | None = None,
    trim_whitespace: bool = True,
    drop_duplicates: bool = False,
    drop_missing: bool = False,
    fill_missing: str | None = None,
) -> tuple[str, int, int]:
    """Clean one worksheet and save a cleaned copy of the workbook."""
    if not os.path.isfile(excel_file):
        raise FileNotFoundError(f"Excel file not found: {excel_file}")
    if drop_missing and fill_missing is not None:
        raise ValueError("--drop-missing cannot be combined with --fill-missing.")

    output_file = output or os.path.splitext(excel_file)[0] + "_cleaned.xlsx"
    if os.path.abspath(output_file) == os.path.abspath(excel_file):
        raise ValueError("Output must be a different file so the original stays unchanged.")
    if os.path.splitext(output_file)[1].lower() != ".xlsx":
        raise ValueError("Output must use the .xlsx extension.")

    with pd.ExcelFile(excel_file) as workbook:
        selected_sheet = _resolve_sheet_name(workbook, sheet)

        if os.path.splitext(excel_file)[1].lower() == ".xlsx":
            return _clean_xlsx_workbook(
                excel_file,
                output_file,
                selected_sheet,
                trim_whitespace=trim_whitespace,
                drop_duplicates=drop_duplicates,
                drop_missing=drop_missing,
                fill_missing=fill_missing,
            )

        selected_before = 0
        selected_after = 0
        with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
            for sheet_name in workbook.sheet_names:
                frame = pd.read_excel(workbook, sheet_name=sheet_name)
                if sheet_name == selected_sheet:
                    selected_before = len(frame)
                    frame = clean_dataframe(
                        frame,
                        trim_whitespace=trim_whitespace,
                        drop_duplicates=drop_duplicates,
                        drop_missing=drop_missing,
                        fill_missing=fill_missing,
                    )
                    selected_after = len(frame)
                frame.to_excel(writer, sheet_name=sheet_name, index=False)

    return output_file, selected_before, selected_after

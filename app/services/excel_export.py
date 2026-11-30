"""Module 6 Native Excel (.xlsx) Export service using openpyxl."""

from __future__ import annotations

import io
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def build_excel_workbook(
    sheet_name: str,
    headers: list[tuple[str, str]],
    rows: Iterable[dict],
) -> bytes:
    """Build a styled .xlsx workbook in memory from (field_key, column_title) pairs and dict rows."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10.5, color="0F172A")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    # Header row
    for col_idx, (_, title) in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=title)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"

    col_widths = [max(len(title) + 4, 12) for _, title in headers]

    # Data rows
    for row_idx, item in enumerate(rows, start=2):
        for col_idx, (key, _) in enumerate(headers, start=1):
            val = item.get(key, "")
            if isinstance(val, (list, dict)):
                val = ", ".join(str(x) for x in val) if isinstance(val, list) else str(val)
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = body_font
            cell.border = border
            cell.alignment = Alignment(vertical="center")
            if row_idx % 2 == 1:
                cell.fill = zebra_fill
            text_len = len(str(val or ""))
            if text_len + 3 > col_widths[col_idx - 1]:
                col_widths[col_idx - 1] = min(text_len + 3, 46)

    for col_idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(1, ws.max_row)}"

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()

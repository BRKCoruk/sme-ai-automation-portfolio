"""Export processed invoices into a clean multi-tab Excel workbook and CSV files."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from schemas import InvoiceProcessingResult

APPROVED_COLUMNS_EN = [
    ("source_file", "Source File"),
    ("vendor", "Vendor"),
    ("invoice_date", "Invoice Date"),
    ("invoice_number", "Invoice Number"),
    ("subtotal", "Subtotal"),
    ("vat_amount", "VAT Amount"),
    ("total_amount", "Total Amount"),
    ("currency", "Currency"),
    ("confidence", "Confidence"),
]

REVIEW_COLUMNS_EN = APPROVED_COLUMNS_EN + [
    ("review_reasons", "Review Reasons"),
    ("error", "Error"),
]

APPROVED_COLUMNS_TR = [
    ("source_file", "Kaynak Dosya"),
    ("vendor", "Satıcı"),
    ("invoice_date", "Fatura Tarihi"),
    ("invoice_number", "Fatura No"),
    ("subtotal", "Ara Toplam"),
    ("vat_amount", "KDV Tutarı"),
    ("total_amount", "Genel Toplam"),
    ("currency", "Para Birimi"),
    ("confidence", "Güven"),
]

REVIEW_COLUMNS_TR = APPROVED_COLUMNS_TR + [
    ("review_reasons", "İnceleme Nedenleri"),
    ("error", "Hata"),
]

APPROVED_COLUMNS = APPROVED_COLUMNS_EN
REVIEW_COLUMNS = REVIEW_COLUMNS_EN

SHEET_NAMES = {
    "en": ("Approved", "Needs_Review"),
    "tr": ("Onaylananlar", "Inceleme_Gerekenler"),
}


@dataclass(frozen=True)
class ExportReport:
    """Paths and counts produced by ``export_results``."""

    excel_path: Path
    approved_csv_path: Path
    needs_review_csv_path: Path
    total: int
    approved_count: int
    needs_review_count: int


def _write_sheet(ws, rows: list[dict[str, str | float | None]], columns: list[tuple[str, str]], header_hex: str) -> None:
    header_fill = PatternFill(start_color=header_hex, end_color=header_hex, fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    headers = [label for _, label in columns]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="left", vertical="center")

    for row_data in rows:
        ws.append([row_data.get(key, "") for key, _ in columns])

    amount_keys = {"subtotal", "vat_amount", "total_amount"}
    for row_idx in range(2, len(rows) + 2):
        for col_idx, (key, _) in enumerate(columns, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            if key in amount_keys:
                cell.number_format = "#,##0.00"
            elif key == "confidence":
                cell.number_format = "0.0%"

    for col_idx, (key, label) in enumerate(columns, start=1):
        max_len = max(
            [len(label)] + [len(str(row.get(key, "") or "")) for row in rows],
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 48)

    ws.freeze_panes = "A2"


def _write_csv(path: Path, rows: list[dict[str, str | float | None]], columns: list[tuple[str, str]]) -> None:
    field_keys = [key for key, _ in columns]
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=field_keys, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def export_results(
    results: list[InvoiceProcessingResult],
    output_dir: Path,
    lang: str = "en",
) -> ExportReport:
    """Split results into Approved/Needs_Review (or Turkish equivalents) Excel tabs and CSVs."""
    normalized_lang = "tr" if (lang or "").strip().lower() == "tr" else "en"
    approved_title, review_title = SHEET_NAMES[normalized_lang]
    approved_cols = APPROVED_COLUMNS_TR if normalized_lang == "tr" else APPROVED_COLUMNS_EN
    review_cols = REVIEW_COLUMNS_TR if normalized_lang == "tr" else REVIEW_COLUMNS_EN

    output_dir.mkdir(parents=True, exist_ok=True)

    approved_rows = [r.to_flat_row() for r in results if r.status == "approved"]
    review_rows = [r.to_flat_row() for r in results if r.status == "needs_review"]

    excel_path = output_dir / "invoices_report.xlsx"
    wb = Workbook()
    approved_ws = wb.active
    approved_ws.title = approved_title
    _write_sheet(approved_ws, approved_rows, approved_cols, header_hex="1B365D")

    review_ws = wb.create_sheet(title=review_title)
    _write_sheet(review_ws, review_rows, review_cols, header_hex="991B1B")
    wb.save(excel_path)

    approved_csv = output_dir / "approved.csv"
    review_csv = output_dir / "needs_review.csv"
    _write_csv(approved_csv, approved_rows, approved_cols)
    _write_csv(review_csv, review_rows, review_cols)

    return ExportReport(
        excel_path=excel_path,
        approved_csv_path=approved_csv,
        needs_review_csv_path=review_csv,
        total=len(results),
        approved_count=len(approved_rows),
        needs_review_count=len(review_rows),
    )

"""Generate 5 realistic, varied sample PDF invoices for Demo 1 testing and video demos.

All documents use synthetic companies and ASCII-safe Helvetica text so ReportLab
renders reliably across Windows, Linux, and macOS without extra font dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


@dataclass(frozen=True)
class LineItem:
    description: str
    qty: str
    unit_price: str
    amount: str


@dataclass(frozen=True)
class SampleInvoiceSpec:
    filename: str
    title: str
    vendor_name: str
    vendor_address: list[str]
    bill_to: list[str]
    meta_lines: list[tuple[str, str]]
    items: list[LineItem]
    summary_lines: list[tuple[str, str]]
    footer_note: str


SAMPLES: list[SampleInvoiceSpec] = [
    SampleInvoiceSpec(
        filename="inv_001_acme_cloud_usd.pdf",
        title="INVOICE",
        vendor_name="Acme Cloud Systems Inc.",
        vendor_address=[
            "548 Market Street, Suite 41200",
            "San Francisco, CA 94104, USA",
            "Tax ID: US-94-3829104",
        ],
        bill_to=[
            "Marmara Retail Ops Ltd.",
            "Buyukdere Cad. No: 120, Sisli",
            "Istanbul, Turkey",
        ],
        meta_lines=[
            ("Invoice Number:", "INV-2026-0041"),
            ("Invoice Date:", "2026-11-12"),
            ("Due Date:", "2026-12-12"),
            ("Currency:", "USD"),
        ],
        items=[
            LineItem("Managed Cloud Cluster (Production)", "1", "$850.00", "$850.00"),
            LineItem("Automated Backup Storage (2 TB)", "1", "$200.00", "$200.00"),
            LineItem("24/7 SLA Support Add-on", "1", "$150.00", "$150.00"),
        ],
        summary_lines=[
            ("Subtotal:", "$1,200.00"),
            ("VAT / Tax (10%):", "$120.00"),
            ("Total Amount Due:", "$1,320.00"),
        ],
        footer_note="Payment terms: Net 30 via ACH or Wire Transfer. Thank you for your business.",
    ),
    SampleInvoiceSpec(
        filename="inv_002_nordic_logistics_eur.pdf",
        title="RECHNUNG / INVOICE",
        vendor_name="Nordic Freight & Logistics GmbH",
        vendor_address=[
            "Hafenstrasse 88",
            "20457 Hamburg, Germany",
            "VAT ID: DE298441023",
        ],
        bill_to=[
            "Ege Export Partners A.S.",
            "Ataturk OSB 10002 Sok. No: 14",
            "Izmir, Turkey",
        ],
        meta_lines=[
            ("Invoice No.:", "NL-2026-882"),
            ("Issue Date:", "18.11.2026"),
            ("Payment Terms:", "14 Days Net"),
            ("Currency:", "EUR"),
        ],
        items=[
            LineItem("LTL Road Freight Hamburg -> Izmir", "2", "1.050,00 EUR", "2.100,00 EUR"),
            LineItem("Customs Clearance & Export Docs", "1", "350,00 EUR", "350,00 EUR"),
        ],
        summary_lines=[
            ("Net Subtotal:", "2.450,00 EUR"),
            ("VAT (19% MwSt):", "465,50 EUR"),
            ("Gross Total:", "2.915,50 EUR"),
        ],
        footer_note="Please quote invoice number NL-2026-882 on your SEPA transfer.",
    ),
    SampleInvoiceSpec(
        filename="inv_003_anadolu_yazilim_try.pdf",
        title="E-FATURA / KURUMSAL FATURA",
        vendor_name="Anadolu Yazilim ve Danismanlik A.S.",
        vendor_address=[
            "ODTU Teknokent Gumus Blok No: 12",
            "Cankaya, Ankara, Turkiye",
            "VKN: 1230456789 | Vergi Dairesi: Baskent",
        ],
        bill_to=[
            "Bozkurt Makina Sanayi Ltd. Sti.",
            "Ostim OSB 1205 Cad. No: 42",
            "Yenimahalle, Ankara",
        ],
        meta_lines=[
            ("Fatura No:", "AYZ2026000194"),
            ("Fatura Tarihi:", "2026-11-25"),
            ("Senaryo:", "TICARIFATURA"),
            ("Para Birimi:", "TRY"),
        ],
        items=[
            LineItem("ERP Stok Modulu Bakim ve Destek", "1", "9.500,00 TRY", "9.500,00 TRY"),
            LineItem("API Entegrasyon Danismanligi (10 Saat)", "10", "550,00 TRY", "5.500,00 TRY"),
        ],
        summary_lines=[
            ("Mal Hizmet Toplam (Ara Toplam):", "15.000,00 TRY"),
            ("Hesaplanan KDV (%20):", "3.000,00 TRY"),
            ("Odenecek Toplam Tutar:", "18.000,00 TRY"),
        ],
        footer_note="Bu belge test ve otomasyon demosu amaciyla sentetik olarak uretilmistir.",
    ),
    SampleInvoiceSpec(
        filename="inv_004_pixelcraft_discount_gbp.pdf",
        title="TAX INVOICE",
        vendor_name="PixelCraft Studio Ltd.",
        vendor_address=[
            "24 Clerkenwell Road",
            "London EC1M 5PS, United Kingdom",
            "Company Reg: 11842901 | VAT: GB349201844",
        ],
        bill_to=[
            "Kuzey Commerce Ltd.",
            "Levent Mah. Karanfil Sok. No: 8",
            "Istanbul, Turkey",
        ],
        meta_lines=[
            ("Invoice Ref:", "PC-4092"),
            ("Invoice Date:", "2026-12-01"),
            ("PO Number:", "PO-9918"),
            ("Currency:", "GBP"),
        ],
        items=[
            LineItem("E-Commerce Landing Page Redesign", "1", "GBP 700.00", "GBP 700.00"),
            LineItem("Reusable Figma Component Library", "1", "GBP 300.00", "GBP 300.00"),
            LineItem("Returning Client Discount (15%)", "1", "-GBP 150.00", "-GBP 150.00"),
        ],
        summary_lines=[
            ("Subtotal (Net after discount):", "GBP 850.00"),
            ("UK VAT (20%):", "GBP 170.00"),
            ("Total Payable:", "GBP 1,020.00"),
        ],
        footer_note="BACS Payment: Sort Code 04-00-75 | Account 88219042.",
    ),
    SampleInvoiceSpec(
        filename="inv_005_messy_low_confidence.pdf",
        title="SCANNED RECEIPT / INVOICE (LOW QUALITY)",
        vendor_name="Hizli Ofis Tedarik ???",
        vendor_address=[
            "Address partially illegible in scan",
            "Tel: 0312-555-XXXX",
        ],
        bill_to=[
            "Cash / Walk-in Customer",
        ],
        meta_lines=[
            ("Invoice Number:", "[MISSING / TORN CORNER]"),
            ("Date:", "2026-12-?? (unclear stamp)"),
            ("Currency:", "TRY"),
        ],
        items=[
            LineItem("Office paper & toner bundle (unitemized)", "?", "?", "420.00"),
            LineItem("Courier surcharge (handwritten note)", "1", "?", "45.00"),
        ],
        summary_lines=[
            ("Subtotal:", "420.00 TRY"),
            ("VAT Amount:", "[illegible / smudged tax line]"),
            ("Total Paid (handwritten):", "540.00 TRY"),
        ],
        footer_note=(
            "OCR QUALITY WARNING: Missing invoice number, unclear date, and "
            "subtotal + VAT does not reconcile with handwritten total. Route to manual review."
        ),
    ),
]


def render_invoice_pdf(spec: SampleInvoiceSpec, output_path: Path) -> None:
    """Render a clean, readable invoice PDF to ``output_path``."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output_path), pagesize=A4)
    width, height = A4

    # Header band
    pdf.setFillColor(colors.HexColor("#1B365D"))
    pdf.rect(0, height - 34 * mm, width, 34 * mm, fill=1, stroke=0)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(20 * mm, height - 18 * mm, spec.vendor_name)
    pdf.setFont("Helvetica", 11)
    pdf.drawRightString(width - 20 * mm, height - 18 * mm, spec.title)

    # Vendor & Bill-To blocks
    y = height - 46 * mm
    pdf.setFillColor(colors.HexColor("#222222"))
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(20 * mm, y, "FROM:")
    pdf.drawString(110 * mm, y, "BILL TO:")

    pdf.setFont("Helvetica", 9.5)
    from_lines = [spec.vendor_name, *spec.vendor_address]
    for idx, line in enumerate(from_lines):
        pdf.drawString(20 * mm, y - (5.5 * (idx + 1)) * mm, line)
    for idx, line in enumerate(spec.bill_to):
        pdf.drawString(110 * mm, y - (5.5 * (idx + 1)) * mm, line)

    # Metadata box
    y = height - 86 * mm
    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.setFillColor(colors.HexColor("#F8FAFC"))
    pdf.rect(20 * mm, y - 24 * mm, width - 40 * mm, 26 * mm, fill=1, stroke=1)

    pdf.setFillColor(colors.HexColor("#0F172A"))
    for idx, (label, value) in enumerate(spec.meta_lines):
        row_y = y - (5.5 * idx + 4.5) * mm
        pdf.setFont("Helvetica-Bold", 9.5)
        pdf.drawString(24 * mm, row_y, label)
        pdf.setFont("Helvetica", 9.5)
        pdf.drawString(62 * mm, row_y, value)

    # Line items table header
    y = height - 118 * mm
    pdf.setFillColor(colors.HexColor("#1E293B"))
    pdf.rect(20 * mm, y, width - 40 * mm, 8 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 9.5)
    pdf.drawString(23 * mm, y + 2.5 * mm, "Description")
    pdf.drawRightString(125 * mm, y + 2.5 * mm, "Qty")
    pdf.drawRightString(155 * mm, y + 2.5 * mm, "Unit Price")
    pdf.drawRightString(187 * mm, y + 2.5 * mm, "Amount")

    # Line items rows
    pdf.setFillColor(colors.HexColor("#0F172A"))
    pdf.setFont("Helvetica", 9.5)
    row_y = y - 7 * mm
    for item in spec.items:
        pdf.drawString(23 * mm, row_y, item.description)
        pdf.drawRightString(125 * mm, row_y, item.qty)
        pdf.drawRightString(155 * mm, row_y, item.unit_price)
        pdf.drawRightString(187 * mm, row_y, item.amount)
        pdf.setStrokeColor(colors.HexColor("#E2E8F0"))
        pdf.line(20 * mm, row_y - 2.5 * mm, width - 20 * mm, row_y - 2.5 * mm)
        row_y -= 8 * mm

    # Totals block
    summary_y = row_y - 10 * mm
    for idx, (label, value) in enumerate(spec.summary_lines):
        is_last = idx == len(spec.summary_lines) - 1
        pdf.setFont("Helvetica-Bold" if is_last else "Helvetica", 10.5 if is_last else 9.5)
        pdf.drawRightString(150 * mm, summary_y, label)
        pdf.drawRightString(187 * mm, summary_y, value)
        summary_y -= 7 * mm

    # Footer note
    pdf.setFont("Helvetica-Oblique", 8.5)
    pdf.setFillColor(colors.HexColor("#475569"))
    pdf.drawString(20 * mm, 24 * mm, spec.footer_note[:105])
    if len(spec.footer_note) > 105:
        pdf.drawString(20 * mm, 19 * mm, spec.footer_note[105:])

    pdf.showPage()
    pdf.save()


def generate_all(output_dir: Path | None = None) -> list[Path]:
    """Generate all sample PDF invoices into ``output_dir``."""
    target_dir = output_dir or (Path(__file__).resolve().parents[1] / "sample_data")
    generated: list[Path] = []
    for spec in SAMPLES:
        pdf_path = target_dir / spec.filename
        render_invoice_pdf(spec, pdf_path)
        generated.append(pdf_path)
    return generated


if __name__ == "__main__":
    paths = generate_all()
    for p in paths:
        print(f"Generated: {p}")

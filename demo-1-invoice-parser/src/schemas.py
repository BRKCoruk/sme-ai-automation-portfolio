"""Strict Pydantic schemas and deterministic validation rules for Demo 1."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


_MISSING_SENTINELS = {
    "",
    "UNKNOWN",
    "N/A",
    "NA",
    "NONE",
    "NULL",
    "-",
    "MISSING",
    "ILLEGIBLE",
}


class InvoiceData(BaseModel):
    """Structured invoice payload produced by the LLM layer."""

    vendor: str = Field(..., description="Legal or trading name of the supplier/vendor.")
    invoice_date: str = Field(..., description="Invoice issue date in YYYY-MM-DD format.")
    invoice_number: str = Field(..., description="Unique invoice reference/number.")
    subtotal: float = Field(..., description="Net subtotal before VAT/tax.")
    vat_amount: float = Field(..., description="VAT or tax amount.")
    total_amount: float = Field(..., description="Gross total payable (subtotal + vat_amount).")
    currency: str = Field(..., description="3-letter ISO currency code such as USD, EUR, TRY, GBP.")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model extraction confidence 0..1.")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError(f"currency must be a 3-letter ISO code, got: {value!r}")
        return cleaned

    @field_validator("vendor", "invoice_date", "invoice_number")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class InvoiceProcessingResult(BaseModel):
    """Final deterministic routing record for a single invoice file."""

    source_file: str
    invoice: InvoiceData | None = None
    status: Literal["approved", "needs_review"]
    review_reasons: list[str] = Field(default_factory=list)
    error: str | None = None

    def to_flat_row(self) -> dict[str, str | float | None]:
        """Flatten result into a tabular dict suitable for Excel, CSV, and Google Sheets."""
        inv = self.invoice
        return {
            "source_file": self.source_file,
            "status": self.status,
            "vendor": inv.vendor if inv else "",
            "invoice_date": inv.invoice_date if inv else "",
            "invoice_number": inv.invoice_number if inv else "",
            "subtotal": inv.subtotal if inv else 0.0,
            "vat_amount": inv.vat_amount if inv else 0.0,
            "total_amount": inv.total_amount if inv else 0.0,
            "currency": inv.currency if inv else "",
            "confidence": inv.confidence if inv else 0.0,
            "review_reasons": "; ".join(self.review_reasons),
            "error": self.error or "",
        }


def _is_missing_token(value: str) -> bool:
    upper = value.strip().upper()
    return (
        upper in _MISSING_SENTINELS
        or "MISSING" in upper
        or "ILLEGIBLE" in upper
        or "?" in upper
    )


def evaluate_invoice(
    source_file: str,
    invoice: InvoiceData,
    confidence_threshold: float = 0.85,
) -> InvoiceProcessingResult:
    """Apply deterministic business checks on top of the LLM output.

    Any failed check routes the invoice to ``needs_review`` (Human-in-the-Loop).
    """
    reasons: list[str] = []

    if invoice.confidence < confidence_threshold:
        reasons.append(f"Low confidence ({invoice.confidence:.2f} < {confidence_threshold:.2f})")

    if _is_missing_token(invoice.invoice_number):
        reasons.append("Missing or illegible invoice number")

    if _is_missing_token(invoice.vendor):
        reasons.append("Missing or illegible vendor")

    if _is_missing_token(invoice.invoice_date) or len(invoice.invoice_date) != 10:
        reasons.append(f"Invalid or incomplete invoice date ({invoice.invoice_date!r})")

    if invoice.total_amount <= 0:
        reasons.append("Non-positive total amount")

    if abs((invoice.subtotal + invoice.vat_amount) - invoice.total_amount) > 0.05:
        reasons.append(
            f"Math mismatch: {invoice.subtotal:.2f} + {invoice.vat_amount:.2f} != {invoice.total_amount:.2f}"
        )

    status: Literal["approved", "needs_review"] = "needs_review" if reasons else "approved"
    return InvoiceProcessingResult(
        source_file=source_file,
        invoice=invoice,
        status=status,
        review_reasons=reasons,
    )

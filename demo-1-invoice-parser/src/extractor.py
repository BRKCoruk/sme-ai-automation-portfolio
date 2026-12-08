"""PDF text extraction and OpenAI-compatible structured invoice parsing."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from pypdf import PdfReader

from schemas import InvoiceData, InvoiceProcessingResult, evaluate_invoice

SYSTEM_PROMPT = """You are a strict financial document parser for SME accounting automation.
Extract invoice fields from the provided raw PDF text and return ONLY a valid JSON object
matching these exact keys:
- "vendor": string (the SELLER / ISSUER company name that issued the invoice — usually the very first company name at the top of the document and under FROM; NEVER pick the "BILL TO" / buyer / recipient company. Example: if "Acme Cloud Systems Inc." is at the top and "Marmara Retail Ops Ltd." appears later as the customer, vendor MUST be "Acme Cloud Systems Inc.")
- "invoice_date": string (ISO 8601 format YYYY-MM-DD; convert DD.MM.YYYY like 18.11.2026 to 2026-11-18; if unclear use "UNKNOWN")
- "invoice_number": string (exact invoice number/reference; if missing or illegible use "MISSING")
- "subtotal": number (float, net subtotal BEFORE VAT/tax and AFTER any discount; convert European decimals like "2.450,00" to 2450.0)
- "vat_amount": number (float, VAT/tax amount; if illegible or missing use 0.0)
- "total_amount": number (float, final gross total payable; convert European decimals like "2.915,50" to 2915.5)
- "currency": string (3-letter ISO code: USD, EUR, TRY, GBP, etc.)
- "confidence": number (float between 0.0 and 1.0)

Confidence rules (be strict):
- Give 0.90 - 0.99 ONLY when vendor, invoice_date, invoice_number, subtotal, vat_amount, total_amount, and currency are all clearly present and subtotal + vat_amount == total_amount.
- Give <= 0.60 whenever any field is marked missing/illegible/unclear, has question marks, contains an OCR warning, or subtotal + vat_amount does not equal total_amount.
"""


@dataclass(frozen=True)
class LLMConfig:
    """OpenAI-compatible client settings loaded from environment variables."""

    base_url: str
    api_key: str
    model: str
    confidence_threshold: float = 0.85
    timeout_seconds: float = 60.0

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> LLMConfig:
        load_dotenv(dotenv_path=env_file, override=False)
        return cls(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "llama3.1:8b"),
            confidence_threshold=float(os.getenv("INVOICE_CONFIDENCE_THRESHOLD", "0.85")),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "60.0")),
        )


def extract_text_from_pdf(pdf_path: Path) -> str:
    """Read all pages of a PDF file deterministically using pypdf."""
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    reader = PdfReader(str(pdf_path))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages).strip()
    if not text:
        raise ValueError(f"No extractable text found in PDF: {pdf_path.name}")
    return text


def _strip_json_fences(raw_content: str) -> str:
    cleaned = raw_content.strip()
    fence_match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


def extract_invoice_data(
    raw_text: str,
    config: LLMConfig,
    client: OpenAI | None = None,
) -> InvoiceData:
    """Call an OpenAI-compatible LLM endpoint and enforce strict Pydantic validation."""
    active_client = client or OpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        timeout=config.timeout_seconds,
    )

    response = active_client.chat.completions.create(
        model=config.model,
        temperature=0.0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Extract invoice JSON from this document:\n\n{raw_text}"},
        ],
    )
    content = response.choices[0].message.content or ""
    cleaned_json = _strip_json_fences(content)
    return InvoiceData.model_validate_json(cleaned_json)


def process_invoice_pdf(
    pdf_path: Path,
    config: LLMConfig,
    client: OpenAI | None = None,
) -> InvoiceProcessingResult:
    """Extract, validate, and route a single invoice PDF without crashing on bad files."""
    try:
        raw_text = extract_text_from_pdf(pdf_path)
        invoice = extract_invoice_data(raw_text, config=config, client=client)
        return evaluate_invoice(
            source_file=pdf_path.name,
            invoice=invoice,
            confidence_threshold=config.confidence_threshold,
        )
    except Exception as exc:  # noqa: BLE001 — fail-safe route to needs_review
        return InvoiceProcessingResult(
            source_file=pdf_path.name,
            invoice=None,
            status="needs_review",
            review_reasons=["Extraction or validation error"],
            error=str(exc),
        )


def process_directory(
    input_dir: Path,
    config: LLMConfig,
    client: OpenAI | None = None,
) -> list[InvoiceProcessingResult]:
    """Process every PDF in ``input_dir`` sorted by filename."""
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")

    active_client = client or OpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    pdf_files = sorted(input_dir.glob("*.pdf"))
    return [process_invoice_pdf(pdf_path, config=config, client=active_client) for pdf_path in pdf_files]

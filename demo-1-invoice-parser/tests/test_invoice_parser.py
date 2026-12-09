"""Unit tests for Demo 1 schemas, deterministic routing, Excel/CSV export, and FastAPI bridge."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from openpyxl import load_workbook

import api
from exporter import export_results
from extractor import LLMConfig, extract_text_from_pdf, process_directory
from schemas import InvoiceData, evaluate_invoice


class _StubCompletions:
    def __init__(self, payloads_by_keyword: dict[str, dict]) -> None:
        self._payloads = payloads_by_keyword

    def create(self, **kwargs):
        user_msg = kwargs["messages"][1]["content"]
        for keyword, payload in self._payloads.items():
            if keyword in user_msg:
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
                )
        raise ValueError("No matching stub payload for prompt")


class _StubOpenAI:
    def __init__(self, payloads_by_keyword: dict[str, dict]) -> None:
        self.chat = SimpleNamespace(completions=_StubCompletions(payloads_by_keyword))


def test_evaluate_invoice_approves_clean_record() -> None:
    inv = InvoiceData(
        vendor="Acme Cloud Systems Inc.",
        invoice_date="2026-11-12",
        invoice_number="INV-2026-0041",
        subtotal=1200.0,
        vat_amount=120.0,
        total_amount=1320.0,
        currency="usd",
        confidence=0.95,
    )
    assert inv.currency == "USD"
    result = evaluate_invoice("inv_001.pdf", inv, confidence_threshold=0.85)
    assert result.status == "approved"
    assert result.review_reasons == []


def test_evaluate_invoice_routes_low_confidence_and_math_mismatch_to_review() -> None:
    inv = InvoiceData(
        vendor="Hizli Ofis Tedarik ???",
        invoice_date="2026-12-??",
        invoice_number="MISSING",
        subtotal=420.0,
        vat_amount=0.0,
        total_amount=540.0,
        currency="TRY",
        confidence=0.55,
    )
    result = evaluate_invoice("inv_005.pdf", inv, confidence_threshold=0.85)
    assert result.status == "needs_review"
    assert len(result.review_reasons) >= 4


def test_extract_text_from_generated_sample_pdfs() -> None:
    sample_dir = Path(__file__).resolve().parents[1] / "sample_data"
    pdfs = sorted(sample_dir.glob("*.pdf"))
    assert len(pdfs) == 5
    for pdf in pdfs:
        text = extract_text_from_pdf(pdf)
        assert len(text) > 100


def test_process_directory_and_export_excel_csv(tmp_path: Path) -> None:
    sample_dir = Path(__file__).resolve().parents[1] / "sample_data"
    stub_client = _StubOpenAI(
        {
            "INV-2026-0041": {
                "vendor": "Acme Cloud Systems Inc.",
                "invoice_date": "2026-11-12",
                "invoice_number": "INV-2026-0041",
                "subtotal": 1200.0,
                "vat_amount": 120.0,
                "total_amount": 1320.0,
                "currency": "USD",
                "confidence": 0.98,
            },
            "NL-2026-882": {
                "vendor": "Nordic Freight & Logistics GmbH",
                "invoice_date": "2026-11-18",
                "invoice_number": "NL-2026-882",
                "subtotal": 2450.0,
                "vat_amount": 465.5,
                "total_amount": 2915.5,
                "currency": "EUR",
                "confidence": 0.96,
            },
            "AYZ2026000194": {
                "vendor": "Anadolu Yazilim ve Danismanlik A.S.",
                "invoice_date": "2026-11-25",
                "invoice_number": "AYZ2026000194",
                "subtotal": 15000.0,
                "vat_amount": 3000.0,
                "total_amount": 18000.0,
                "currency": "TRY",
                "confidence": 0.97,
            },
            "PC-4092": {
                "vendor": "PixelCraft Studio Ltd.",
                "invoice_date": "2026-12-01",
                "invoice_number": "PC-4092",
                "subtotal": 850.0,
                "vat_amount": 170.0,
                "total_amount": 1020.0,
                "currency": "GBP",
                "confidence": 0.95,
            },
            "OCR QUALITY WARNING": {
                "vendor": "Hizli Ofis Tedarik ???",
                "invoice_date": "UNKNOWN",
                "invoice_number": "MISSING",
                "subtotal": 420.0,
                "vat_amount": 0.0,
                "total_amount": 540.0,
                "currency": "TRY",
                "confidence": 0.45,
            },
        }
    )
    config = LLMConfig(base_url="http://localhost:11434/v1", api_key="ollama", model="llama3.1:8b")
    results = process_directory(sample_dir, config=config, client=stub_client)
    report = export_results(results, tmp_path)

    assert report.total == 5
    assert report.approved_count == 4
    assert report.needs_review_count == 1

    wb = load_workbook(report.excel_path)
    assert wb.sheetnames == ["Approved", "Needs_Review"]
    assert wb["Approved"].max_row == 5  # 1 header + 4 rows
    assert wb["Needs_Review"].max_row == 2  # 1 header + 1 row

    tr_dir = tmp_path / "tr_out"
    tr_report = export_results(results, tr_dir, lang="tr")
    tr_wb = load_workbook(tr_report.excel_path)
    assert tr_wb.sheetnames == ["Onaylananlar", "Inceleme_Gerekenler"]
    assert tr_wb["Onaylananlar"].max_row == 5
    assert tr_wb["Inceleme_Gerekenler"].max_row == 2

    with report.approved_csv_path.open("r", encoding="utf-8-sig") as handle:
        approved_csv_rows = list(csv.DictReader(handle))
    assert len(approved_csv_rows) == 4


def test_fastapi_health_and_extract_batch_with_monkeypatch(monkeypatch, tmp_path: Path) -> None:
    sample_dir = Path(__file__).resolve().parents[1] / "sample_data"
    fake_result = evaluate_invoice(
        "inv_001_acme_cloud_usd.pdf",
        InvoiceData(
            vendor="Acme Cloud Systems Inc.",
            invoice_date="2026-11-12",
            invoice_number="INV-2026-0041",
            subtotal=1200.0,
            vat_amount=120.0,
            total_amount=1320.0,
            currency="USD",
            confidence=0.98,
        ),
    )
    monkeypatch.setattr(api, "process_directory", lambda input_dir, config: [fake_result])

    client = TestClient(api.app)
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    batch_resp = client.post(
        "/api/v1/invoices/extract-batch",
        json={"input_dir": str(sample_dir), "output_dir": str(tmp_path)},
    )
    assert batch_resp.status_code == 200
    body = batch_resp.json()
    assert body["summary"]["approved_count"] == 1
    assert len(body["approved"]) == 1


def test_n8n_workflow_json_is_valid() -> None:
    wf_path = Path(__file__).resolve().parents[1] / "workflows" / "invoice-to-sheets.n8n.json"
    data = json.loads(wf_path.read_text(encoding="utf-8"))
    node_names = {node["name"] for node in data["nodes"]}
    assert "Extract Invoices (Python API)" in node_names
    assert "Google Sheets - Approved" in node_names
    assert "Google Sheets - Needs Review" in node_names
    assert "Telegram - Review Alert" in node_names

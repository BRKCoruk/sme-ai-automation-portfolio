"""Unified local FastAPI server exposing both Demo 1 and Demo 2 endpoints on port 8000."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI

REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO1_SRC = REPO_ROOT / "demo-1-invoice-parser" / "src"
DEMO2_SRC = REPO_ROOT / "demo-2-lead-triage" / "src"

for src_dir in (DEMO1_SRC, DEMO2_SRC):
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

import api as demo1_api  # noqa: E402
import triage_service as demo2_service  # noqa: E402
from lead_schemas import LeadTriageResponse  # noqa: E402

app = FastAPI(
    title="SME AI Automation Portfolio - Unified Local Bridge",
    version="0.1.0",
    description="Exposes Demo 1 (Invoice Parser) and Demo 2 (Lead Triage) endpoints on one port for n8n.",
)


@app.get("/health")
def health() -> dict[str, object]:
    demo1_health = demo1_api.health()
    return {
        "status": "ok",
        "model": demo1_health["model"],
        "llm_base_url": demo1_health["llm_base_url"],
        "endpoints": [
            "/api/v1/invoices/extract-batch",
            "/api/v1/leads/triage",
        ],
    }


app.add_api_route(
    "/api/v1/invoices/extract-batch",
    demo1_api.extract_batch,
    methods=["POST"],
)
app.add_api_route(
    "/api/v1/leads/triage",
    demo2_service.triage_lead,
    methods=["POST"],
    response_model=LeadTriageResponse,
)

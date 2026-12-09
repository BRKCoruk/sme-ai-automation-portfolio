"""Lightweight FastAPI bridge allowing n8n (Docker) to trigger Demo 1 batch extraction."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

SRC_DIR = Path(__file__).resolve().parent
DEMO_ROOT = SRC_DIR.parent
REPO_ROOT = DEMO_ROOT.parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from exporter import export_results  # noqa: E402
from extractor import LLMConfig, process_directory  # noqa: E402

app = FastAPI(
    title="SME Demo 1 - Invoice Parser Bridge",
    version="0.1.0",
    description="Extracts structured invoice fields from PDFs with HITL confidence routing.",
)


class ExtractBatchRequest(BaseModel):
    input_dir: str | None = None
    output_dir: str | None = None
    lang: str | None = None


@app.get("/health")
def health() -> dict[str, str]:
    config = LLMConfig.from_env(env_file=REPO_ROOT / ".env")
    return {"status": "ok", "model": config.model, "llm_base_url": config.base_url}


@app.post("/api/v1/invoices/extract-batch")
def extract_batch(payload: ExtractBatchRequest | None = None) -> dict[str, Any]:
    req = payload or ExtractBatchRequest()
    input_dir = Path(req.input_dir) if req.input_dir else (DEMO_ROOT / "sample_data")
    output_dir = Path(req.output_dir) if req.output_dir else (DEMO_ROOT / "output")

    if not input_dir.exists():
        raise HTTPException(status_code=400, detail=f"Input directory does not exist: {input_dir}")

    config = LLMConfig.from_env(env_file=REPO_ROOT / ".env")
    lang = req.lang or os.getenv("OUTPUT_LANG", "en")
    results = process_directory(input_dir, config=config)
    report = export_results(results, output_dir, lang=lang)

    return {
        "summary": {
            "total": report.total,
            "approved_count": report.approved_count,
            "needs_review_count": report.needs_review_count,
            "model": config.model,
            "confidence_threshold": config.confidence_threshold,
            "lang": lang,
        },
        "files": {
            "excel": str(report.excel_path),
            "approved_csv": str(report.approved_csv_path),
            "needs_review_csv": str(report.needs_review_csv_path),
        },
        "approved": [r.to_flat_row() for r in results if r.status == "approved"],
        "needs_review": [r.to_flat_row() for r in results if r.status == "needs_review"],
    }

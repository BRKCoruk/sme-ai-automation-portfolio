"""CLI entrypoint for Demo 1 batch invoice extraction."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from exporter import export_results  # noqa: E402
from extractor import LLMConfig, process_directory  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    demo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Extract PDF invoices into Excel & CSV with HITL routing.")
    parser.add_argument(
        "--input",
        type=Path,
        default=demo_root / "sample_data",
        help="Directory containing PDF invoices.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=demo_root / "output",
        help="Directory where Excel and CSV outputs will be written.",
    )
    parser.add_argument(
        "--lang",
        choices=["en", "tr"],
        default=None,
        help="Output spreadsheet language (default: OUTPUT_LANG env or 'en').",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON summary (helpful for n8n Execute Command or debugging).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path(__file__).resolve().parents[2]
    config = LLMConfig.from_env(env_file=repo_root / ".env")
    lang = args.lang or os.getenv("OUTPUT_LANG", "en")

    results = process_directory(args.input, config=config)
    report = export_results(results, args.output, lang=lang)

    payload = {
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

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(
            f"Processed {report.total} PDF(s): "
            f"{report.approved_count} approved, {report.needs_review_count} needs_review."
        )
        print(f"Excel report: {report.excel_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

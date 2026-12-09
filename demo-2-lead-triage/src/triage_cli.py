"""CLI runner for Demo 2 lead triage batch testing."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from lead_schemas import LeadSubmission  # noqa: E402
from triage_service import TriageConfig, classify_lead  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    demo_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Run Demo 2 AI lead triage on JSON lead submissions.")
    parser.add_argument(
        "--input",
        type=Path,
        default=demo_root / "sample_leads.json",
        help="Path to JSON file containing a list of lead submissions.",
    )
    parser.add_argument(
        "--lang",
        choices=["en", "tr"],
        default=None,
        help="Notification language (default: OUTPUT_LANG env or 'en').",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON triage results.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo_root = Path(__file__).resolve().parents[2]
    config = TriageConfig.from_env(env_file=repo_root / ".env")
    if args.lang:
        config = TriageConfig(
            base_url=config.base_url,
            api_key=config.api_key,
            model=config.model,
            confidence_threshold=config.confidence_threshold,
            timeout_seconds=config.timeout_seconds,
            output_lang=args.lang,
        )

    raw_items = json.loads(args.input.read_text(encoding="utf-8"))
    leads = [LeadSubmission.model_validate(item) for item in raw_items]
    results = [classify_lead(lead, config=config) for lead in leads]

    if args.json:
        print(json.dumps([r.model_dump() for r in results], indent=2, ensure_ascii=False))
    else:
        for res in results:
            print(
                f"- {res.lead.sender_name}: {res.decision.category} / {res.decision.urgency} "
                f"(conf={res.decision.confidence:.2f}) -> {res.recommended_action}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

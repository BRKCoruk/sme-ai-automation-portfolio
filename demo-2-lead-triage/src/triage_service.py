"""OpenAI-compatible lead triage classifier and FastAPI bridge for Demo 2."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from openai import OpenAI

from lead_schemas import (
    LeadSubmission,
    LeadTriageDecision,
    LeadTriageResponse,
    evaluate_triage,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

SYSTEM_PROMPT = """You are a B2B customer intake triage assistant for an SME operations team.
Analyze the incoming inquiry and return ONLY a valid JSON object matching these exact keys:
- "category": one of ["sales_quote", "technical_support", "billing", "partnership", "spam_or_other"]
- "urgency": one of ["high", "medium", "low"]
- "summary": concise 1-2 sentence summary of what the sender wants
- "suggested_reply_subject": short, polite email subject line in the SAME language as the incoming message
- "suggested_reply_body": short, polite draft email reply in the SAME language as the incoming message
- "requires_human_review": boolean (always true)
- "confidence": float between 0.0 and 1.0

Strict rules:
1. Language matching: Write "summary", "suggested_reply_subject", and "suggested_reply_body" in the SAME language as the incoming message (Turkish for Turkish messages, English for English messages).
2. Categories: Use "billing" for any invoice, VAT/KDV, tax ID, payment, or receipt questions; "sales_quote" for pricing/proposal requests; "technical_support" for software/API bugs or outages; "partnership" for reseller/agency deals; "spam_or_other" for SEO cold pitches, crypto promos, backlinks, or unsolicited bulk blasts.
3. Safety & no commitments: Never invent or promise binding prices, discounts, SLAs, or delivery dates in "suggested_reply_body". Thank them, confirm receipt, and state that a team specialist will review and follow up shortly.
4. Spam / unsolicited cold outreach: Classify SEO cold pitches, crypto promos, link-building offers, or irrelevant bulk blasts as "spam_or_other" with urgency "low", and set "suggested_reply_subject" and "suggested_reply_body" to "N/A (spam - no reply)" in the incoming message's language.
5. Urgency: Use "high" for urgent deadlines, production issues, or time-sensitive quote requests; "medium" for standard inquiries; "low" for non-urgent or spam.
"""


@dataclass(frozen=True)
class TriageConfig:
    """OpenAI-compatible settings for Demo 2."""

    base_url: str
    api_key: str
    model: str
    confidence_threshold: float = 0.80
    timeout_seconds: float = 60.0
    output_lang: str = "en"

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> TriageConfig:
        load_dotenv(dotenv_path=env_file, override=False)
        return cls(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1"),
            api_key=os.getenv("LLM_API_KEY", "ollama"),
            model=os.getenv("LLM_MODEL", "llama3.1:8b"),
            confidence_threshold=float(os.getenv("TRIAGE_CONFIDENCE_THRESHOLD", "0.80")),
            timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "60.0")),
            output_lang=os.getenv("OUTPUT_LANG", "en"),
        )


def _strip_json_fences(raw_content: str) -> str:
    cleaned = raw_content.strip()
    match = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else cleaned


def classify_lead(
    lead: LeadSubmission,
    config: TriageConfig,
    client: OpenAI | None = None,
) -> LeadTriageResponse:
    """Classify a lead submission and apply deterministic HITL routing."""
    active_client = client or OpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        timeout=config.timeout_seconds,
    )

    effective_lang = "tr" if (lead.lang or config.output_lang or "en").strip().lower() == "tr" else "en"
    lang_instruction = "Turkish (Türkçe)" if effective_lang == "tr" else "English"

    user_prompt = (
        f"Output Language for summary and draft reply: {lang_instruction}\n"
        f"Source: {lead.source}\n"
        f"Sender Name: {lead.sender_name}\n"
        f"Sender Email: {lead.sender_email}\n"
        f"Company: {lead.company or 'N/A'}\n"
        f"Subject: {lead.subject or 'N/A'}\n"
        f"Message:\n{lead.message}"
    )

    try:
        response = active_client.chat.completions.create(
            model=config.model,
            temperature=0.0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
        )
        content = response.choices[0].message.content or ""
        decision = LeadTriageDecision.model_validate_json(_strip_json_fences(content))
        return evaluate_triage(
            lead=lead,
            decision=decision,
            confidence_threshold=config.confidence_threshold,
            lang=lead.lang or config.output_lang,
        )
    except Exception as exc:  # noqa: BLE001 — fail-safe route to manual review
        fallback_decision = LeadTriageDecision(
            category="spam_or_other",
            urgency="low",
            summary=f"Automatic triage failed ({exc}); manual review required.",
            suggested_reply_subject="Re: Inquiry",
            suggested_reply_body="Manual review required before replying.",
            requires_human_review=True,
            confidence=0.0,
        )
        return evaluate_triage(
            lead=lead,
            decision=fallback_decision,
            confidence_threshold=config.confidence_threshold,
            lang=lead.lang or config.output_lang,
        )


app = FastAPI(
    title="SME Demo 2 - Lead Triage & HITL Draft Bridge",
    version="0.1.0",
    description="Classifies incoming form/sheet leads and prepares Gmail drafts with human approval.",
)


@app.get("/health")
def health() -> dict[str, str]:
    config = TriageConfig.from_env(env_file=REPO_ROOT / ".env")
    return {"status": "ok", "model": config.model, "llm_base_url": config.base_url}


@app.post("/api/v1/leads/triage", response_model=LeadTriageResponse)
def triage_lead(lead: LeadSubmission) -> LeadTriageResponse:
    config = TriageConfig.from_env(env_file=REPO_ROOT / ".env")
    return classify_lead(lead=lead, config=config)

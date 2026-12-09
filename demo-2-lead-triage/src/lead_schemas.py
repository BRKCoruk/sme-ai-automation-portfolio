"""Pydantic schemas and deterministic Human-in-the-Loop routing for Demo 2."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LeadSubmission(BaseModel):
    """Incoming form or Google Sheets row payload."""

    sender_name: str = Field(..., min_length=1)
    sender_email: str = Field(..., min_length=3)
    company: str = ""
    subject: str = ""
    message: str = Field(..., min_length=1)
    source: str = "web_form"
    lang: str | None = None

    @field_validator("sender_name", "sender_email", "company", "subject", "message", "source")
    @classmethod
    def strip_fields(cls, value: str) -> str:
        return value.strip()


class LeadTriageDecision(BaseModel):
    """Structured triage decision returned by the LLM layer."""

    category: Literal[
        "sales_quote",
        "technical_support",
        "billing",
        "partnership",
        "spam_or_other",
    ]
    urgency: Literal["high", "medium", "low"]
    summary: str = Field(..., min_length=1)
    suggested_reply_subject: str = Field(..., min_length=1)
    suggested_reply_body: str = Field(..., min_length=1)
    requires_human_review: bool = True
    confidence: float = Field(..., ge=0.0, le=1.0)


class LeadTriageResponse(BaseModel):
    """Final HITL decision payload consumed by n8n."""

    lead: LeadSubmission
    decision: LeadTriageDecision
    recommended_action: Literal["create_gmail_draft_and_notify", "manual_review_only"]
    notification_text: str
    safety_notice: str = "HITL enforced: Gmail draft only, never auto-sent."


def evaluate_triage(
    lead: LeadSubmission,
    decision: LeadTriageDecision,
    confidence_threshold: float = 0.80,
    lang: str = "en",
) -> LeadTriageResponse:
    """Apply deterministic HITL routing rules on top of the LLM classification."""
    normalized_lang = "tr" if (lang or "").strip().lower() == "tr" else "en"
    normalized_decision = decision
    if decision.urgency == "high" and not decision.requires_human_review:
        normalized_decision = decision.model_copy(update={"requires_human_review": True})

    is_spam_or_low_conf = (
        normalized_decision.category == "spam_or_other"
        or normalized_decision.confidence < confidence_threshold
    )

    recommended_action: Literal["create_gmail_draft_and_notify", "manual_review_only"] = (
        "manual_review_only" if is_spam_or_low_conf else "create_gmail_draft_and_notify"
    )

    urgency_prefix = "[HIGH URGENCY] " if normalized_decision.urgency == "high" else ""
    company_label = f" ({lead.company})" if lead.company else ""
    if normalized_lang == "tr":
        action_line = (
            "Gmail taslağı hazırlandı — onayınız bekleniyor."
            if recommended_action == "create_gmail_draft_and_notify"
            else "Spam veya düşük güven nedeniyle taslak oluşturulmadı — manuel inceleme gerekli."
        )
        notification_text = (
            f"{urgency_prefix}Yeni Talep Ön Değerlendirmesi\n"
            f"Gönderen: {lead.sender_name}{company_label} <{lead.sender_email}>\n"
            f"Kategori: {normalized_decision.category} | Aciliyet: {normalized_decision.urgency} "
            f"| Güven: {normalized_decision.confidence:.2f}\n"
            f"Özet: {normalized_decision.summary}\n"
            f"Durum: {action_line}"
        )
    else:
        action_line = (
            "Gmail draft ready — awaiting human approval."
            if recommended_action == "create_gmail_draft_and_notify"
            else "No draft created (spam or low confidence) — manual review required."
        )
        notification_text = (
            f"{urgency_prefix}New Lead Triage\n"
            f"Sender: {lead.sender_name}{company_label} <{lead.sender_email}>\n"
            f"Category: {normalized_decision.category} | Urgency: {normalized_decision.urgency} "
            f"| Confidence: {normalized_decision.confidence:.2f}\n"
            f"Summary: {normalized_decision.summary}\n"
            f"Status: {action_line}"
        )

    return LeadTriageResponse(
        lead=lead,
        decision=normalized_decision,
        recommended_action=recommended_action,
        notification_text=notification_text,
    )

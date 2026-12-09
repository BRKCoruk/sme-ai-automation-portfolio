"""Unit tests for Demo 2 lead triage schemas, HITL routing, FastAPI endpoint, and n8n JSON."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

import triage_service
from lead_schemas import LeadSubmission, LeadTriageDecision, evaluate_triage


class _StubCompletions:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def create(self, **kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(self._payload)))]
        )


class _StubOpenAI:
    def __init__(self, payload: dict) -> None:
        self.chat = SimpleNamespace(completions=_StubCompletions(payload))


def _sample_lead() -> LeadSubmission:
    return LeadSubmission(
        sender_name="Mehmet Kaya",
        sender_email="mehmet@anadolumakina.example.com",
        company="Anadolu Makina A.S.",
        subject="Acil teklif talebi",
        message="40 kullanici icin bu hafta Cuma gunune kadar fiyat teklifi rica ediyoruz.",
    )


def test_evaluate_triage_routes_high_urgency_quote_to_draft_and_notify() -> None:
    lead = _sample_lead()
    decision = LeadTriageDecision(
        category="sales_quote",
        urgency="high",
        summary="40 kullanicilik otomasyon paketi icin acil fiyat teklifi istiyor.",
        suggested_reply_subject="Re: Acil teklif talebi",
        suggested_reply_body="Merhaba Mehmet Bey, talebinizi aldik. Ekibimiz en kisa surede donus yapacaktir.",
        requires_human_review=False,  # should be forced to True for high urgency
        confidence=0.92,
    )
    res = evaluate_triage(lead, decision, confidence_threshold=0.80)
    assert res.recommended_action == "create_gmail_draft_and_notify"
    assert res.decision.requires_human_review is True
    assert res.notification_text.startswith("[HIGH URGENCY] New Lead Triage")
    assert "Gmail draft ready" in res.notification_text

    res_tr = evaluate_triage(lead, decision, confidence_threshold=0.80, lang="tr")
    assert res_tr.notification_text.startswith("[HIGH URGENCY] Yeni Talep")
    assert "Gmail taslağı hazırlandı" in res_tr.notification_text


def test_evaluate_triage_blocks_spam_and_low_confidence_from_draft_creation() -> None:
    lead = _sample_lead()
    spam_decision = LeadTriageDecision(
        category="spam_or_other",
        urgency="low",
        summary="Unsolicited SEO backlink promo.",
        suggested_reply_subject="Re: Promo",
        suggested_reply_body="No reply needed.",
        requires_human_review=True,
        confidence=0.95,
    )
    spam_res = evaluate_triage(lead, spam_decision, confidence_threshold=0.80)
    assert spam_res.recommended_action == "manual_review_only"

    low_conf_decision = spam_decision.model_copy(
        update={"category": "billing", "confidence": 0.55}
    )
    low_conf_res = evaluate_triage(lead, low_conf_decision, confidence_threshold=0.80)
    assert low_conf_res.recommended_action == "manual_review_only"


def test_classify_lead_fail_safe_on_client_error() -> None:
    class _BrokenClient:
        class _BrokenCompletions:
            def create(self, **kwargs):
                raise RuntimeError("LLM connection timeout")

        chat = SimpleNamespace(completions=_BrokenCompletions())

    config = triage_service.TriageConfig(
        base_url="http://localhost:11434/v1",
        api_key="ollama",
        model="llama3.1:8b",
    )
    res = triage_service.classify_lead(_sample_lead(), config=config, client=_BrokenClient())
    assert res.recommended_action == "manual_review_only"
    assert res.decision.confidence == 0.0


def test_fastapi_lead_triage_endpoint(monkeypatch) -> None:
    stub_payload = {
        "category": "sales_quote",
        "urgency": "high",
        "summary": "40 kullanicilik otomasyon paketi teklifi talep ediyor.",
        "suggested_reply_subject": "Re: Acil teklif talebi",
        "suggested_reply_body": "Merhaba Mehmet Bey, talebiniz ekibimize ulasti.",
        "requires_human_review": True,
        "confidence": 0.94,
    }
    monkeypatch.setattr(
        triage_service,
        "classify_lead",
        lambda lead, config: evaluate_triage(
            lead,
            LeadTriageDecision.model_validate(stub_payload),
            confidence_threshold=config.confidence_threshold,
        ),
    )

    client = TestClient(triage_service.app)
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    resp = client.post("/api/v1/leads/triage", json=_sample_lead().model_dump())
    assert resp.status_code == 200
    body = resp.json()
    assert body["recommended_action"] == "create_gmail_draft_and_notify"
    assert "HITL enforced" in body["safety_notice"]


def test_n8n_lead_triage_workflow_enforces_gmail_draft_only() -> None:
    wf_path = Path(__file__).resolve().parents[1] / "workflows" / "lead-triage-hitl.n8n.json"
    data = json.loads(wf_path.read_text(encoding="utf-8"))
    nodes_by_name = {node["name"]: node for node in data["nodes"]}

    assert "Webhook - New Lead Form" in nodes_by_name
    assert "AI Lead Triage (Python API)" in nodes_by_name
    assert "IF - Draft & Notify?" in nodes_by_name
    assert "Telegram - Approval Alert" in nodes_by_name

    gmail_node = nodes_by_name["Gmail - Create Draft (HITL)"]
    assert gmail_node["parameters"]["resource"] == "draft"
    assert gmail_node["parameters"]["operation"] == "create"

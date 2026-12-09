# SME AI & Workflow Automation Portfolio (n8n + Python + OpenAI-Compatible LLMs)

Low-risk, portable, **human-in-the-loop (HITL)** internal workflow automation demos built for small and medium-sized businesses (SMEs).

Every workflow runs on **client-owned files and official APIs** (zero scraping, zero live-server intrusion), uses **strict Pydantic JSON validation** over deterministic parsing, and switches between **zero-cost local Ollama** and **OpenAI / Gemini** with a single `.env` change.

---

## Core Design Principles

1. **Low-Risk & Client-Owned Data:** Operates strictly on uploaded PDFs, web form payloads, or the client's own Google Sheets / Gmail / Telegram / Slack accounts.
2. **Human-in-the-Loop (HITL) by Default:** Never auto-sends external emails or deletes records. Low-confidence invoices are routed to a separate review tab; inquiry responses are saved as **Gmail Drafts** paired with Telegram/Slack alerts.
3. **Deterministic Parsing + Strict Schemas:** PDF text extraction (`pypdf`) and arithmetic checks (`subtotal + vat_amount == total_amount`) run in deterministic Python. The LLM layer only produces schema-validated JSON (`pydantic`).
4. **Portable Handoff:** Includes `.env.example`, `infra/docker-compose.yml`, and exportable `.n8n.json` workflows ready to import into a client's own n8n instance.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph Demo1["Demo 1: PDF Invoice Parser"]
        P["PDF Invoices (sample_data/)"] --> PY1["pypdf + OpenAI-Compatible LLM (Pydantic)"]
        PY1 --> CHK1{"confidence >= 0.85\n& math valid?"}
        CHK1 -- "Yes" --> EX1["Excel: Approved\n& Google Sheets"]
        CHK1 -- "No" --> EX2["Excel: Needs_Review\n+ Telegram Alert"]
    end

    subgraph Demo2["Demo 2: Lead Triage (HITL)"]
        F["Web Form Webhook /\nGoogle Sheets Trigger"] --> PY2["FastAPI + LLM Classifier (Pydantic)"]
        PY2 --> CHK2{"Valid Lead &\nconfidence >= 0.80?"}
        CHK2 -- "Yes" --> GD["Gmail Draft Only\n(Never Auto-Sent)"]
        CHK2 -- "Yes" --> TG["Telegram / Slack\nApproval Alert"]
        CHK2 -- "No (Spam / Low Conf)" --> LOG["Google Sheets\nManual_Review_Log"]
    end
```

---

## Repository Structure

```text
sme-ai-automation-portfolio/
├── .env.example                        # 1-line switch between local Ollama and OpenAI/Gemini
├── pyproject.toml                      # Shared Python dependencies & pytest config
├── infra/
│   ├── dev_server.py                   # Unified FastAPI server (Demo 1 + Demo 2 on port 8000)
│   └── docker-compose.yml              # Self-hosted n8n with persistent volume + Ollama bridge
├── demo-1-invoice-parser/
│   ├── scripts/
│   │   └── generate_sample_invoices.py # Generates 5 synthetic multi-currency PDF invoices
│   ├── src/
│   │   ├── schemas.py                  # InvoiceData Pydantic schema + arithmetic/confidence rules
│   │   ├── extractor.py                # pypdf extraction + OpenAI-compatible structured parser
│   │   ├── exporter.py                 # Styled multi-tab Excel (.xlsx) & UTF-8 CSV exporter
│   │   ├── cli.py                      # Batch CLI entrypoint
│   │   └── api.py                      # FastAPI bridge for n8n (/api/v1/invoices/extract-batch)
│   ├── workflows/
│   │   └── invoice-to-sheets.n8n.json  # Exportable n8n workflow
│   └── tests/
└── demo-2-lead-triage/
    ├── sample_leads.json               # 3 synthetic leads (TR urgent quote, EN billing, spam)
    ├── src/
    │   ├── lead_schemas.py             # LeadSubmission, LeadTriageDecision & HITL router
    │   ├── triage_service.py           # OpenAI-compatible classifier + FastAPI (/api/v1/leads/triage)
    │   └── triage_cli.py               # Batch CLI test runner
    ├── workflows/
    │   └── lead-triage-hitl.n8n.json   # Webhook/Sheets -> AI -> Gmail Draft + Telegram/Slack
    └── tests/
```

---

## Quick Start (Local Zero-Cost Setup)

### 1. Environment & n8n (Docker)
```bash
cp .env.example .env
docker compose -f infra/docker-compose.yml up -d
```
- Open n8n at `http://localhost:5678`.
- Verify local Ollama is running (`ollama serve`) with a model pulled (e.g. `llama3.1:8b`).
- Inside Docker, n8n connects to host Ollama via `http://host.docker.internal:11434/v1`.

### 2. Python Environment & Automated Tests
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\pytest.exe -v
```

### 3. Run Demo 1 (Invoice PDF -> Excel/CSV & n8n)
```bash
# Generate 5 synthetic sample PDFs (USD, EUR, TRY, GBP + 1 intentionally messy receipt)
.\.venv\Scripts\python.exe demo-1-invoice-parser\scripts\generate_sample_invoices.py

# Run batch extraction with local Ollama
.\.venv\Scripts\python.exe demo-1-invoice-parser\src\cli.py --json
```
Output workbook: `demo-1-invoice-parser/output/invoices_report.xlsx` with two tabs (pass `--lang tr` or set `OUTPUT_LANG=tr` for Turkish `Onaylananlar` / `Inceleme_Gerekenler`):
- `Approved` (clean, math-verified invoices with `confidence >= 0.85`)
- `Needs_Review` (flagged records with exact review reasons)

To expose Demo 1 to n8n:
```bash
.\.venv\Scripts\uvicorn.exe --app-dir demo-1-invoice-parser/src api:app --host 0.0.0.0 --port 8000
```

### 4. Run Demo 2 (Lead Triage -> Gmail Draft + Alert)
```bash
# Test 3 sample leads in CLI with local Ollama
.\.venv\Scripts\python.exe demo-2-lead-triage\src\triage_cli.py --json

# Or run both Demo 1 & Demo 2 APIs together on port 8000 for n8n:
.\.venv\Scripts\uvicorn.exe --app-dir infra dev_server:app --host 0.0.0.0 --port 8000

# Or run the Demo 2 FastAPI bridge standalone:
.\.venv\Scripts\uvicorn.exe --app-dir demo-2-lead-triage/src triage_service:app --host 0.0.0.0 --port 8000
```
Import `demo-2-lead-triage/workflows/lead-triage-hitl.n8n.json` into n8n and bind your Gmail OAuth (Draft-only) and Telegram/Slack credentials.

---

## Switching from Local Ollama to Cloud APIs (Client Handoff)

Edit `.env` only — no Python or workflow logic changes required:

```env
# OpenAI
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=sk-...
LLM_MODEL=gpt-4o-mini
```

```env
# Google Gemini (OpenAI-compatible endpoint)
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=AIza...
LLM_MODEL=gemini-2.0-flash
```


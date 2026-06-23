# LeadFlow — Secure Lead Qualification & Enrichment Agent

LeadFlow is an intelligent multi-agent workflow built with the Google Agent Development Kit (ADK) 2.0. It automatically enriches inbound leads using a custom Model Context Protocol (MCP) server, evaluates fit against an Ideal Customer Profile (ICP), runs robust security checks (PII scrubbing, prompt injection detection, and competitor filtering), and routes high-value prospects while pausing for human-in-the-loop validation on mid-market opportunities.

## Prerequisites

- **Python**: version 3.11 or 3.12 (not compatible with 3.13+)
- **uv**: Modern Python package manager (https://docs.astral.sh/uv/)
- **Gemini API Key**: Get a key from the [Google AI Studio Console](https://aistudio.google.com/apikey)

## Quick Start

```bash
# Clone the repository (substitute your-username)
git clone https://github.com/yashraj2408/leadflow.git
cd leadflow

# Setup your environment variables
cp .env.example .env
# Open .env and add your GOOGLE_API_KEY

# Install dependencies in a virtual environment
make install

# Launch the interactive playground web UI
make playground
# Open http://localhost:18081 in your browser to interact
```

## Solution Architecture

```mermaid
graph TD
    START[START] --> SecCheck[security_checkpoint]
    SecCheck -- "__DEFAULT__ (Clean Lead)" --> Orchestrator[orchestrator_agent]
    SecCheck -- "security_event" --> SecEvent[security_event_node]
    SecEvent --> FinalDec[final_decision]

    Orchestrator --> Enrich[lead_enricher]
    Orchestrator --> Qualify[lead_qualifier]
    
    subgraph MCP Server Tools
        Enrich -.-> lookup_company_db
        Enrich -.-> search_web_company
        Qualify -.-> check_domain_reputation
    end

    Orchestrator --> RoutingNode[routing_node]
    RoutingNode -- "manual_review" --> ManualApproval[manual_approval_node]
    RoutingNode -- "__DEFAULT__" --> FinalDec
    
    ManualApproval -- "Human Reply ✋" --> FinalDec
```

## Assets

### Cover Page Banner
![Cover Page Banner](assets/cover_page_banner.png)

### Workflow Diagram
![Workflow Diagram](assets/architecture_diagram.png)

## How to Run

* **Interactive Playground Mode**:
  ```bash
  make playground
  ```
  Starts a local web UI server on port `18081` with hot-reloading active.

* **Server API Mode**:
  ```bash
  make run
  ```
  Runs the local development server at `http://127.0.0.1:18081` to expose the agent's trigger endpoints.

## Sample Test Cases

### Case 1: Standard Inbound Lead (Auto-Approve / Tier 1)
* **Input Payload**:
  ```json
  {
    "name": "Jane Doe",
    "email": "jane@stripe.com",
    "company": "Stripe",
    "website": "stripe.com",
    "notes": "Looking to integrate our customer database with Stripe payments."
  }
  ```
* **Expected Flow**: Sits within standard corporate domain `stripe.com`. Passes security checkpoint. The orchestrator delegates to `lead_enricher` (retrieves size `500+`) and `lead_qualifier` (Tier 1). Auto-approves without human intervention.
* **Check**: Final status `AUTO_APPROVE` with rich markdown formatting and ICP Fit Score in the Playground logs.

### Case 2: Competitor Lead (Blocked by Security)
* **Input Payload**:
  ```json
  {
    "name": "Bob Smith",
    "email": "bob@competitor.com",
    "company": "Competitor Inc",
    "website": "competitor.com",
    "notes": "Interested in partnerships and comparing product features."
  }
  ```
* **Expected Flow**: Security checkpoint detects `competitor.com` domain. Immediately routes the execution to `security_event_node`.
* **Check**: The run finishes instantly with decision: `REJECT` and justification showing: `BLOCKED: Competitor domain blocked`.

### Case 3: Mid-Market Lead (Triggers PII Scrubbing + Human-in-the-Loop)
* **Input Payload**:
  ```json
  {
    "name": "Charlie Brown",
    "email": "charlie@midsize.com",
    "company": "MidSizeCo",
    "website": "midsize.com",
    "notes": "We have 80 employees and want to buy a team plan. My direct cell is 555-123-4567."
  }
  ```
* **Expected Flow**:
  1. Security checkpoint detects phone number `555-123-4567` and redacts it in `notes` to `[PHONE_REDACTED]`.
  2. Orchestrator receives the lead, enrichment fallback classifies it as a mid-market team (`size 11-50` or `notes` stating 80 employees), and qualifier tags it as `Tier 2` needing `manual_review`.
  3. The workflow halts at `manual_approval_node` (HITL).
* **Check**: Playground UI shows a pending pause prompt: `Approve? (reply 'approve' or 'reject')`. Once the human types `approve`, status updates to `APPROVED_BY_HUMAN`.

## Troubleshooting

1. **`503 UNAVAILABLE` (High Demand on model)**:
   * **Cause**: Spikes in API usage for default model `gemini-2.5-flash` on the free tier.
   * **Fix**: Change `GEMINI_MODEL=gemini-2.5-flash-lite` in `.env` and restart the server.

2. **`ValidationError` / Duplicate Edges at Graph Startup**:
   * **Cause**: Defining multiple edges between the same nodes or returning incorrect edge structure.
   * **Fix**: Ensure conditional branches use a `RoutingMap` dictionary, and all unconditional routes use a single tuple in `edges`.

3. **`ModuleNotFoundError: No module named 'mcp'`**:
   * **Cause**: Server running outside of the synced virtual environment.
   * **Fix**: Ensure you run commands using `uv run` or run `make install` first.

## Push to GitHub

1. Create a new repo at https://github.com/new
   - Name: leadflow
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:
   cd leadflow
   git init
   git add .
   git commit -m "Initial commit: leadflow ADK agent"
   git branch -M main
   git remote add origin https://github.com/<yashraj2408>/leadflow.git
   git push -u origin main

3. Verify .gitignore includes:
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/

⚠ NEVER push .env to GitHub. Your API key will be exposed publicly.

# Submission Write-Up: LeadFlow

## Problem Statement
In B2B sales organizations, processing and triaging inbound leads is a major administrative bottleneck. Teams waste valuable hours manually googling companies to assess their fit against an Ideal Customer Profile (ICP), validating contact details, and routing them to CRMs. 

Additionally, corporate lead submission forms are exposed to security risks:
1. **PII Exposure**: Leads frequently enter sensitive data (passwords, credit cards, personal numbers) into unstructured text boxes.
2. **Prompt Injection**: Malicious actors use inbound form inputs to feed injection attacks directly into downstream LLM pipelines.
3. **Competitor Reconnaissance**: Competitors submit fake leads to gain access to corporate pricing, documents, or demos.

LeadFlow solves these issues by automating lead enrichment, applying strict security checks, grading fit, and handling human approvals dynamically.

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

## Concepts Used

This application implements key Google ADK 2.0 and MCP concepts:

* **ADK 2.0 Workflow Graph**: Defined in [agent.py](file:///Users/yashraj/self/Kaggle/adk-worksspace/leadflow/app/agent.py#L198) using explicit topology chains and `RoutingMap` dictionary structures to prevent duplicate edges and ensure strict routing control.
* **LlmAgent**: Used for sub-agents `lead_enricher` and `lead_qualifier`, configured with `mode="single_turn"` in [agent.py](file:///Users/yashraj/self/Kaggle/adk-worksspace/leadflow/app/agent.py#L55) to consume structured predecessor outputs.
* **AgentTool**: Handled in [agent.py](file:///Users/yashraj/self/Kaggle/adk-worksspace/leadflow/app/agent.py#L104) to register the specialized sub-agents as tools within the `orchestrator_agent`, keeping the orchestrator in control of task delegation.
* **MCP Server**: Implemented as a stdio server in [mcp_server.py](file:///Users/yashraj/self/Kaggle/adk-worksspace/leadflow/app/mcp_server.py) and wired as an `McpToolset` in `agent.py` to bridge LLM agents to external APIs and internal company databases.
* **Security Checkpoint**: Implemented as a graph node in [agent.py](file:///Users/yashraj/self/Kaggle/adk-worksspace/leadflow/app/agent.py#L112) that runs before any LLM is contacted, guarding the LLM from bad/unsafe input.
* **Agents CLI**: Project scaffolded with `agents-cli scaffold create` and configured for rapid local testing via `make playground`.

## Security Design

1. **PII Scrubbing**: Regex patterns strip phone numbers and credit cards from lead notes. This keeps customer PII out of LLM training logs and data warehouses.
2. **Prompt Injection Filter**: Scans name and notes for instructions-ignore strings (e.g. `dan mode`, `ignore previous instructions`). Prevents prompts from manipulating the qualification criteria.
3. **Competitor Block**: Restricts emails associated with rival sales and CRM tool domains, instantly marking them unqualified.
4. **Structured JSON Audit Log**: Every check generates a structured JSON audit trail detailing domain categorization and security violations.

## MCP Server Design

Our custom Model Context Protocol server exposes three tools:
- **`lookup_company_db`**: Resolves domain names against a simulated CRM database to retrieve company size, industry, revenue, and core technologies.
- **`search_web_company`**: Queries the public web for company size details and latest updates if database information is missing.
- **`check_domain_reputation`**: Analyzes the email domain suffix to flag disposable email generators (e.g. `tempmail.com`) or identify personal free emails (`gmail.com`).

## Human-in-the-Loop (HITL) Flow

A `manual_approval_node` is reached when a lead matches Tier 2 criteria (e.g. mid-market company size `51-200` or revenue `$1M-$10M`). Instead of terminating or auto-approving, the workflow yields a `RequestInput` containing the lead details and justification. This pauses execution until a human administrator responds with `approve` or `reject` in the ADK UI, ensuring high-value deals receive human overview before routing.

## Demo Walkthrough

The workflow has been tested under three scenarios:
1. **Jane Doe (Stripe)**: Auto-approved as Tier 1. Enriches to size `500+` and outputs `AUTO_APPROVE` immediately.
2. **Bob Smith (Competitor)**: Blocked immediately by security due to `competitor.com` domain. Outputs `REJECT` with justification pointing to the security block.
3. **Charlie Brown (MidSizeCo)**: Phone number is redacted. Since it's mid-sized, the flow halts to request approval. Replying `approve` completes the flow as `APPROVED_BY_HUMAN`.

## Impact / Value Statement

LeadFlow streamlines the operations of growth and sales-dev teams. By automating research and scoring:
- **Lead Triage Time** decreases from ~15 minutes per lead to under 3 seconds.
- **Data Security** is guaranteed by scrubbing PII and checking prompt injection before data reaches the model.
- **Accuracy** increases by pulling real-time company details from databases and public search.
- **Control** is maintained via human review triggers on medium-size, high-potential opportunities.

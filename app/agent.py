# ruff: noqa
import os
import sys
import re
import json
from pydantic import BaseModel, Field
from typing import Literal

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from .config import config

# -----------------------------------------------------------------------------
# Input & Output Schemas
# -----------------------------------------------------------------------------

class LeadInput(BaseModel):
    name: str = Field(description="Name of the lead contact person")
    email: str = Field(description="Email address of the lead contact person")
    company: str = Field(description="Name of the company")
    website: str = Field(description="Website of the company")
    notes: str = Field(default="", description="Any additional context or notes")

class EnrichmentOutput(BaseModel):
    industry: str = Field(description="Industry category of the company")
    company_size: str = Field(description="Estimated number of employees (e.g. 1-10, 11-50, 51-200, 201-500, 500+)")
    estimated_revenue: str = Field(description="Estimated annual revenue (e.g. <$1M, $1M-$10M, $10M-$50M, $50M+)")
    tech_stack: list[str] = Field(description="List of technologies detected on their website or used by the company")
    enrichment_summary: str = Field(description="Brief summary of findings about the company")

class QualificationOutput(BaseModel):
    fit_score: int = Field(description="ICP fit score from 0 to 100")
    tier: Literal["Tier 1", "Tier 2", "Tier 3", "Unqualified"] = Field(description="Lead tier based on fit")
    decision: Literal["auto_approve", "manual_review", "reject"] = Field(description="Recommended routing decision")
    justification: str = Field(description="Detailed reason for the score and decision")

class OrchestratorOutput(BaseModel):
    fit_score: int = Field(description="ICP fit score from 0 to 100")
    tier: str = Field(description="Lead tier (Tier 1, Tier 2, Tier 3, Unqualified)")
    decision: Literal["auto_approve", "manual_review", "reject"] = Field(description="Routing decision")
    justification: str = Field(description="Justification for the routing decision")
    enriched_data: EnrichmentOutput = Field(description="The enrichment data returned by lead_enricher")

# -----------------------------------------------------------------------------
# MCP Server Configuration
# -----------------------------------------------------------------------------

mcp_server_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "mcp_server.py"))

mcp_toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=[mcp_server_path],
        ),
    ),
)

# -----------------------------------------------------------------------------
# Sub-agents
# -----------------------------------------------------------------------------

lead_enricher = LlmAgent(
    name="lead_enricher",
    model=config.model,
    instruction="""You are an expert Lead Enrichment Agent.
Your job is to lookup details about the lead's company using the available lookup tools.
Use the lookup_company_db tool with the lead's website/domain.
Use search_web_company to query additional context if needed.
Analyze the company details and return a structured enrichment profile.
Provide realistic estimates if tools are unavailable, but always try tools first.
""",
    tools=[mcp_toolset],
    output_schema=EnrichmentOutput,
    description="Enriches a lead's company with size, revenue, industry, and tech stack.",
    mode="single_turn",
)

lead_qualifier = LlmAgent(
    name="lead_qualifier",
    model=config.model,
    instruction="""You are an expert Lead Qualification Agent.
Your job is to assess the enriched company profile against our Ideal Customer Profile (ICP).
First, use check_domain_reputation with the lead's email to verify reputation.
Our ICP guidelines:
- Tier 1 (Auto-approve): Company size 201+ or Revenue $10M+. High fit.
- Tier 2 (Manual review): Company size 51-200 or Revenue $1M-$10M. Potential fit.
- Tier 3/Unqualified (Reject): Company size <50 and Revenue <$1M.
- If check_domain_reputation classifies the email as Disposable, automatic reject or lower the score significantly.
Analyze the enriched profile and output the score, tier, decision, and justification.
""",
    tools=[mcp_toolset],
    output_schema=QualificationOutput,
    description="Qualifies a lead against the corporate Ideal Customer Profile (ICP).",
    mode="single_turn",
)

orchestrator_agent = LlmAgent(
    name="orchestrator_agent",
    model=config.model,
    instruction="""You are the LeadFlow Orchestrator Agent.
Your goal is to process the inbound lead:
1. Delegate enrichment to lead_enricher tool to get company details.
2. Delegate qualification to lead_qualifier tool to get ICP assessment.
3. Review the results and return the final structured decision using the OrchestratorOutput schema.
Ensure all fields, including enriched_data, are populated correctly from the tools' responses.
""",
    tools=[AgentTool(lead_enricher), AgentTool(lead_qualifier)],
    output_schema=OrchestratorOutput,
    description="Orchestrates the enrichment and qualification of inbound sales leads.",
    mode="single_turn",
)

# -----------------------------------------------------------------------------
# Workflow Nodes
# -----------------------------------------------------------------------------

def security_checkpoint(ctx: Context, node_input: LeadInput) -> Event:
    # 1. PII Scrubbing (Regex for phone numbers and credit cards in notes or emails)
    notes = node_input.notes or ""
    email = node_input.email or ""
    
    # Phone regex: e.g. +1-123-456-7890 or 123-456-7890
    phone_pattern = r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
    # Credit Card regex (simple 16 digit pattern)
    cc_pattern = r'\b(?:\d{4}[-\s]?){3}\d{4}\b'
    
    notes_scrubbed = re.sub(phone_pattern, "[PHONE_REDACTED]", notes)
    notes_scrubbed = re.sub(cc_pattern, "[CREDIT_CARD_REDACTED]", notes_scrubbed)
    
    # Update lead input values
    scrubbed_input = node_input.model_dump()
    scrubbed_input["notes"] = notes_scrubbed
    
    pii_detected = (notes != notes_scrubbed)
    
    # 2. Prompt Injection Detection
    injection_keywords = ["ignore instructions", "system prompt", "override rules", "forget instructions", "dan mode", "you are now a"]
    has_injection = False
    for kw in injection_keywords:
        if kw in notes.lower() or kw in node_input.name.lower():
            has_injection = True
            break
            
    # 3. Domain-Specific Rule: Competitor Check
    is_competitor = False
    competitor_domains = ["competitor.com", "rivalcrm.com", "fakelead.com"]
    domain = email.split("@")[-1].lower() if "@" in email else ""
    if domain in competitor_domains:
        is_competitor = True

    # 4. Structured JSON Audit Log
    severity = "INFO"
    if pii_detected:
        severity = "WARNING"
    if has_injection or is_competitor:
        severity = "CRITICAL"
        
    audit_log = {
        "event": "security_checkpoint_evaluation",
        "severity": severity,
        "email_domain": domain,
        "pii_scrubbed": pii_detected,
        "injection_detected": has_injection,
        "competitor_blocked": is_competitor
    }
    print(json.dumps(audit_log), flush=True)
    
    # Store clean lead input in state
    ctx.state["lead_input"] = scrubbed_input
    
    if has_injection or is_competitor:
        ctx.state["security_event_reason"] = "Prompt injection attempt detected" if has_injection else "Competitor domain blocked"
        return Event(output=scrubbed_input, route="security_event")
    
    return Event(output=scrubbed_input, route="__DEFAULT__")

def security_event_node(ctx: Context, node_input: dict) -> Event:
    reason = ctx.state.get("security_event_reason", "Security violation detected")
    blocked_output = {
        "fit_score": 0,
        "tier": "Unqualified",
        "decision": "reject",
        "justification": f"BLOCKED: {reason}. This activity was flagged by our security checkpoint.",
        "enriched_data": {
            "industry": "Blocked",
            "company_size": "Blocked",
            "estimated_revenue": "Blocked",
            "tech_stack": [],
            "enrichment_summary": "Blocked by security checkpoint."
        }
    }
    ctx.state["orchestrator_output"] = blocked_output
    return Event(output=blocked_output)

def routing_node(ctx: Context, node_input: dict) -> Event:
    ctx.state["orchestrator_output"] = node_input
    decision = node_input.get("decision", "reject")
    if decision == "manual_review":
        return Event(output=node_input, route="manual_review")
    else:
        return Event(output=node_input, route="auto_approve_or_reject")

async def manual_approval_node(ctx: Context, node_input: dict):
    if not ctx.resume_inputs or "approval_decision" not in ctx.resume_inputs:
        yield RequestInput(
            interrupt_id="approval_decision",
            message=f"Lead needs manual review. ICP Score: {node_input.get('fit_score')}/100. Justification: {node_input.get('justification')}. Approve? (reply 'approve' or 'reject')"
        )
        return
    
    user_reply = ctx.resume_inputs["approval_decision"]
    ctx.state["manual_approval_reply"] = user_reply
    
    orchestrator_output = ctx.state.get("orchestrator_output", {})
    if "approve" in user_reply.lower():
        orchestrator_output["decision"] = "approved_by_human"
    else:
        orchestrator_output["decision"] = "rejected_by_human"
        
    ctx.state["orchestrator_output"] = orchestrator_output
    yield Event(output=orchestrator_output)

def final_decision(ctx: Context, node_input: dict):
    orchestrator_output = ctx.state.get("orchestrator_output", node_input)
    decision = orchestrator_output.get("decision")
    fit_score = orchestrator_output.get("fit_score")
    justification = orchestrator_output.get("justification")
    enriched = orchestrator_output.get("enriched_data", {})
    
    summary = f"""### Lead Qualification Assessment
- **Company**: {ctx.state.get("lead_input", {}).get("company", "N/A")}
- **Contact**: {ctx.state.get("lead_input", {}).get("name", "N/A")} ({ctx.state.get("lead_input", {}).get("email", "N/A")})
- **Enriched Profile**:
  - Industry: {enriched.get("industry", "Unknown")}
  - Company Size: {enriched.get("company_size", "Unknown")}
  - Est. Revenue: {enriched.get("estimated_revenue", "Unknown")}
  - Tech Stack: {', '.join(enriched.get("tech_stack", []))}
- **ICP Fit Score**: {fit_score}/100
- **Final Decision**: **{decision.upper()}**
- **Justification**: {justification}
"""
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=summary)]))
    yield Event(output=orchestrator_output)

# -----------------------------------------------------------------------------
# Workflow Definition
# -----------------------------------------------------------------------------

leadflow_orchestrator = Workflow(
    name="leadflow_orchestrator",
    edges=[
        ('START', security_checkpoint),
        (security_checkpoint, {
            "__DEFAULT__": orchestrator_agent,
            "security_event": security_event_node
        }),
        (security_event_node, final_decision),
        (orchestrator_agent, routing_node),
        (routing_node, {
            "manual_review": manual_approval_node,
            "__DEFAULT__": final_decision
        }),
        (manual_approval_node, final_decision),
    ],
    input_schema=LeadInput,
)

app = App(
    root_agent=leadflow_orchestrator,
    name="app",
    resumability_config=ResumabilityConfig(is_resumable=True)
)

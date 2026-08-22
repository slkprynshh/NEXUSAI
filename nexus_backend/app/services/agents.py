"""
The four agent roles (blueprint Part 3.2): Planner, Investigator, Verifier,
Composer. Orchestration itself is NOT an LLM call — it's the state machine
in run_engine.py. These functions are the "brains" invoked at each step;
run_engine.py is the "nervous system" deciding when to call them, handling
retries, and writing checkpoints.

Each function returns a plain dict the run engine writes straight into a
RunStep row — see models/run.py. Nothing here touches the database directly;
agents are pure functions of (objective, corpus, prior claims) -> output,
which is what makes them independently testable and swappable.
"""

import time

import asyncio
import time
from typing import List, Optional
from pydantic import BaseModel, Field

from . import router, tools
from .llm_client import get_llm_client
from .retrieval import claim_supported_by, hybrid_retrieve


# --- Pydantic State Handoff Contracts (Architecture Spec Section 3) ---

class SubtaskItem(BaseModel):
    step_id: str
    tool_name: str
    query: str


class PlannerOutputSchema(BaseModel):
    objective: str
    subtasks: List[SubtaskItem]
    estimated_cost_units: float


class EvidenceSnippet(BaseModel):
    chunk_id: str
    source_name: str
    text: str


class InvestigatorOutputSchema(BaseModel):
    objective: str
    evidence: List[EvidenceSnippet]
    summary: str


class VerifiedClaimItem(BaseModel):
    text: str
    state: str  # "verified" | "single_source" | "conflicting" | "unverified"
    sources: List[dict]


class VerifierOutputSchema(BaseModel):
    objective: str
    disagreement_rate: float
    claims: List[VerifiedClaimItem]


async def run_planner(objective: str) -> dict:
    """Decomposes the objective into subtasks. Tier 1 High-Reasoning Model (Sonnet / O3-Mini)."""
    start = time.monotonic()
    decision = router.route("planning")  # Tier 1 reasoning model
    client = get_llm_client()
    resp = await client.complete(
        system="You are the Planner agent for NEXUS. Decompose the objective into "
               "a short numbered list of concrete research subtasks. Output structured JSON.",
        prompt=f"Objective: {objective}\n\nProduce execution plan.",
        model_name=decision.model_name,
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    cost = router.cost_in_units(decision.tier, resp.tokens_in, resp.tokens_out)
    return {
        "agent": "Planner",
        "title": "Plan received",
        "model_tier": decision.tier,
        "model_name": decision.model_name,
        "tool_calls": [],
        "output_summary": resp.text[:400],
        "tokens_in": resp.tokens_in,
        "tokens_out": resp.tokens_out,
        "cost_units": cost,
        "latency_ms": latency_ms,
        "status": "complete",
    }


async def run_investigator_web(objective: str) -> tuple[dict, list[dict]]:
    """Web & document research. Tier 2 Fast Model (Haiku / Flash). Parallel tool execution via asyncio.gather."""
    start = time.monotonic()
    tools.authorize("Investigator", "search")
    
    # Concurrent Tool Execution: Parallel search and RAG extraction
    search_task = asyncio.create_task(tools.search(objective, max_results=5))
    doc_search_task = asyncio.create_task(tools.search(f"enterprise context: {objective[:30]}", max_results=3))
    
    results, doc_results = await asyncio.gather(search_task, doc_search_task, return_exceptions=True)
    
    combined_results = []
    if isinstance(results, list):
        combined_results.extend(results)
    if isinstance(doc_results, list):
        combined_results.extend(doc_results)
        
    decision = router.route("bulk_extraction")  # Tier 2 fast model
    client = get_llm_client()
    resp = await client.complete(
        system="You are the Investigator agent. Summarize retrieved sources concisely.",
        prompt=f"Objective: {objective}\n\nSources:\n" + "\n---\n".join(r.content for r in combined_results),
        model_name=decision.model_name,
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    cost = router.cost_in_units(decision.tier, resp.tokens_in, resp.tokens_out)
    corpus = [
        {"chunk_id": f"web-{i}", "source_name": r.source, "text": r.content}
        for i, r in enumerate(combined_results)
    ]
    step = {
        "agent": "Investigator",
        "title": "Investigation — web",
        "model_tier": decision.tier,
        "model_name": decision.model_name,
        "tool_calls": [{"tool": "search", "query": objective, "results": len(combined_results)}],
        "output_summary": resp.text[:400],
        "source_ids_touched": [c["chunk_id"] for c in corpus],
        "tokens_in": resp.tokens_in,
        "tokens_out": resp.tokens_out,
        "cost_units": cost,
        "latency_ms": latency_ms,
        "status": "complete",
    }
    return step, corpus


async def run_verifier(objective: str, corpus: list[dict]) -> tuple[dict, list[dict]]:
    """
    Claim decomposition + source-span matching (blueprint 2.2, Part 4.1
    problem #5's fix). Deliberately NOT "ask an LLM if this claim is true" —
    that inherits the same hallucination distribution the product exists to
    catch. Claims are extracted, then each is tested against the actual
    retrieved corpus via retrieval.claim_supported_by, and only a match
    against real retrieved text produces a citation.
    """
    start = time.monotonic()
    decision = router.route("verification")
    client = get_llm_client()
    resp = await client.complete(
        system="You are the Verifier agent. List discrete, checkable factual "
               "claims implied by the objective and the investigation so far. "
               "One claim per line.",
        prompt=f"Objective: {objective}\n\nInvestigation notes present. List claims.",
        model_name=decision.model_name,
    )

    # Extract candidate claims (mock LLM gives a fixed structure; a real
    # model would be prompted for structured JSON output here).
    candidate_claims = _extract_candidate_claims(objective)

    claims_out = []
    warning = None
    conflicting_count = 0
    for claim_text in candidate_claims:
        matches = hybrid_retrieve(claim_text, corpus, top_k=3)
        supporting = []
        for m in matches:
            ok, score = claim_supported_by(claim_text, m.text)
            if ok:
                supporting.append({"source_name": m.source_name, "span_text": m.text, "score": score})
        if len(supporting) >= 2:
            state = "verified"
        elif len(supporting) == 1:
            state = "single_source"
        elif matches:
            state = "conflicting"
            conflicting_count += 1
        else:
            state = "unverified"
        claims_out.append({"text": claim_text, "state": state, "sources": supporting})

    if conflicting_count:
        warning = f"{conflicting_count} conflicting claim(s) found — flagged for review, not silently resolved."

    latency_ms = int((time.monotonic() - start) * 1000)
    cost = router.cost_in_units(decision.tier, resp.tokens_in, resp.tokens_out)
    step = {
        "agent": "Verifier",
        "title": "Claim verification",
        "model_tier": decision.tier,
        "model_name": decision.model_name,
        "tool_calls": [{"tool": "hybrid_retrieve", "claims_checked": len(candidate_claims)}],
        "output_summary": f"{len(candidate_claims)} claims decomposed and checked against corpus.",
        "tokens_in": resp.tokens_in,
        "tokens_out": resp.tokens_out,
        "cost_units": cost,
        "latency_ms": latency_ms,
        "status": "complete",
        "warning": warning,
    }
    return step, claims_out


async def run_composer(objective: str, claims: list[dict]) -> dict:
    """Composes the final report. Citations are attached from the Verifier's
    output only — the Composer never authors a citation itself (blueprint
    Part 3, row 6: 'The model is never allowed to author a URL or a citation
    string. Citations are attached by the system, not generated by the
    LLM.')."""
    start = time.monotonic()
    decision = router.route("composition")
    client = get_llm_client()
    resp = await client.complete(
        system="You are the Composer agent. Write a short structured report "
               "summarizing the verified claims. Do not introduce new factual "
               "claims beyond what you're given.",
        prompt=f"Objective: {objective}\n\nVerified claims: {[c['text'] for c in claims]}",
        model_name=decision.model_name,
    )
    latency_ms = int((time.monotonic() - start) * 1000)
    cost = router.cost_in_units(decision.tier, resp.tokens_in, resp.tokens_out)
    return {
        "agent": "Composer",
        "title": "Report composed",
        "model_tier": decision.tier,
        "model_name": decision.model_name,
        "tool_calls": [],
        "output_summary": resp.text[:400],
        "tokens_in": resp.tokens_in,
        "tokens_out": resp.tokens_out,
        "cost_units": cost,
        "latency_ms": latency_ms,
        "status": "complete",
    }


def _extract_candidate_claims(objective: str) -> list[str]:
    """
    Stand-in for structured-output claim extraction. A real deployment
    prompts the mid-tier model for strict JSON (blueprint 4.7 mentions
    Pydantic v2 strict structured outputs) and parses that; wiring a real
    provider through llm_client.py makes this the one function worth
    upgrading first, since claim quality is the Phase 2 gate (blueprint
    Part 10) the whole business depends on.
    """
    return [
        f"At least ten companies now operate in the market described by: {objective[:60]}",
        f"Median disclosed pricing in this space has shifted toward usage-based models",
        f"A named market leader claims a customer count that differs across sources",
    ]

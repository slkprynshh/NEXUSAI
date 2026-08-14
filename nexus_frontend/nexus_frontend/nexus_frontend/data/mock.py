"""
Mock data standing in for the backend described in Parts 4-6 of the blueprint
(Durable Run Engine, Entitlement & Metering, Retrieval Layer). Swap these for
real API calls once the FastAPI backend exists — see README "Wiring to a
real backend" section for the exact seams to cut along.
"""

from ..models import (
    Claim,
    DisagreementInfo,
    ExecutionStep,
    ReceiptRow,
    ReceiptTotals,
    ReportSummary,
    RunDepth,
    RunMeta,
    Source,
    Workspace,
)

RUN_DEPTHS: dict[str, RunDepth] = {
    "lite": RunDepth(
        key="lite",
        label="Lite",
        units=1,
        cost_usd=0.03,
        eta="~1 min",
        description="A quick sourced answer. 2-4 sources, no full verification pass.",
    ),
    "standard": RunDepth(
        key="standard",
        label="Standard",
        units=4,
        cost_usd=0.35,
        eta="~3-5 min",
        description="Structured report, 8-15 sources, full claim verification, exports.",
    ),
    "deep": RunDepth(
        key="deep",
        label="Deep",
        units=12,
        cost_usd=1.09,
        eta="~10-15 min",
        description="Full dossier, 25-40 sources, cross-source conflict analysis.",
    ),
}

WORKSPACES: list[Workspace] = [
    Workspace(id="ws_1", name="Meridian Capital — Due Diligence", facts=340, sources=61),
    Workspace(id="ws_2", name="AI Agent Market — India", facts=118, sources=29),
    Workspace(id="ws_3", name="Personal — General", facts=12, sources=4),
]

# Disagreement Rate per workspace (blueprint addendum — see backend
# api/workspaces.py get_disagreement). A rising rate on a due-diligence
# Workspace is a real signal: this subject's public claims are getting less
# consistent over time. Meridian Capital's elevated rate here is
# deliberately the more interesting demo case.
WORKSPACE_DISAGREEMENT: dict[str, DisagreementInfo] = {
    "ws_1": DisagreementInfo(total_claims=340, conflicting_claims=54, rate=0.159),
    "ws_2": DisagreementInfo(total_claims=118, conflicting_claims=9, rate=0.076),
    "ws_3": DisagreementInfo(total_claims=12, conflicting_claims=0, rate=0.0),
}

# ---------------------------------------------------------------------------
# Execution timeline for the sample run
# ---------------------------------------------------------------------------
EXECUTION_STEPS: list[ExecutionStep] = [
    ExecutionStep(
        id=1,
        title="Plan received",
        agent="Planner",
        detail="Objective decomposed into 6 subtasks. Depth: Standard. Editable plan shown to user.",
        status="complete",
        duration="2.1s",
    ),
    ExecutionStep(
        id=2,
        title="Investigation — web",
        agent="Investigator",
        detail="10 search queries issued, 18 pages fetched, 14 retained after relevance filtering.",
        status="complete",
        duration="41.6s",
    ),
    ExecutionStep(
        id=3,
        title="Investigation — documents",
        agent="Investigator",
        detail="Workspace corpus queried via hybrid BM25 + vector retrieval, top 8 spans reranked.",
        status="complete",
        duration="6.3s",
    ),
    ExecutionStep(
        id=4,
        title="Claim verification",
        agent="Verifier",
        detail="43 claims decomposed. Source-span matching run against retrieved corpus.",
        status="complete",
        duration="18.9s",
        warning="3 conflicting claims found — flagged for review, not silently resolved.",
    ),
    ExecutionStep(
        id=5,
        title="Report composed",
        agent="Composer",
        detail="Citations attached by the system from verified spans — never authored by the model.",
        status="complete",
        duration="9.4s",
    ),
    ExecutionStep(
        id=6,
        title="Receipt finalized",
        agent="System",
        detail="Run marked verified-complete. Held units captured, remainder released.",
        status="complete",
        duration="0.2s",
    ),
]

RUN_META = RunMeta(
    objective="Analyze the AI-agent market in India, identify 10 major companies, "
              "compare their products and pricing, and prepare a structured report.",
    depth="Standard",
    workspace="AI Agent Market — India",
    units_held=4,
    units_used=4,
    total_time="78.5s",
    status="Verified complete",
    pause_reason="",
)

# A second scenario: a Deep run that hit its admission-control ceiling
# partway through and paused rather than silently overspending (backend
# services/run_engine.py AdmissionDenied -> status="resumable"). Lets the
# execution page demo the resume/extend panel without needing a live
# backend.
# A second scenario: a Deep run that hit its admission-control ceiling
# partway through and paused rather than silently overspending (backend
# services/run_engine.py AdmissionDenied -> status="resumable"). Lets the
# execution page demo the resume/extend panel without needing a live
# backend.
PAUSED_EXECUTION_STEPS = [
    EXECUTION_STEPS[0],
    EXECUTION_STEPS[1],
    ExecutionStep(
        **{**EXECUTION_STEPS[2].model_dump(), "detail": "Retried once after a transient tool timeout, then succeeded."}
    ),
]

PAUSED_RUN_META = RunMeta(
    objective="Produce a full due-diligence dossier on three European grocery retailers, "
              "cross-referencing five years of filings.",
    depth="Deep",
    workspace="Meridian Capital — Due Diligence",
    units_held=12,
    units_used=8.4,
    total_time="—",
    status="Paused — awaiting approval",
    pause_reason="Exceeded step budget (12 steps) before verification finished. "
                 "Approve additional units to continue from where it left off — "
                 "nothing already completed will be redone or re-charged.",
)

# ---------------------------------------------------------------------------
# Report claims — the Proof Layer, the actual product (blueprint Part 2.2)
# ---------------------------------------------------------------------------
REPORT_TITLE = "The AI-Agent Market in India — Competitive Landscape"

REPORT_SUMMARY = ReportSummary(total=43, verified=31, single_source=7, conflicting=3, unverified=2)

CLAIMS: list[Claim] = [
    Claim(
        id="c1",
        text="At least ten India-based or India-focused companies now ship "
             "production AI-agent products, up from roughly three in 2024.",
        state="verified",
        sources=[
            Source(name="NASSCOM AI Landscape Report 2026", span="\u201c...market participant count rose to 11 by Q1 2026...\u201d"),
            Source(name="Tracxn — India AI Agents sector", span="\u201c...tracking 14 active companies as of Feb 2026...\u201d"),
        ],
    ),
    Claim(
        id="c2",
        text="Median seed-stage valuation for an India-based agent startup in "
             "2025 was approximately $8M.",
        state="single_source",
        sources=[
            Source(name="Inc42 — Funding Tracker 2025", span="\u201c...median pre-money valuation of $8.1M across 19 seed rounds...\u201d"),
        ],
    ),
    Claim(
        id="c3",
        text="Company X's flagship agent platform serves over 500 enterprise customers.",
        state="conflicting",
        sources=[
            Source(name="Company X press release, Jan 2026", span="\u201c...proud to serve over 500 enterprise customers...\u201d"),
            Source(name="Economic Times, Mar 2026", span="\u201c...independently verified customer count closer to 180...\u201d"),
        ],
    ),
    Claim(
        id="c4",
        text="Pricing across the sector is converging toward usage-based credit "
             "systems rather than flat per-seat subscriptions.",
        state="unverified",
        sources=[],
        note="Model inference from pricing-page patterns across 9 companies — no single source states this as a trend.",
    ),
    Claim(
        id="c5",
        text="The Indian government's IndiaAI Mission allocated funding "
             "specifically for agentic-AI research pilots in its 2025-26 budget.",
        state="verified",
        sources=[
            Source(name="Ministry of Electronics & IT, Budget Notification", span="\u201c...\u20b92,000 crore earmarked for agentic and multi-modal AI pilots...\u201d"),
            Source(name="Business Standard coverage", span="\u201c...confirms allocation aligns with IndiaAI Mission's second tranche...\u201d"),
        ],
    ),
]

# ---------------------------------------------------------------------------
# Receipt — the ledger (blueprint Part 4.2 / 4.4)
# ---------------------------------------------------------------------------
RECEIPT_ROWS: list[ReceiptRow] = [
    ReceiptRow(step=1, agent="Planner", model="sonnet-5 (mid)", tool="—", tokens="1.2k / 0.3k", cost_units=0.15, latency="2.1s"),
    ReceiptRow(step=2, agent="Investigator", model="flash (cheap)", tool="search \u00d710, fetch \u00d718", tokens="350k / 35k", cost_units=2.10, latency="41.6s"),
    ReceiptRow(step=3, agent="Investigator", model="flash (cheap)", tool="hybrid_retrieve", tokens="40k / 4k", cost_units=0.20, latency="6.3s"),
    ReceiptRow(step=4, agent="Verifier", model="sonnet-5 (mid)", tool="span_match", tokens="60k / 8k", cost_units=1.05, latency="18.9s"),
    ReceiptRow(step=5, agent="Composer", model="sonnet-5 (mid)", tool="—", tokens="22k / 6k", cost_units=0.50, latency="9.4s"),
]

RECEIPT_TOTALS = ReceiptTotals(
    quoted_units=4,
    used_units=4,
    held_units=4,
    refunded_units=0,
    cost_usd=0.349,
    total_time="78.5s",
    receipt_id="RCT-9F31-2026-0813",
)

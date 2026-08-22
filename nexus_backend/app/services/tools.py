"""
Tool broker (blueprint Part 4.1, 4.6, 7.3) — the prompt-injection defense
made structural rather than a bullet point.

Three rules enforced here, matching blueprint 7.3 exactly:
  1. Untrusted content (anything fetched from the web or a user document) is
     tainted at ingestion and stays tainted through the pipeline.
  2. Tainted content can never authorise a tool call — tool invocation is
     decided only from the plan, never from retrieved text. A ToolCall is
     only ever constructed by agent code reading the *plan*, never by
     parsing retrieved content for instructions.
  3. Per-agent tool allowlists — the Investigator can search/fetch; it
     cannot write files or call arbitrary APIs. The Composer has no tools
     at all.

No secrets ever pass through this module in a prompt — API keys for real
search/fetch providers live in environment config and are used only inside
`_call_search_provider` / `_call_fetch_provider`, never interpolated into
any string that reaches an LLM.
"""

from dataclasses import dataclass, field

from ..config import settings

ALLOWED_TOOLS_BY_AGENT: dict[str, set[str]] = {
    "Planner": set(),  # plans; never touches tools directly
    "Investigator": {"search", "fetch", "hybrid_retrieve"},
    "Verifier": {"hybrid_retrieve"},
    "Composer": set(),  # composes only from system-supplied citations
}


class ToolNotAllowedError(Exception):
    pass


@dataclass
class TaintedResult:
    """Anything that came from outside the system (web page, uploaded doc)
    is wrapped in this. Downstream code can check `.tainted` but the
    critical property is structural: nothing in agents.py ever re-parses
    `.content` looking for instructions to execute — it's rendered into
    prompts only inside an explicitly labelled data block."""

    content: str
    source: str
    tainted: bool = True


@dataclass
class ToolCall:
    tool: str
    args: dict = field(default_factory=dict)


def authorize(agent: str, tool: str) -> None:
    allowed = ALLOWED_TOOLS_BY_AGENT.get(agent, set())
    if tool not in allowed:
        raise ToolNotAllowedError(f"{agent} is not permitted to call tool '{tool}'")


# ---------------------------------------------------------------------------
# Tool implementations. Each returns TaintedResult(s) — nothing here ever
# executes a follow-on action based on what a page/document says to do.
# ---------------------------------------------------------------------------

# A small offline mock corpus so `search`/`fetch` work with zero API keys.
# Swap `_call_search_provider`/`_call_fetch_provider` for Tavily/Firecrawl
# calls (blueprint 4.7 stack table) when TAVILY_API_KEY is configured.
_MOCK_WEB_CORPUS = [
    {
        "url": "https://example-nasscom.org/ai-landscape-2026",
        "title": "NASSCOM AI Landscape Report 2026",
        "text": "The market participant count for India-based agentic AI vendors "
                "rose to 11 by Q1 2026, up from an estimated 3 in 2024, driven by "
                "enterprise demand for research and document automation.",
    },
    {
        "url": "https://example-tracxn.com/india-ai-agents",
        "title": "Tracxn — India AI Agents sector",
        "text": "Tracxn is tracking 14 active companies in the India AI agents "
                "sector as of February 2026, with concentration in Bangalore and "
                "the NCR region.",
    },
    {
        "url": "https://example-inc42.com/funding-tracker-2025",
        "title": "Inc42 — Funding Tracker 2025",
        "text": "Seed-stage AI agent startups in India saw a median pre-money "
                "valuation of $8.1M across 19 rounds tracked in 2025.",
    },
]


async def search(query: str, max_results: int = 5) -> list[TaintedResult]:
    if settings.tavily_api_key:
        return await _call_search_provider(query, max_results)
    # offline fallback: naive keyword match over the mock corpus
    query_terms = set(query.lower().split())
    scored = []
    for doc in _MOCK_WEB_CORPUS:
        doc_terms = set((doc["title"] + " " + doc["text"]).lower().split())
        overlap = len(query_terms & doc_terms)
        scored.append((overlap, doc))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        TaintedResult(content=doc["text"], source=doc["title"])
        for _, doc in scored[:max_results]
    ]


async def _call_search_provider(query: str, max_results: int) -> list[TaintedResult]:
    import httpx

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            "https://api.tavily.com/search",
            json={"api_key": settings.tavily_api_key, "query": query, "max_results": max_results},
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        TaintedResult(content=r.get("content", ""), source=r.get("title", r.get("url", "web")))
        for r in data.get("results", [])
    ]


async def fetch(url: str) -> TaintedResult:
    # In production this calls Firecrawl or similar (blueprint 4.7). Content
    # returned here is ALWAYS tainted — see module docstring rule #1.
    for doc in _MOCK_WEB_CORPUS:
        if doc["url"] == url:
            return TaintedResult(content=doc["text"], source=doc["title"])
    return TaintedResult(content="", source=url)

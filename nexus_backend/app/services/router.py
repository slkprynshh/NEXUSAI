"""
Model router (blueprint Part 4.4). Routes per step type, not per user — this
table is deliberately data, not a long if/elif chain, so pricing/model
choices can move without touching agents.py.

Real per-token prices drift constantly (the blueprint's own numbers were a
snapshot from a specific date — see the "any changes required" discussion in
this project's history). Treat COST_PER_MTOK below as a value to refresh
from provider pricing pages right before you go live, not a permanent
constant.
"""

from dataclasses import dataclass

TIER_FOR_STEP = {
    "intent_classification": "cheap",
    "bulk_extraction": "cheap",
    "planning": "mid",
    "verification": "mid",
    "composition": "mid",
    "maximum_rigour": "frontier",
}

# model_name per tier. Swap freely — nothing else in the codebase encodes a
# provider name except this table and llm_client.py's provider clients.
MODEL_FOR_TIER = {
    "cheap": "claude-haiku-4-5-20251001",
    "mid": "claude-sonnet-5",
    "frontier": "claude-opus-4-8",
}

# USD per million tokens, (input, output). Refresh before launch.
COST_PER_MTOK: dict[str, tuple[float, float]] = {
    "cheap": (0.25, 1.25),
    "mid": (2.00, 10.00),
    "frontier": (8.00, 30.00),
}

# Work Units are pegged at roughly $0.09-0.10 of real cost per unit
# (blueprint Part 5.1). Keep this as a single conversion constant so pricing
# policy changes happen in exactly one place.
USD_PER_UNIT = 0.095


@dataclass
class RoutingDecision:
    tier: str
    model_name: str


def route(step_type: str) -> RoutingDecision:
    tier = TIER_FOR_STEP.get(step_type, "mid")
    return RoutingDecision(tier=tier, model_name=MODEL_FOR_TIER[tier])


def cost_in_units(tier: str, tokens_in: int, tokens_out: int) -> float:
    price_in, price_out = COST_PER_MTOK[tier]
    usd = (tokens_in / 1_000_000) * price_in + (tokens_out / 1_000_000) * price_out
    return round(usd / USD_PER_UNIT, 4)

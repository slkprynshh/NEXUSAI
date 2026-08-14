"""
Application state.

Every value here is exactly what a real FastAPI backend (blueprint Part 4.1)
would return from the corresponding endpoint. Where a real call will
eventually go, it's marked "# BACKEND:" so wiring up the real API later is a
find-and-replace exercise, not a rewrite. See README "Wiring to a real
backend" for the endpoint contract.
"""

import asyncio

import reflex as rx

from .data.mock import (
    CLAIMS,
    EXECUTION_STEPS,
    PAUSED_EXECUTION_STEPS,
    PAUSED_RUN_META,
    REPORT_SUMMARY,
    REPORT_TITLE,
    RUN_DEPTHS,
    RUN_META,
    WORKSPACE_DISAGREEMENT,
    WORKSPACES,
)
from .models import Claim, DisagreementInfo, ExecutionStep, ReportSummary, RunDepth, RunMeta, Workspace


class AppState(rx.State):
    """Top-level UI state shared across pages."""

    # --- Commission screen -------------------------------------------------
    objective: str = ""
    selected_depth: str = "standard"
    selected_workspace: str = WORKSPACES[0].id
    units_available: int = 84
    workspaces: list[Workspace] = WORKSPACES
    depths: dict[str, RunDepth] = RUN_DEPTHS

    # Disagreement Rate per workspace (backend api/workspaces.py
    # get_disagreement). Not a single-query signal — it's an aggregate over
    # every claim ever investigated in a Workspace, which is why it lives
    # here rather than as part of the per-run report.
    disagreement_by_workspace: dict[str, DisagreementInfo] = WORKSPACE_DISAGREEMENT

    @rx.var
    def quote(self) -> RunDepth:
        return self.depths[self.selected_depth]

    @rx.var
    def quote_exceeds_balance(self) -> bool:
        return self.quote.units > self.units_available

    @rx.var
    def objective_word_count(self) -> int:
        return len(self.objective.split()) if self.objective.strip() else 0

    def set_objective(self, value: str):
        self.objective = value

    def select_depth(self, depth: str):
        self.selected_depth = depth

    def select_workspace(self, ws_id: str):
        self.selected_workspace = ws_id

    def commission_run(self):
        # BACKEND: POST /runs  { objective, depth, workspace_id, max_steps?,
        # max_seconds? } -> RunOut (status="queued")
        # Response redirects the client to /runs/{run_id}; here we just
        # navigate to the fixed demo run since there is no backend yet.
        self.load_complete_scenario()
        return rx.redirect("/execution")

    # --- Execution timeline --------------------------------------------------
    steps: list[ExecutionStep] = EXECUTION_STEPS
    run_meta: RunMeta = RUN_META
    is_simulating: bool = False
    visible_step_count: int = len(EXECUTION_STEPS)  # all complete by default (demo)
    is_extending: bool = False
    extend_units: int = 6

    @rx.var
    def visible_steps(self) -> list[ExecutionStep]:
        return self.steps[: self.visible_step_count]

    @rx.var
    def is_resumable(self) -> bool:
        # BACKEND: this reads run.status == "resumable" once wired to a
        # real GET /runs/{id} poll or SSE stream (see AppState.run_meta).
        return self.run_meta.status == "Paused — awaiting approval"

    def load_complete_scenario(self):
        """Demo helper: loads the normal completed-run scenario. In the
        real app this is just whatever GET /runs/{id} returns — the two
        scenarios exist here only because there's no live backend yet."""
        self.steps = EXECUTION_STEPS
        self.run_meta = RUN_META
        self.visible_step_count = len(EXECUTION_STEPS)

    def load_paused_scenario(self):
        """Demo helper: loads a run that hit its admission-control ceiling
        and paused, to exercise the resume/extend panel below."""
        self.steps = PAUSED_EXECUTION_STEPS
        self.run_meta = PAUSED_RUN_META
        self.visible_step_count = len(PAUSED_EXECUTION_STEPS)

    def replay_run(self):
        # BACKEND: GET /runs/{run_id}/stream (SSE) drives this in
        # production. Here we simulate the same reveal with a local timer so
        # the timeline UX can be reviewed without a live backend.
        self.visible_step_count = 0
        return AppState.advance_step

    @rx.event(background=True)
    async def advance_step(self):
        async with self:
            self.is_simulating = True
        for i in range(1, len(self.steps) + 1):
            await asyncio.sleep(0.55)
            async with self:
                self.visible_step_count = i
        async with self:
            self.is_simulating = False

    def set_extend_units(self, value: str):
        try:
            self.extend_units = max(1, int(value))
        except ValueError:
            pass

    def approve_extend(self):
        # BACKEND: POST /runs/{run_id}/extend { additional_units } ->
        # RunOut (status="queued"). The backend places a second ledger hold
        # for additional_units and widens max_steps/max_seconds, then the
        # worker's dispatcher picks the run back up and resumes from its
        # existing checkpoints — nothing already completed is redone or
        # re-billed (see services/run_engine.py _get_checkpoint).
        return AppState.simulate_resume

    @rx.event(background=True)
    async def simulate_resume(self):
        """Demo-only: simulates the paused run resuming and completing,
        without a live backend. Mirrors what polling GET /runs/{id} after a
        real extend call would show."""
        async with self:
            self.is_extending = True
        await asyncio.sleep(1.2)
        async with self:
            self.load_complete_scenario()
            self.is_extending = False

    # --- Report / Proof Layer ----------------------------------------------
    claims: list[Claim] = CLAIMS
    report_title: str = REPORT_TITLE
    report_summary: ReportSummary = REPORT_SUMMARY
    expanded_claim_id: str = ""

    def toggle_claim(self, claim_id: str):
        self.expanded_claim_id = "" if self.expanded_claim_id == claim_id else claim_id

    state_filter: str = "all"

    def set_state_filter(self, value: str):
        self.state_filter = value

    @rx.var
    def filtered_claims(self) -> list[Claim]:
        if self.state_filter == "all":
            return self.claims
        return [c for c in self.claims if c.state == self.state_filter]

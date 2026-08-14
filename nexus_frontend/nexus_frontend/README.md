# NEXUS AI — Frontend

A pure-Python frontend for NEXUS, built with **Reflex** (compiles Python
straight to a real React/Next.js app — no JS required to work on this
codebase). This implements the four core screens from the v2.0 Business &
Product Blueprint: **Commission**, **Execution**, **Report** (the Proof
Layer), and **Receipt** (the ledger).

It ships with realistic mock data so every screen is fully browsable with no
backend running. Wiring it to a real API is a small, well-marked job — see
below.

---

## Design rationale

NEXUS doesn't sell chat, it sells **proof**. So this UI deliberately avoids
the generic AI-app look (soft gradients, rounded chat bubbles, a big text box
that dominates the screen) and instead borrows from the visual language of an
**audit trail** — something you could put in front of a client and say "here
is exactly what happened and why you can trust it."

**Color** — paper white base, ink-navy text, one active "stamp blue" for
anything clickable. The four verification-state colors (verified green,
single-source amber, conflicting red, unverified grey) are used *only* for
that purpose, never decoratively, so they stay instantly legible.

**Type** — Fraunces (a characterful serif) for headings, gives the product an
editorial/institutional feel rather than a startup-SaaS feel. IBM Plex Sans
for body copy. IBM Plex Mono for anything that is *data* — costs, unit
counts, receipt rows, timestamps — so numbers read like a ledger, not prose.

**Signature element** — the **Confidence Stamp** (`components/stamp.py`), a
rotated ink-stamp badge showing `31/43 CLAIMS VERIFIED`. It's the one visual
element that is unique to this product and impossible for a generic chatbot
UI to have, because it's literal visual proof of the Proof Layer.

**Layout motif** — the Commission page is built like a two-part paper
ticket: a main stub for the objective, and a dashed-border "quote stub" on
the right showing the exact cost before you can run anything. That's not
decoration — it's the blueprint's central trust claim (Part 3, row 1) made
structurally impossible to skip.

---

## Project structure

```
nexus_frontend/
├── rxconfig.py                  # Reflex app config
├── requirements.txt
├── nexus_frontend/
│   ├── nexus_frontend.py        # entry point — registers the 4 routes
│   ├── styles.py                # design tokens: color, type, shared style dicts
│   ├── models.py                # typed data models (pydantic) — mirrors the
│   │                             # future FastAPI schema almost exactly
│   ├── state.py                 # Reflex state — all UI state + mocked actions
│   ├── data/
│   │   └── mock.py              # sample runs/claims/receipts — swap for API calls
│   └── components/
│       ├── layout.py            # shared nav + page shell
│       ├── stamp.py             # the Confidence Stamp
│       ├── commission.py        # "/"  — objective + pre-flight quote
│       ├── execution.py         # "/execution" — live run timeline
│       ├── report.py            # "/report" — the Proof Layer
│       └── receipt.py           # "/receipt" — the ledger
```

---

## Running it locally

You'll need Python 3.10+ and Node.js (Reflex compiles to a real Next.js-style
app under the hood).

```bash
cd nexus_frontend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

reflex init                      # first time only — downloads the frontend toolchain
reflex run                       # starts both backend (state) and frontend (UI)
```

Then open **http://localhost:3000**.

> **Note on package managers:** Reflex uses `bun` by default to install
> frontend dependencies, which is faster and doesn't hit the issue below. If
> you don't have `bun` and want to force npm instead
> (`REFLEX_USE_NPM=true reflex init`), be aware that some npm versions
> (10.9.x) enforce stricter `package.json` override validation than Reflex's
> generated template expects, and will fail with `EOVERRIDE` on the pinned
> `postcss` version. If you hit this, either install `bun` (recommended,
> `curl -fsSL https://bun.sh/install | bash`) or delete the `"overrides"` key
> from the generated `.web/package.json` and re-run `npm install
> --legacy-peer-deps` once before `reflex run`.

Every page is fully interactive right now: pick a run depth and it live-updates
the quote stub; hit "Replay run" on the Execution page to watch the timeline
animate in; click any claim on the Report page to expand its sources; filter
claims by verification state.

---

## Wiring to a real backend

Every place a real API call belongs is marked with a `# BACKEND:` comment in
`state.py`. There are exactly three seams:

**1. Commissioning a run** — `AppState.commission_run()`
```python
# Currently:
def commission_run(self):
    self.load_complete_scenario()
    return rx.redirect("/execution")

# Becomes:
async def commission_run(self):
    resp = await httpx.AsyncClient().post(
        f"{API_BASE}/runs",
        json={
            "objective": self.objective,
            "depth": self.selected_depth,
            "workspace_id": self.selected_workspace,
        },
    )
    run = resp.json()
    return rx.redirect(f"/runs/{run['run_id']}")
```
This matches blueprint Part 4.4's admission-control flow exactly: the
backend places a hold, returns a `run_id`, and the frontend never computes
cost itself — it only ever displays what the backend quoted.

**2. Streaming execution status** — `AppState.advance_step()`
This currently fakes a live run with `asyncio.sleep()`. In production, swap
this for a WebSocket or SSE listener against `GET /runs/{run_id}/stream`
(blueprint Part 4.2), pushing each `run_step` row into `self.steps` as it
arrives from the Durable Run Engine. The UI (timeline, checkpoint dots,
warning banners) needs no changes — it already renders whatever's in
`AppState.steps`.

**3. Approving a paused run** — `AppState.approve_extend()`
```python
# Currently:
def approve_extend(self):
    return AppState.simulate_resume  # asyncio.sleep(), then reload the mock

# Becomes:
async def approve_extend(self):
    resp = await httpx.AsyncClient().post(
        f"{API_BASE}/runs/{self.run_meta.run_id}/extend",
        json={"additional_units": self.extend_units},
    )
    # backend requeues the run; resume polling/streaming as in seam #2
```
The resume panel (`components/execution.py::resume_panel`) and its
`AppState.is_resumable` check need no changes — they already key off
`run_meta.status`, which will just reflect whatever the real backend
reports.

Everything else (`data/mock.py`) is a direct stand-in for `GET` endpoints —
`RUN_DEPTHS` → `GET /plans/depths`, `WORKSPACES` → `GET /workspaces`,
`WORKSPACE_DISAGREEMENT` → `GET /workspaces/{id}/disagreement`,
`CLAIMS`/`REPORT_SUMMARY` → `GET /runs/{id}/report`, `RECEIPT_ROWS` →
`GET /runs/{id}/receipt`. The `models.py` pydantic classes are close enough
to what your FastAPI response models should look like that you can likely
reuse them close to verbatim on the backend — and in fact the matching
backend project's `app/schemas/api.py` does exactly that.

---

## What's new: retry visibility, resume/extend, Disagreement Rate

Three additions on top of the original four pages, added alongside matching
backend support (see the backend project's README "What's new" section for
the implementation side):

- **Disagreement badges** on workspace chips (`components/commission.py`).
  Shows the share of all claims ever investigated in that Workspace that
  came back `conflicting` — an accumulated, Workspace-level signal with no
  single-query equivalent (contrast with Perplexity's Model Council, which
  shows model disagreement per-query but doesn't accumulate it over time).
  Badge shifts to the conflict-red past a 12% threshold.
- **The resume/extend panel** (`components/execution.py::resume_panel`,
  rendered when `AppState.is_resumable`). The human-in-the-loop UI for a
  run paused at its admission-control ceiling (blueprint Part 11's
  pattern, applied to budget rather than a risky action) — shows why it
  paused, lets the user approve additional units, and is explicit that
  nothing already completed gets redone or re-charged. Use the "Simulate a
  paused run" button on the Execution page to see it without a live
  backend.
- **`ExecutionStep.retry_of`** — a field for surfacing when a checkpoint
  represents a retried attempt (backend `run_steps.status="failed"` rows at
  `cost_units=0`), so a real run's retry history is visible in the timeline
  rather than hidden.

---

## What's deliberately not built yet

Per the blueprint's own scope discipline (Part 2.3), this frontend does not
include: auth screens, document upload, Workspace management UI, Watchlists,
billing/checkout, or the mobile app (a separate Expo project — see blueprint
Part 4.5). Those come after the Phase 2 gate (citation precision ≥85% on the
golden set) is cleared, per the roadmap in Part 10. Building them earlier
would be exactly the kind of premature scope the blueprint warns against.

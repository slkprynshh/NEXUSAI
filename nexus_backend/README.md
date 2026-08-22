# NEXUS AI — Backend

A FastAPI backend implementing the corrected architecture from the v2.0
Business & Product Blueprint: the Durable Run Engine (Part 4.2), Entitlement
& Metering ledger (Part 4.4/5.1), hybrid retrieval (Part 4.3), the four-agent
pipeline (Part 3.2), the tool broker with prompt-injection defenses (Part
7.3), and multi-tenant Postgres Row-Level Security (Part 4.2 problem #10).

This is not scaffolding — every piece below was actually run against a real
Postgres instance with real RLS policies, and the full commission → execute
→ report → receipt lifecycle was proven end-to-end with a passing test that
checks the ledger balances to the cent. See "What was actually verified"
below for exactly what that means and doesn't mean.

---

## Architecture

```
nexus_backend/
├── db/schema.sql              # Postgres schema + RLS policies (apply first)
├── app/
│   ├── main.py                 # FastAPI app + in-process worker lifecycle
│   ├── worker.py                # standalone worker process (prod path)
│   ├── config.py                # settings from env
│   ├── database.py              # tenant-scoped sessions (SET LOCAL, not SET)
│   ├── auth.py                  # demo bearer auth — swap for Clerk/Supabase
│   ├── models/                  # SQLAlchemy ORM (mirrors db/schema.sql)
│   ├── schemas/api.py            # Pydantic I/O — mirrors frontend models.py
│   ├── services/
│   │   ├── metering.py            # hold/capture/release ledger (Part 4.4/5.1)
│   │   ├── router.py               # cheap/mid/frontier model routing (4.4)
│   │   ├── llm_client.py            # pluggable LLM client, mock by default
│   │   ├── retrieval.py              # real hybrid BM25 + TF-IDF + RRF (4.3)
│   │   ├── tools.py                   # tool broker, taint tracking (7.3)
│   │   ├── agents.py                   # Planner/Investigator/Verifier/Composer
│   │   └── run_engine.py                # the durable run engine (4.2) — start here
│   └── api/                     # FastAPI routers
├── tests/test_metering.py      # ledger unit tests
└── e2e_test.py                 # full lifecycle proof (see below)
```

**Start reading at `services/run_engine.py`.** Everything else exists to
support it. That file is the direct fix for the blueprint's own diagnosis of
the original project: a synchronous FastAPI → Orchestrator → Agents → Result
flow that "fails on mobile networks... and loses all work on any process
restart."

---

## Why Postgres, not SQLite, and why RLS is not optional

The blueprint (Part 4.2, problem #10) is explicit: "One query bug leaks
another customer's uploaded confidential documents. Product-ending event." A
consulting/legal/analyst customer's uploaded documents are exactly the kind
of confidential material a tenant-isolation bug would leak.

So this backend runs against real Postgres with real `ROW LEVEL SECURITY`
policies (`db/schema.sql`), enforced by a low-privilege `nexus_app` role that
**cannot bypass RLS** — isolation is a database guarantee, not an
application convention that a future contributor could accidentally break
by forgetting a `WHERE tenant_id = ...` clause. I proved this before writing
a line of application code:

```sql
-- as nexus_app, tenant B's session:
SET app.current_tenant = '2222...';
SELECT email FROM users;
-- returns ONLY tenant B's row, even though tenant A's row exists in the table
```

The one deliberate, narrow exception is `nexus_worker`, a second Postgres
role with `BYPASSRLS` used for exactly one query: the job-queue dispatcher
that finds the next run to execute across all tenants (it has to see across
tenants to do its job). Once a run is claimed, the worker reopens a normal
tenant-scoped session for everything else — the bypass never touches tenant
data, only the `runs` table's status/lock columns. See
`services/run_engine.py::_claim_next_run` and the "Worker role" section of
`db/schema.sql`.

---

## Setup

Requires Python 3.11+ and Postgres 14+.

```bash
# 1. Create the database and app roles
createdb nexus
psql -d nexus -f db/schema.sql

# 2. Create the low-privilege app role (RLS applies to this role)
psql -d nexus -c "CREATE ROLE nexus_app LOGIN PASSWORD 'nexus_app_pw';"
psql -d nexus -c "GRANT ALL ON ALL TABLES IN SCHEMA public TO nexus_app;"
psql -d nexus -c "GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO nexus_app;"
# nexus_worker is created automatically by db/schema.sql's DO block

# 3. Python env
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 4. Config
cp .env.example .env   # defaults match the roles created above

# 5. Seed a demo tenant/user (no signup flow built yet — see "What's not built")
psql -d nexus -c "INSERT INTO tenants (id, name) VALUES ('33333333-3333-3333-3333-333333333333', 'Demo Tenant');"
psql -d nexus -c "INSERT INTO users (id, tenant_id, email, plan, units_balance) VALUES ('44444444-4444-4444-4444-444444444444', '33333333-3333-3333-3333-333333333333', 'demo@nexus.ai', 'pro', 84);"

# 6. Run
uvicorn app.main:app --reload
```

Then `curl http://localhost:8000/health` and
`curl http://localhost:8000/docs` for interactive OpenAPI docs. Auth is
`Authorization: Bearer 44444444-4444-4444-4444-444444444444` (the seeded
demo user's id — see `app/auth.py` for why this is dev-only).

**Runs with zero API keys.** `ANTHROPIC_API_KEY`, `TAVILY_API_KEY`, etc. are
all optional in `.env`. Omit them and the model router falls back to
`MockLLMClient` (deterministic, offline) and the tool broker falls back to a
small offline mock search corpus — the entire pipeline runs and produces
real (if synthetic) claims, citations, and a balanced ledger. Set
`ANTHROPIC_API_KEY` and every agent call routes to real Claude models
instead, no other code changes.

---

## What was actually verified (and what wasn't)

I ran this, not just wrote it. Specifically:

- **RLS isolation**: proven against a real non-superuser Postgres role —
  tenant B's session genuinely cannot see tenant A's row (see the SQL
  snippet above, run for real during development).
- **Full lifecycle**: `e2e_test.py` commissions a Standard run, waits for
  the in-process worker to pick it up from `queued` and drive it through
  `planning → executing → verifying → composing → complete`, then asserts:
  - the pre-flight hold was placed for exactly `units * 1.2`
  - at least 5 step checkpoints were written (one per agent + finalize)
  - the report contains claims in more than one verification state (proving
    the hybrid-retrieval + span-matching logic actually discriminates,
    rather than always returning "verified")
  - **the final balance equals `balance_before - actual_used_units` to
    within a cent** — i.e., the No-Charge/exact-capture guarantee holds in
    practice, not just in the code's intent.
  Run it yourself: `python e2e_test.py` (needs steps 1-5 of Setup done
  first). Note the one real gotcha it caught: `httpx.ASGITransport` does
  *not* auto-invoke FastAPI's lifespan, so the worker loop never started on
  a naive test — the fix (`app.router.lifespan_context`) is in the file
  with a comment explaining why.
- **Ledger unit tests** (`tests/test_metering.py`, 4 tests, all passing):
  hold→full-release nets to zero cost, hold→capture charges only actual
  usage, insufficient balance blocks a hold before it's placed, and the
  ledger's raw `SUM(amount)` reconciles exactly with the cached balance.
- **Step-level retry** (`resume_and_retry_test.py`): patches the
  Investigator agent to genuinely fail twice before succeeding, confirms
  the run retries with backoff and completes, confirms exactly 2
  `failed`-status checkpoints were written at `cost_units=0` (a retried
  attempt that never reached a model call isn't billed), and confirms the
  successful 3rd attempt is the one that gets the canonical checkpoint.
- **Pause → extend → resume** (same file): commissions a run with a
  deliberately tiny `max_steps=2` override, confirms it pauses as
  `resumable` (not `failed`) after exactly 2 checkpoints, calls
  `POST /runs/{id}/extend`, confirms the run resumes and **the first 2
  checkpoints are untouched** (same titles, not recomputed) while the run
  makes forward progress to `complete`. This is the proof that resume
  actually resumes rather than restarting from scratch and silently
  re-billing already-completed work.
- **Disagreement Rate aggregation** (`disagreement_test.py`): creates a
  real Workspace, commissions two runs against it, then confirms
  `GET /workspaces/{id}/disagreement`'s workspace-level totals exactly
  equal the sum of its own per-run breakdown, and that every rate
  (`conflicting / total`) is arithmetically correct at both levels.

**What I did not verify**: citation precision against real documents (the
retrieval/verification logic is real code, not a stub, but I didn't build a
golden set and measure precision — that's blueprint Part 10's actual Week-6
gate, and it requires real source documents and human-checked ground truth,
which is a different, larger task than standing up the backend). I also
didn't load-test the worker loop's `SELECT ... FOR UPDATE SKIP LOCKED`
concurrency claim under many simultaneous workers — the pattern is
standard Postgres and the blueprint's own sizing claim ("sufficient to
thousands of runs/day"), but I ran it with one worker, not many. I also
haven't tested the retry/resume paths against a *real* (non-mock) LLM
provider — a real transient failure (rate limit, network blip) should
behave identically since `_run_with_retry` catches any exception from the
agent function generically, but that's inference, not something I ran.

---

## What's new since the first pass (retry, resume, and Disagreement Rate)

Three additions beyond the original architecture, each driven by something
concrete — either a real gap the first build surfaced, or a differentiated
idea validated against a competitor (Perplexity's Model Council):

**1. Step-level retry** (`services/run_engine.py::_run_with_retry`). The
original build let a single transient agent failure (a search timeout, a
flaky tool call) fail the *entire run* immediately. Blueprint 4.4's own
pseudocode calls for step-level retry ("if step_retries > 3: fail the step
... else fail run") but the first pass never actually wired it up. Now each
agent call gets up to `MAX_STEP_ATTEMPTS` (3) tries with exponential
backoff; failed attempts are checkpointed at zero cost so the retry history
is visible in the receipt rather than silently swallowed.

**2. Resume / extend** (`POST /runs/{id}/extend`, `services/metering.py`'s
`extend_hold`/`get_total_held`, and `run_steps.output_payload`). A run
paused at its admission-control ceiling previously had no way forward —
`resumable` was a dead-end status. Now: a second ledger hold can be
approved for additional units, the run's `max_steps`/`max_seconds` widen,
and it requeues. Real resumption required storing enough structured output
per step (`output_payload`, new JSONB column) that a resumed run can
reconstruct what a completed Investigator/Verifier step produced without
recomputing — and re-billing — it.

**3. Disagreement Rate** (`GET /workspaces/{id}/disagreement`). Perplexity's
Model Council shows model disagreement for a single query; nothing shows it
accumulated over a Workspace's history. This aggregates the fraction of all
claims ever investigated in a Workspace that landed `conflicting` — a
rising rate on a due-diligence Workspace is a genuinely differentiated
signal that requires the persistent-Workspace architecture NEXUS already
has. Computed entirely from data the Verifier already writes; no new
verification logic needed.

---

## Wiring to the frontend

The Reflex frontend built earlier marks its two integration seams with
`# BACKEND:` comments in `nexus_frontend/nexus_frontend/state.py`. They map
directly onto this backend:

| Frontend seam | Backend endpoint |
|---|---|
| `AppState.commission_run()` | `POST /runs` |
| `AppState.advance_step()` (currently a fake timer) | `GET /runs/{id}/stream` (SSE) |
| `AppState.approve_extend()` (currently a fake timer) | `POST /runs/{id}/extend` |
| `RUN_DEPTHS` mock | `GET /plans/depths` |
| `WORKSPACES` mock | `GET /workspaces` |
| `WORKSPACE_DISAGREEMENT` mock | `GET /workspaces/{id}/disagreement` |
| `CLAIMS` / `REPORT_SUMMARY` mock | `GET /runs/{id}/report` |
| `RECEIPT_ROWS` / `RECEIPT_TOTALS` mock | `GET /runs/{id}/receipt` |

The response schemas in `app/schemas/api.py` were written to match the
frontend's `models.py` field names closely for exactly this reason.

---

## What's deliberately not built here

Consistent with the blueprint's own scope discipline (Part 2.3) and the
Phase gates in Part 10:

- **No real auth** — `app/auth.py` is bearer-token-as-user-id for local dev
  only. Swap for Clerk/Supabase Auth (blueprint 4.7) before any real users
  touch this.
- **No document upload/parsing pipeline** — `documents`/`chunks` tables
  exist in the schema and `retrieval.py`'s hybrid search works over any
  corpus shape you hand it, but there's no PDF-parsing endpoint yet. That's
  blueprint 4.3 steps 1-2, a meaningfully sized task on its own (the
  blueprint calls bad parsing "the #1 cause of bad RAG").
- **No billing/checkout integration** — `POST /users/me/topup` exists as an
  internal ledger operation; it's not wired to Dodo Payments/RevenueCat/IAP.
- **No golden-set eval harness** — the CI regression gate from blueprint
  Part 8.4 (citation precision, hallucination rate, injection-canary pass
  rate) isn't built. `injection_canaries` table exists in the schema as a
  placeholder for it.
- **No observability stack** — structured logging exists (`logging` calls
  throughout `run_engine.py`); OpenTelemetry/Langfuse tracing does not.

Building these before the Phase 2 gate (citation precision ≥85% on a real
golden set, blueprint Part 10) clears would be exactly the kind of premature
scope the blueprint warns against — the same principle the frontend's
README applied to Workspaces/Watchlists/mobile.

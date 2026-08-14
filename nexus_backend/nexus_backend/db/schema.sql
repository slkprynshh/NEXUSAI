-- ============================================================================
-- NEXUS AI — database schema
-- Blueprint refs: Part 4.2 (durable run engine, multi-tenancy), Part 4.4
-- (metering ledger), Part 2.2 / 4.3 (claims + retrieval corpus).
--
-- Every tenant-owned table carries tenant_id and has RLS enabled. The
-- application NEVER queries with tenant filters bolted onto WHERE clauses —
-- it sets `app.current_tenant` per connection/transaction and lets Postgres
-- enforce isolation. This is the single most important file in the backend:
-- get this wrong and one query bug leaks another customer's confidential
-- documents (blueprint 4.2, problem #10 in Part 1.3).
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- gen_random_uuid()

-- ----------------------------------------------------------------------------
-- Tenants & users
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tenants (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    email           TEXT NOT NULL UNIQUE,
    plan            TEXT NOT NULL DEFAULT 'free',   -- free | pro | max
    units_balance   NUMERIC(12,2) NOT NULL DEFAULT 10,  -- Work Units, blueprint 5.1
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_users ON users
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- ----------------------------------------------------------------------------
-- Workspaces (blueprint 2.2 #3, 8.1) — accumulate documents, facts, runs
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS workspaces (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    owner_id        UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_workspaces ON workspaces
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Documents uploaded into a workspace (blueprint 4.3 retrieval pipeline)
CREATE TABLE IF NOT EXISTS documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    workspace_id    UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    filename        TEXT NOT NULL,
    page_count      INT NOT NULL DEFAULT 0,
    status          TEXT NOT NULL DEFAULT 'indexed',  -- parsing | indexed | failed
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_documents ON documents
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Retrieval chunks: heading-aware, offset-tracked (blueprint 4.3 step 2) —
-- these offsets are what make span-level citation possible.
CREATE TABLE IF NOT EXISTS chunks (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    document_id     UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    workspace_id    UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    page            INT,
    char_start      INT NOT NULL,
    char_end        INT NOT NULL,
    text            TEXT NOT NULL,
    tsv             TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_chunks_tsv ON chunks USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_chunks_workspace ON chunks (workspace_id);

ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_chunks ON chunks
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Verified Fact Ledger (blueprint 2.2 #3, 8.1) — reused across runs in a
-- Workspace without re-verifying or re-charging.
CREATE TABLE IF NOT EXISTS verified_facts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    workspace_id    UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    claim_text      TEXT NOT NULL,
    state           TEXT NOT NULL,  -- verified | single_source | conflicting | unverified
    source_ids      JSONB NOT NULL DEFAULT '[]',
    verified_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    stale_at        TIMESTAMPTZ
);

ALTER TABLE verified_facts ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_verified_facts ON verified_facts
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- ----------------------------------------------------------------------------
-- Durable run engine (blueprint 4.2) — the state machine + job queue
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS runs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    workspace_id        UUID REFERENCES workspaces(id) ON DELETE SET NULL,
    objective           TEXT NOT NULL,
    depth               TEXT NOT NULL,        -- lite | standard | deep
    status              TEXT NOT NULL DEFAULT 'queued',
    -- queued -> planning -> executing -> verifying -> composing -> complete
    -- also: failed | aborted | resumable
    quoted_units        NUMERIC(12,2) NOT NULL,
    hold_id             UUID,
    used_units          NUMERIC(12,2) NOT NULL DEFAULT 0,
    max_steps           INT NOT NULL DEFAULT 20,
    max_seconds         INT NOT NULL DEFAULT 900,
    retry_count         INT NOT NULL DEFAULT 0,
    error               TEXT,
    locked_by           TEXT,               -- worker id, for SKIP LOCKED claim
    locked_at           TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_runs_status ON runs (status) WHERE status IN ('queued', 'executing');
CREATE INDEX IF NOT EXISTS idx_runs_tenant ON runs (tenant_id);

ALTER TABLE runs ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_runs ON runs
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Step-level checkpoints (blueprint 4.2) — this table IS the Receipt.
CREATE TABLE IF NOT EXISTS run_steps (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    run_id              UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    step_index          INT NOT NULL,
    agent               TEXT NOT NULL,       -- Planner | Investigator | Verifier | Composer
    title               TEXT NOT NULL,
    model_tier          TEXT,                -- cheap | mid | frontier
    model_name          TEXT,
    tool_calls          JSONB NOT NULL DEFAULT '[]',
    input_summary       TEXT,
    output_summary      TEXT,
    source_ids_touched  JSONB NOT NULL DEFAULT '[]',
    output_payload      JSONB NOT NULL DEFAULT '{}',  -- full structured step
    -- output (e.g. investigator corpus, verifier claims) beyond the short
    -- output_summary, so a resumed run can reconstruct downstream inputs
    -- without recomputing (and re-billing) an already-completed step.
    tokens_in           INT NOT NULL DEFAULT 0,
    tokens_out          INT NOT NULL DEFAULT 0,
    cost_units          NUMERIC(12,4) NOT NULL DEFAULT 0,
    latency_ms          INT NOT NULL DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'complete',  -- complete | failed
    warning             TEXT,
    idempotency_key      TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (run_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_run_steps_run ON run_steps (run_id, step_index);

ALTER TABLE run_steps ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_run_steps ON run_steps
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- ----------------------------------------------------------------------------
-- Claims / Proof Layer (blueprint 2.2)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS claims (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    run_id          UUID NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    text            TEXT NOT NULL,
    state           TEXT NOT NULL,   -- verified | single_source | conflicting | unverified
    note            TEXT,
    ordinal         INT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE claims ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_claims ON claims
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- A citation can only be emitted if it resolves to a retrieved chunk with a
-- matching span (blueprint Part 3, row 6). This table is populated ONLY by
-- the system's span-matching code — never authored by the model.
CREATE TABLE IF NOT EXISTS claim_sources (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    claim_id        UUID NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
    source_name     TEXT NOT NULL,
    span_text       TEXT NOT NULL,
    chunk_id        UUID REFERENCES chunks(id) ON DELETE SET NULL,
    match_score     NUMERIC(6,4),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE claim_sources ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_claim_sources ON claim_sources
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- ----------------------------------------------------------------------------
-- Entitlement & Metering — append-only, double-entry ledger (blueprint 4.4,
-- 5.1). This table is the entire trust promise. Never UPDATE or DELETE a
-- row here — only INSERT. Balance is always derived by summing.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ledger_entries (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    run_id          UUID REFERENCES runs(id) ON DELETE SET NULL,
    entry_type      TEXT NOT NULL,   -- hold | capture | release | topup | grant
    amount          NUMERIC(12,4) NOT NULL,  -- positive=credit, negative=debit
    reason          TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ledger_user ON ledger_entries (user_id);
CREATE INDEX IF NOT EXISTS idx_ledger_run ON ledger_entries (run_id);

ALTER TABLE ledger_entries ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_ledger ON ledger_entries
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- ----------------------------------------------------------------------------
-- Worker role — the ONLY role permitted to bypass RLS, and only for the
-- purpose of the job-queue dispatch query (finding the next run to execute
-- across all tenants). This is a narrower, explicit, audited exemption
-- rather than the application generally running as a superuser. Once a run
-- is claimed, the worker re-opens a tenant-scoped session (see
-- services/run_engine.py `_claim_next_run`) for everything else it does —
-- BYPASSRLS is used for exactly one query, never for reading tenant data.
-- ----------------------------------------------------------------------------
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nexus_worker') THEN
        CREATE ROLE nexus_worker LOGIN PASSWORD 'nexus_worker_pw' BYPASSRLS;
    END IF;
END
$$;
GRANT ALL ON ALL TABLES IN SCHEMA public TO nexus_worker;
GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO nexus_worker;

CREATE TABLE IF NOT EXISTS injection_canaries (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payload         TEXT NOT NULL,
    description     TEXT NOT NULL,
    last_run_at     TIMESTAMPTZ,
    last_result     TEXT   -- pass | fail
);

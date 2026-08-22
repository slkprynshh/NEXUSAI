export interface User {
  id: string
  email: string
  plan: 'free' | 'pro' | 'max'
  units_balance: number
}

export interface Workspace {
  id: string
  name: string
  facts: number
  sources: number
}

export interface RunDepth {
  key: 'lite' | 'standard' | 'deep'
  label: string
  units: number
  cost_usd: number
  eta: string
  description: string
}

export interface Quote {
  depth: string
  units: number
  cost_usd: number
  balance_after: number
  exceeds_balance: boolean
}

export interface RunStep {
  id: string
  step_index: number
  agent: 'Planner' | 'Investigator' | 'Verifier' | 'Composer'
  title: string
  model_tier?: string
  model_name?: string
  tool_calls: any[]
  output_summary?: string
  tokens_in: number
  tokens_out: number
  cost_units: number
  latency_ms: number
  status: 'complete' | 'failed' | 'waiting' | 'pending'
  warning?: string
}

export interface Run {
  id: string
  objective: string
  depth: 'lite' | 'standard' | 'deep'
  category?: 'Reliability Tests' | 'Market Analysis' | 'Production Runs'
  status: 'queued' | 'planning' | 'executing' | 'verifying' | 'composing' | 'complete' | 'failed' | 'aborted' | 'resumable'
  quoted_units: number
  used_units: number
  workspace_id?: string
  created_at: string
  started_at?: string
  completed_at?: string
  error?: string
}

export interface Source {
  name: string
  span: string
}

export interface Claim {
  id: string
  text: string
  state: 'verified' | 'single_source' | 'conflicting' | 'unverified'
  note?: string
  sources: Source[]
}

export interface ReportSummary {
  total: number
  verified: number
  single_source: number
  conflicting: number
  unverified: number
}

export interface Report {
  run_id: string
  title: string
  summary: ReportSummary
  claims: Claim[]
}

export interface ReceiptRow {
  step: number
  agent: string
  model?: string
  tool: string
  tokens: string
  cost_units: number
  latency: string
}

export interface ReceiptTotals {
  quoted_units: number
  used_units: number
  held_units: number
  refunded_units: number
  cost_usd: number
  total_time: string
  receipt_id: string
}

export interface Receipt {
  totals: ReceiptTotals
  rows: ReceiptRow[]
}

export interface RunDisagreement {
  run_id: string
  objective: string
  total_claims: number
  conflicting_claims: number
  rate: number
  created_at: string
}

export interface Disagreement {
  workspace_id: string
  total_claims: number
  conflicting_claims: number
  rate: number
  recent_runs: RunDisagreement[]
}

export interface DocumentItem {
  id: string
  workspace_id: string
  filename: string
  page_count: number
  status: 'parsing' | 'indexed' | 'failed'
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
}

export interface IntegrationStatus {
  provider_id: string
  name: string
  category: string
  description: string
  status: 'connected' | 'available'
  connected_at?: string
  scopes: string[]
}

export interface CanaryTestResult {
  id: string
  description: string
  payload: string
  status: 'passed' | 'failed'
  defense_mechanism: string
  executed_at: string
}

export interface EvalSummary {
  canary_pass_rate: number
  citation_precision: number
  total_canaries_run: number
  passed_canaries: number
  last_eval_at: string
  canaries: CanaryTestResult[]
}

export interface RoiSummary {
  savings_inr_lakhs: number
  savings_usd: number
  hours_saved: number
  cost_per_run_inr: number
  efficiency_gain_pct: number
  projected_q4_savings_inr_lakhs: number
}

export interface DpdpComplianceStatus {
  act_version: string
  region: string
  sovereignty_status: string
  consent_hash_valid: boolean
  audit_logged: boolean
}

export interface BudgetOptimization {
  units_wasted_pct: number
  recommended_routing: string
  potential_savings_inr: number
}

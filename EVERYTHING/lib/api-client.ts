import {
  AuthResponse, Claim, Disagreement, DocumentItem, Quote, Receipt, Report, Run, RunDepth, RunStep, User, Workspace
} from './types'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

class ApiClient {
  private token: string | null = null

  constructor() {
    if (typeof window !== 'undefined') {
      this.token = localStorage.getItem('nexus_token') || '44444444-4444-4444-4444-444444444444' // fallback to demo user ID
    }
  }

  public setToken(token: string) {
    this.token = token
    if (typeof window !== 'undefined') {
      localStorage.setItem('nexus_token', token)
    }
  }

  public getToken(): string | null {
    if (!this.token && typeof window !== 'undefined') {
      this.token = localStorage.getItem('nexus_token')
    }
    return this.token
  }

  public logout() {
    this.token = null
    if (typeof window !== 'undefined') {
      localStorage.removeItem('nexus_token')
    }
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const token = this.getToken()
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string> || {}),
    }

    if (token) {
      headers['Authorization'] = token.startsWith('Bearer ') ? token : `Bearer ${token}`
    }

    if (!(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json'
    }

    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    })

    if (!response.ok) {
      let errorDetail = 'API Request failed'
      try {
        const errJson = await response.json()
        errorDetail = errJson.detail || errJson.message || errorDetail
      } catch {
        errorDetail = await response.text() || errorDetail
      }
      throw new Error(errorDetail)
    }

    return response.json() as Promise<T>
  }

  // --- Auth API ---
  async signup(email: string, password: string, tenant_name?: string): Promise<AuthResponse> {
    const res = await this.request<AuthResponse>('/auth/signup', {
      method: 'POST',
      body: JSON.stringify({ email, password, tenant_name: tenant_name || 'My Workspace' }),
    })
    if (res.access_token) {
      this.setToken(res.access_token)
    }
    return res
  }

  async login(email: string, password: string): Promise<AuthResponse> {
    const res = await this.request<AuthResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    })
    if (res.access_token) {
      this.setToken(res.access_token)
    }
    return res
  }

  async getHealth(): Promise<{ status: string }> {
    return this.request<{ status: string }>('/health')
  }

  async getMe(): Promise<User> {
    return this.request<User>('/users/me')
  }

  async topUp(units: number): Promise<User> {
    return this.request<User>('/users/me/topup', {
      method: 'POST',
      body: JSON.stringify({ units }),
    })
  }

  // --- Workspaces API ---
  async listWorkspaces(): Promise<Workspace[]> {
    return this.request<Workspace[]>('/workspaces')
  }

  async createWorkspace(name: string): Promise<Workspace> {
    return this.request<Workspace>('/workspaces', {
      method: 'POST',
      body: JSON.stringify({ name }),
    })
  }

  async getDisagreement(workspaceId: string): Promise<Disagreement> {
    return this.request<Disagreement>(`/workspaces/${workspaceId}/disagreement`)
  }

  // --- Runs API ---
  async getRunDepths(): Promise<RunDepth[]> {
    return this.request<RunDepth[]>('/plans/depths')
  }

  async getQuote(depth: string): Promise<Quote> {
    return this.request<Quote>(`/runs/quote?depth=${depth}`)
  }

  async listRuns(): Promise<Run[]> {
    return this.request<Run[]>('/runs')
  }

  async createRun(data: {
    objective: string
    depth: 'lite' | 'standard' | 'deep'
    workspace_id?: string
    max_steps?: number
    max_seconds?: number
  }): Promise<Run> {
    return this.request<Run>('/runs', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  async getRun(id: string): Promise<Run> {
    return this.request<Run>(`/runs/${id}`)
  }

  async getRunSteps(id: string): Promise<RunStep[]> {
    return this.request<RunStep[]>(`/runs/${id}/steps`)
  }

  async extendRun(id: string, additional_units: number): Promise<{ message: string; run: Run }> {
    return this.request<{ message: string; run: Run }>(`/runs/${id}/extend`, {
      method: 'POST',
      body: JSON.stringify({ additional_units }),
    })
  }

  async getReport(id: string): Promise<Report> {
    return this.request<Report>(`/runs/${id}/report`)
  }

  async getReceipt(id: string): Promise<Receipt> {
    return this.request<Receipt>(`/runs/${id}/receipt`)
  }

  async exportReport(id: string, format: 'markdown' | 'json' = 'markdown'): Promise<void> {
    const token = this.getToken()
    const url = `${API_BASE}/runs/${id}/export?format=${format}`
    const res = await fetch(url, {
      headers: {
        'Authorization': token ? (token.startsWith('Bearer ') ? token : `Bearer ${token}`) : '',
      }
    })
    if (!res.ok) throw new Error('Failed to export report')
    const blob = await res.blob()
    const downloadUrl = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = downloadUrl
    a.download = `nexus-report-${id}.${format === 'markdown' ? 'md' : 'json'}`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.URL.revokeObjectURL(downloadUrl)
  }

  // --- Documents / Knowledge API ---
  async listDocuments(workspaceId?: string): Promise<DocumentItem[]> {
    const url = workspaceId ? `/documents?workspace_id=${workspaceId}` : '/documents'
    return this.request<DocumentItem[]>(url)
  }

  async uploadDocument(file: File, workspaceId: string): Promise<DocumentItem> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('workspace_id', workspaceId)

    return this.request<DocumentItem>('/documents/upload', {
      method: 'POST',
      body: formData,
    })
  }

  // --- Billing API ---
  async getBillingHistory(): Promise<any[]> {
    return this.request<any[]>('/billing/history')
  }

  // --- Integrations API ---
  async listIntegrations(): Promise<IntegrationStatus[]> {
    return this.request<IntegrationStatus[]>('/integrations')
  }

  async connectIntegration(providerId: string, apiKey?: string): Promise<IntegrationStatus> {
    return this.request<IntegrationStatus>(`/integrations/${providerId}/connect`, {
      method: 'POST',
      body: JSON.stringify({ api_key: apiKey }),
    })
  }

  async disconnectIntegration(providerId: string): Promise<{ status: string }> {
    return this.request<{ status: string }>(`/integrations/${providerId}/disconnect`, {
      method: 'POST',
    })
  }

  async testIntegration(providerId: string): Promise<{ status: string; message: string; latency_ms: number }> {
    return this.request<{ status: string; message: string; latency_ms: number }>(`/integrations/${providerId}/test`, {
      method: 'POST',
    })
  }

  // --- Developer API Keys & Monetization ---
  async listApiKeys(): Promise<any[]> {
    return this.request<any[]>('/developer/keys')
  }

  async createApiKey(name: string): Promise<any> {
    return this.request<any>('/developer/keys', {
      method: 'POST',
      body: JSON.stringify({ name }),
    })
  }

  async revokeApiKey(keyId: string): Promise<any> {
    return this.request<any>(`/developer/keys/${keyId}`, {
      method: 'DELETE',
    })
  }

  // --- Subscriptions & White-Label Partner Portal ---
  async listPlans(): Promise<any[]> {
    return this.request<any[]>('/subscriptions/plans')
  }

  async upgradePlan(planId: string): Promise<any> {
    return this.request<any>('/subscriptions/upgrade', {
      method: 'POST',
      body: JSON.stringify({ plan_id: planId }),
    })
  }

  async contactSales(data: { name: string; work_email: string; company_name: string; team_size?: string; use_case?: string }): Promise<any> {
    return this.request<any>('/subscriptions/contact-sales', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  async getWhiteLabel(): Promise<any> {
    return this.request<any>('/subscriptions/white-label')
  }

  async saveWhiteLabel(data: { custom_logo_url?: string; brand_color?: string; company_name?: string; custom_domain?: string }): Promise<any> {
    return this.request<any>('/subscriptions/white-label', {
      method: 'POST',
      body: JSON.stringify(data),
    })
  }

  // --- SSE Stream Connection ---
  streamRunEvents(runId: string, onStep: (step: RunStep) => void, onError?: (err: any) => void): () => void {
    const token = this.getToken()
    const url = `${API_BASE}/runs/${runId}/stream?token=${encodeURIComponent(token || '')}`
    const eventSource = new EventSource(url)

    eventSource.onmessage = (event) => {
      try {
        const step: RunStep = JSON.parse(event.data)
        onStep(step)
      } catch (e) {
        console.error('Failed to parse SSE step data:', e)
      }
    }

    eventSource.onerror = (error) => {
      if (onError) onError(error)
      eventSource.close()
    }

    return () => {
      eventSource.close()
    }
  }
}

export const api = new ApiClient()

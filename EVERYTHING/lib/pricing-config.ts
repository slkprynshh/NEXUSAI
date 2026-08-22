export interface PricingPlan {
  id: 'basic' | 'pro' | 'enterprise'
  name: string
  tagline: string
  monthlyPrice: number
  annualMonthlyPrice: number
  includedUnits: number
  isPopular?: boolean
  badgeText?: string
  targetAudience: string
  primaryCta: string
  secondaryCta?: string
  features: string[]
  limitations?: string[]
}

export interface FeatureComparisonGroup {
  category: string
  features: {
    name: string
    description?: string
    basic: string | boolean
    pro: string | boolean
    enterprise: string | boolean
  }[]
}

export interface VerifiedPipelineStep {
  step: number
  title: string
  description: string
  agentRole: string
  badgeText: string
}

export const COMMERCIAL_PLANS: PricingPlan[] = [
  {
    id: 'basic',
    name: 'Basic',
    tagline: 'The easiest way to start automating repetitive business workflows.',
    monthlyPrice: 19,
    annualMonthlyPrice: 15,
    includedUnits: 30,
    targetAudience: 'Freelancers, consultants, and small teams launching early AI workflows.',
    primaryCta: 'Start Basic Plan',
    features: [
      '30 Work Units / month included',
      'Standard AI Worker roles (Planner & Investigator)',
      'Basic Knowledge & Document Ingestion (PDF, TXT, MD)',
      'Standard Web RAG & search retrieval',
      'Human Approval Checkpoints',
      'Execution Run History & Trace logs',
      'Standard Email & Community Support'
    ],
    limitations: [
      'No claim-level evidence verification matrix',
      'No developer API access or webhooks',
      'No dedicated worker concurrency'
    ]
  },
  {
    id: 'pro',
    name: 'Pro Workforce',
    tagline: 'The recommended plan for operational teams with recurring AI workloads.',
    monthlyPrice: 79,
    annualMonthlyPrice: 65,
    includedUnits: 300,
    isPopular: true,
    badgeText: 'MOST POPULAR',
    targetAudience: 'Growing businesses, agencies, and operational teams requiring verified reliability.',
    primaryCta: 'Upgrade to Pro Workforce',
    features: [
      '300 Work Units / month included',
      'Advanced AI Worker roles (Planner, Investigator, Verifier, Composer)',
      'Verified & Audited Outputs with Span-Level Evidence Matching',
      'Workspace Disagreement Analytics & Contradiction Signal',
      'Full Document Ingestion (PDF, DOCX, MD, TXT)',
      'Export Dossiers in Standalone Markdown & JSON',
      'Priority Worker Loop Execution Queue',
      'Programmatic Developer API Access (nx_live_... keys)',
      'Priority Customer Support'
    ]
  },
  {
    id: 'enterprise',
    name: 'Enterprise Grid',
    tagline: 'Turn Nexus AI into part of your organization’s core operational infrastructure.',
    monthlyPrice: 499,
    annualMonthlyPrice: 399,
    includedUnits: 2000,
    badgeText: 'CUSTOM LICENSING',
    targetAudience: 'Large enterprises, regulated organizations, and high-volume operations.',
    primaryCta: 'Talk to Sales',
    secondaryCta: 'Request Custom Proposal',
    features: [
      '2,000+ Custom Work Units / month with volume overage discounts',
      'Dedicated Worker Infrastructure (AWS/Azure/GCP VPC BYOC Option)',
      'MicroVM Sandboxing for Untrusted Code & Scrapes (gVisor/Firecracker)',
      'Model Context Protocol (MCP) Gateway (Salesforce, HubSpot, Jira, Slack, Zendesk)',
      'Role-Based Access Control (RBAC) & SAML/OIDC Single Sign-On',
      'Real-Time SIEM Audit Logging (Datadog, Splunk, CloudWatch)',
      'White-Label Partner Branding & Custom Domain Routing',
      'Custom SLA & 24/7 Dedicated Account Manager',
      'Procurement & Enterprise MSA Legal Support'
    ]
  }
]

export const API_PRICING_CONFIG = {
  title: 'NEXUS Programmatic API',
  tagline: 'Build custom business applications, workflow triggers, and verified research agents on top of Nexus AI.',
  includedInPlans: ['pro', 'enterprise'],
  models: [
    {
      tier: 'Metered Pay-As-You-Go',
      description: 'Trigger workflows via REST and SSE stream. Pay only for consumed Work Units.',
      rateLimit: '60 requests / minute',
      keyFormat: 'nx_live_xxxxxxxxxxxxxxxx'
    },
    {
      tier: 'Enterprise API Partner',
      description: 'Dedicated rate limits, custom tool webhook callbacks, and bulk Work Unit pricing.',
      rateLimit: '1,000+ requests / minute',
      keyFormat: 'nx_ent_xxxxxxxxxxxxxxxx'
    }
  ],
  unitEconomics: [
    { action: 'Planner Agent (Sonnet Reasoning)', cost: '0.0072 Work Units / run' },
    { action: 'Investigator Parallel Scrape & RAG', cost: '0.0010 Work Units / call' },
    { action: 'Verifier Citation Audit', cost: '0.0034 Work Units / claim' },
    { action: 'Composer Synthesis & Export', cost: '0.0048 Work Units / report' }
  ]
}

export const VERIFIED_PIPELINE_STEPS: VerifiedPipelineStep[] = [
  { step: 1, title: 'Generate & Plan', description: 'Planner Agent decomposes objective into structured research tasks.', agentRole: 'Planner', badgeText: 'Reasoning Tier' },
  { step: 2, title: 'Parallel Research', description: 'Investigator Agent retrieves web sources & enterprise RAG documents.', agentRole: 'Investigator', badgeText: 'Fast Execution' },
  { step: 3, title: 'Cross-Check Spans', description: 'Verifier Agent matches claims against raw text spans character-by-character.', agentRole: 'Verifier', badgeText: 'Audit Core' },
  { step: 4, title: 'Attach Evidence', description: 'Classifies claims as Verified, Single Source, or Conflicting.', agentRole: 'Verifier', badgeText: 'Proof Layer' },
  { step: 5, title: 'Verification Matrix', description: 'Calculates Workspace Disagreement Rate across historical runs.', agentRole: 'Engine', badgeText: 'Analytics' },
  { step: 6, title: 'Human Approval', description: 'Pauses execution if budget ceiling or risk threshold is crossed.', agentRole: 'HITL Intercept', badgeText: 'Governance' },
  { step: 7, title: 'Audited Dossier', description: 'Synthesizes verified summary report with itemized financial receipt.', agentRole: 'Composer', badgeText: 'Final Output' }
]

export const FEATURE_MATRIX: FeatureComparisonGroup[] = [
  {
    category: 'AI Worker & Execution Capacity',
    features: [
      { name: 'Monthly Work Units Included', description: 'Base monthly execution quota', basic: '30 Units', pro: '300 Units', enterprise: '2,000+ Custom' },
      { name: 'AI Worker Roles Included', description: 'Access to specialized agents', basic: 'Planner & Investigator', pro: 'All 4 Agents', enterprise: 'Custom & Enterprise Agents' },
      { name: 'Execution Worker Loop Queue', description: 'Job queue prioritization', basic: 'Standard Queue', pro: 'Priority Queue', enterprise: 'Dedicated Infrastructure' },
      { name: 'Max Execution Ceiling per Run', description: 'Max runtime per task', basic: '5 Minutes', pro: '15 Minutes', enterprise: 'Custom Timeouts' }
    ]
  },
  {
    category: 'Verification & Reliability',
    features: [
      { name: 'Evidence-Backed Output Reports', description: 'Claim verification matrix', basic: false, pro: true, enterprise: true },
      { name: 'Span-Level Source Matching', description: 'Raw snippet highlighting', basic: false, pro: true, enterprise: true },
      { name: 'Workspace Disagreement Rate', description: 'Accumulated conflict signal', basic: 'Basic', pro: 'Advanced Analytics', enterprise: 'Enterprise Governance' },
      { name: 'Human-In-The-Loop Intercepts', description: 'Pause on risk breach', basic: true, pro: true, enterprise: 'Advanced Custom Rules' }
    ]
  },
  {
    category: 'Knowledge Base & Integrations',
    features: [
      { name: 'Document Ingestion Formats', description: 'Supported file types', basic: 'PDF, TXT, MD', pro: 'PDF, DOCX, MD, TXT', enterprise: 'All Formats + Custom API' },
      { name: 'Model Context Protocol (MCP)', description: 'Salesforce, HubSpot, Jira, Slack', basic: false, pro: 'Standard Connectors', enterprise: 'Full MCP Gateway + Custom' },
      { name: 'MicroVM Sandboxed Execution', description: 'Firecracker / gVisor isolation', basic: false, pro: false, enterprise: true }
    ]
  },
  {
    category: 'Developer & Security Governance',
    features: [
      { name: 'Programmatic API Access', description: 'nx_live_... bearer keys', basic: false, pro: true, enterprise: 'Custom Rate Limits' },
      { name: 'SAML / OIDC Single Sign-On', description: 'Enterprise identity provider', basic: false, pro: false, enterprise: true },
      { name: 'SIEM Audit Logging', description: 'Datadog, Splunk, CloudWatch logs', basic: false, pro: false, enterprise: true },
      { name: 'White-Label Branding & Domain', description: 'Custom domain and theme', basic: false, pro: false, enterprise: true },
      { name: 'BYOC VPC Deployment Option', description: 'Isolated AWS/Azure/GCP VPC', basic: false, pro: false, enterprise: true },
      { name: 'SLA & Support Level', description: 'Guaranteed uptime and support', basic: 'Community Support', pro: 'Priority Email', enterprise: '24/7 Dedicated SLA' }
    ]
  }
]

export const PRICING_FAQ = [
  {
    question: 'What are Work Units and how are they consumed?',
    answer: 'Work Units measure the exact compute and tool execution your automated workflows consume. Simple single-source queries consume ~0.02 Work Units, while deep 15-minute verified research runs consume ~4 to 12 Work Units. Unused pre-flight holds are automatically refunded to your balance upon run completion.'
  },
  {
    question: 'What makes NEXUS Verified AI Outputs different from a normal chatbot?',
    answer: 'Standard LLMs generate answers without proof. NEXUS operates an explicit 4-agent verification pipeline that extracts individual factual claims, matches them against raw text snippets from retrieved documents, and labels each claim as Verified, Single Source, or Conflicting.'
  },
  {
    question: 'What happens if my workflow exceeds my plan’s included Work Units?',
    answer: 'NEXUS never silently cancels your work. When a run approaches your budget limit, the engine safely checkpoints all work done so far and enters a "resumable" state. You can approve a unit top-up with one click to resume execution from the exact step where it paused.'
  },
  {
    question: 'Can I integrate NEXUS into my own custom software via API?',
    answer: 'Yes! Pro and Enterprise plans include programmatic API keys (nx_live_...). You can launch workflow runs, receive real-time SSE execution events, and fetch structured claim reports directly from your backend services.'
  },
  {
    question: 'Does NEXUS support custom enterprise deployment or BYOC?',
    answer: 'Yes. Enterprise Grid customers can deploy NEXUS worker nodes inside their own isolated AWS, Azure, or GCP VPC (Bring Your Own Cloud). Your documents, embeddings, and LLM payloads remain completely within your corporate boundary.'
  }
]

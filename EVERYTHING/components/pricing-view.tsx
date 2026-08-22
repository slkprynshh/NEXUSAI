import React, { useState } from 'react'
import {
  COMMERCIAL_PLANS,
  FEATURE_MATRIX,
  API_PRICING_CONFIG,
  VERIFIED_PIPELINE_STEPS,
  PRICING_FAQ,
  PricingPlan
} from '../lib/pricing-config'
import { api } from '../lib/api-client'
import {
  Check, Zap, ShieldCheck, Code, Building, HelpCircle, ArrowRight,
  Sparkles, FileText, AlertTriangle, Lock, DollarSign, X, CheckCircle
} from 'lucide-react'

export function PricingView({ navigate, onRefreshUser }: { navigate: (path: string) => void; onRefreshUser: () => void }) {
  const [billingInterval, setBillingInterval] = useState<'monthly' | 'annual'>('annual')
  const [salesModalOpen, setSalesModalOpen] = useState(false)
  const [upgradingId, setUpgradingId] = useState<string | null>(null)
  const [notice, setNotice] = useState('')

  // Sales Form State
  const [salesForm, setSalesForm] = useState({ name: '', work_email: '', company_name: '', team_size: '10-50', use_case: '' })
  const [submittingSales, setSubmittingSales] = useState(false)
  const [salesSuccess, setSalesSuccess] = useState('')

  const handlePlanClick = async (plan: PricingPlan) => {
    if (plan.id === 'enterprise') {
      setSalesModalOpen(true)
      return
    }

    setUpgradingId(plan.id)
    try {
      const res = await api.upgradePlan(plan.id)
      setNotice(`Successfully upgraded to ${res.new_plan}! Credited +${res.units_credited} Work Units to your balance.`)
      onRefreshUser()
    } catch (err: any) {
      setNotice(`Upgrade failed: ${err.message}`)
    } finally {
      setUpgradingId(null)
    }
  }

  const handleSalesSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!salesForm.name || !salesForm.work_email || !salesForm.company_name) return
    setSubmittingSales(true)
    try {
      const res = await api.contactSales(salesForm)
      setSalesSuccess(res.message)
    } catch (err: any) {
      setNotice(`Sales request failed: ${err.message}`)
    } finally {
      setSubmittingSales(false)
    }
  }

  return (
    <div className="page-content" style={{ maxWidth: '1200px', margin: '0 auto', padding: '40px 24px' }}>
      
      {/* Notice Banner */}
      {notice && (
        <div className="inline-notice" role="status" style={{ marginBottom: '24px' }}>
          <CheckCircle />
          <span>{notice}</span>
          <button className="icon-button" onClick={() => setNotice('')}><X /></button>
        </div>
      )}

      {/* Hero Header */}
      <div style={{ textAlign: 'center', marginBottom: '40px' }}>
        <div className="eyebrow" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '6px 14px', borderRadius: '20px', background: 'var(--accent)', fontSize: '11px', color: 'var(--primary)', fontWeight: 600, marginBottom: '16px' }}>
          <Sparkles style={{ width: '14px', height: '14px' }} /> Commercial Tiers & Enterprise Licensing
        </div>
        <h1 style={{ fontSize: '38px', fontWeight: 800, margin: '0 0 16px', letterSpacing: '-0.02em', lineHeight: '1.2' }}>
          AI Workforce Platform for Businesses
        </h1>
        <p style={{ fontSize: '16px', color: 'var(--muted-foreground)', maxWidth: '680px', margin: '0 auto 28px', lineHeight: '1.6' }}>
          NEXUS AI turns repetitive business workflows into reliable, citation-verified operations. Pay for automated capacity, evidence verification, and enterprise governance.
        </p>

        {/* Monthly / Annual Billing Toggle */}
        <div style={{ display: 'inline-flex', alignItems: 'center', background: 'var(--accent)', padding: '4px', borderRadius: '30px', border: '1px solid var(--border)' }}>
          <button
            onClick={() => setBillingInterval('monthly')}
            style={{
              padding: '8px 20px',
              borderRadius: '20px',
              border: 'none',
              background: billingInterval === 'monthly' ? 'var(--primary)' : 'transparent',
              color: billingInterval === 'monthly' ? 'var(--primary-foreground)' : 'var(--muted-foreground)',
              fontWeight: 600,
              fontSize: '13px',
              cursor: 'pointer',
              transition: 'all 0.2s ease'
            }}
          >
            Monthly Billing
          </button>
          <button
            onClick={() => setBillingInterval('annual')}
            style={{
              padding: '8px 20px',
              borderRadius: '20px',
              border: 'none',
              background: billingInterval === 'annual' ? 'var(--primary)' : 'transparent',
              color: billingInterval === 'annual' ? 'var(--primary-foreground)' : 'var(--muted-foreground)',
              fontWeight: 600,
              fontSize: '13px',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            Annual Billing <span style={{ fontSize: '10px', background: 'oklch(.76 .13 155)', color: '#000', padding: '2px 6px', borderRadius: '10px', fontWeight: 700 }}>SAVE 20%</span>
          </button>
        </div>
      </div>

      {/* 3 Commercial Pricing Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '24px', marginBottom: '60px', alignItems: 'stretch' }}>
        {COMMERCIAL_PLANS.map(plan => {
          const price = billingInterval === 'annual' ? plan.annualMonthlyPrice : plan.monthlyPrice
          return (
            <div
              key={plan.id}
              className="panel"
              style={{
                padding: '32px 28px',
                display: 'flex',
                flexDirection: 'column',
                position: 'relative',
                border: plan.isPopular ? '2px solid var(--primary)' : '1px solid var(--border)',
                boxShadow: plan.isPopular ? '0 8px 32px oklch(.55 .18 240 / 15%)' : 'none',
                background: plan.isPopular ? 'var(--accent)' : 'var(--card-background, var(--accent))'
              }}
            >
              {plan.badgeText && (
                <div style={{ position: 'absolute', top: '-14px', left: '50%', transform: 'translateX(-50%)', background: plan.isPopular ? 'var(--primary)' : 'var(--border)', color: plan.isPopular ? 'var(--primary-foreground)' : 'var(--foreground)', fontSize: '10px', fontWeight: 800, padding: '4px 14px', borderRadius: '12px', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  {plan.badgeText}
                </div>
              )}

              <div style={{ marginBottom: '20px' }}>
                <h3 style={{ fontSize: '20px', fontWeight: 700, margin: '0 0 6px' }}>{plan.name}</h3>
                <p style={{ fontSize: '12px', color: 'var(--muted-foreground)', minHeight: '36px', margin: 0, lineHeight: '1.5' }}>{plan.tagline}</p>
              </div>

              <div style={{ marginBottom: '24px', borderBottom: '1px solid var(--border)', paddingBottom: '20px' }}>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: '4px' }}>
                  <span style={{ fontSize: '42px', fontWeight: 800, color: 'var(--foreground)' }}>${price}</span>
                  <span style={{ fontSize: '13px', color: 'var(--muted-foreground)' }}>/ month</span>
                </div>
                <div style={{ fontSize: '11px', color: 'var(--primary)', fontWeight: 600, marginTop: '4px' }}>
                  Includes <strong>{plan.includedUnits} Work Units</strong> / mo
                </div>
              </div>

              <div style={{ fontSize: '11px', fontWeight: 600, color: 'var(--muted-foreground)', marginBottom: '12px', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                Audience: {plan.targetAudience}
              </div>

              <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '10px', marginBottom: '28px' }}>
                {plan.features.map((feat, idx) => (
                  <div key={idx} style={{ fontSize: '12px', display: 'flex', alignItems: 'flex-start', gap: '10px', color: 'var(--foreground)' }}>
                    <Check style={{ width: '16px', height: '16px', color: 'oklch(.76 .13 155)', flexShrink: 0, marginTop: '1px' }} />
                    <span style={{ lineHeight: '1.4' }}>{feat}</span>
                  </div>
                ))}
              </div>

              <button
                className={`button ${plan.isPopular ? 'primary' : 'secondary'}`}
                style={{ width: '100%', height: '46px', fontSize: '14px', fontWeight: 700 }}
                onClick={() => handlePlanClick(plan)}
                disabled={upgradingId === plan.id}
              >
                {upgradingId === plan.id ? 'Processing Upgrade...' : plan.primaryCta}
              </button>
            </div>
          )
        })}
      </div>

      {/* Transparent Work Unit Economics */}
      <div className="panel" style={{ padding: '32px', marginBottom: '60px', background: 'var(--accent)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '12px' }}>
          <Zap style={{ width: '24px', height: '24px', color: 'var(--primary)' }} />
          <h2 style={{ fontSize: '20px', fontWeight: 700, margin: 0 }}>Transparent Work Unit Economics</h2>
        </div>
        <p style={{ fontSize: '13px', color: 'var(--muted-foreground)', lineHeight: '1.6', margin: '0 0 20px 0', maxWidth: '800px' }}>
          Work Units measure the amount of AI reasoning, RAG document search, and tool execution your workflows consume. Rather than charging unpredictable API token markups, NEXUS places pre-flight holds and automatically refunds unused credit back to your balance.
        </p>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '16px' }}>
          <div style={{ background: 'var(--card-background, var(--accent))', padding: '16px', borderRadius: '8px', border: '1px solid var(--border)' }}>
            <span style={{ fontSize: '10px', color: 'var(--muted-foreground)', textTransform: 'uppercase', fontWeight: 600 }}>Pre-Flight Hold</span>
            <strong style={{ display: 'block', fontSize: '15px', marginTop: '4px' }}>Quoted + 20% Buffer</strong>
            <span style={{ fontSize: '11px', color: 'var(--muted-foreground)' }}>Reserved prior to run start</span>
          </div>
          <div style={{ background: 'var(--card-background, var(--accent))', padding: '16px', borderRadius: '8px', border: '1px solid var(--border)' }}>
            <span style={{ fontSize: '10px', color: 'var(--muted-foreground)', textTransform: 'uppercase', fontWeight: 600 }}>Actual Usage</span>
            <strong style={{ display: 'block', fontSize: '15px', marginTop: '4px' }}>Captured on Completion</strong>
            <span style={{ fontSize: '11px', color: 'oklch(.76 .13 155)' }}>Exact step token accounting</span>
          </div>
          <div style={{ background: 'var(--card-background, var(--accent))', padding: '16px', borderRadius: '8px', border: '1px solid var(--border)' }}>
            <span style={{ fontSize: '10px', color: 'var(--muted-foreground)', textTransform: 'uppercase', fontWeight: 600 }}>Unused Refunds</span>
            <strong style={{ display: 'block', fontSize: '15px', marginTop: '4px' }}>100% Returned to Ledger</strong>
            <span style={{ fontSize: '11px', color: 'oklch(.76 .13 155)' }}>Instant ledger credit</span>
          </div>
          <div style={{ background: 'var(--card-background, var(--accent))', padding: '16px', borderRadius: '8px', border: '1px solid var(--border)' }}>
            <span style={{ fontSize: '10px', color: 'var(--muted-foreground)', textTransform: 'uppercase', fontWeight: 600 }}>Admission Guardrail</span>
            <span style={{ display: 'block', fontSize: '15px', fontWeight: 700, marginTop: '4px' }}>Resumable Pause</span>
            <span style={{ fontSize: '11px', color: 'var(--muted-foreground)' }}>Prevents silent overspending</span>
          </div>
        </div>
      </div>

      {/* Premium Differentiator: Verified AI Outputs */}
      <div className="panel" style={{ padding: '40px', marginBottom: '60px' }}>
        <div style={{ textAlign: 'center', marginBottom: '32px' }}>
          <div className="eyebrow" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', color: 'oklch(.76 .13 155)', fontWeight: 600, fontSize: '11px', marginBottom: '8px' }}>
            <ShieldCheck style={{ width: '16px', height: '16px' }} /> Premium Governance & Verification Engine
          </div>
          <h2 style={{ fontSize: '28px', fontWeight: 800, margin: '0 0 10px' }}>
            NEXUS VERIFIED vs Standard Unverified AI
          </h2>
          <p style={{ fontSize: '14px', color: 'var(--muted-foreground)', maxWidth: '640px', margin: '0 auto', lineHeight: '1.5' }}>
            NEXUS AI does not simply generate unbacked text answers. For supported workflows, every output is cross-checked against real document spans and audited for enterprise trust.
          </p>
        </div>

        {/* Pipeline Comparison */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 2fr', gap: '24px', marginBottom: '36px' }}>
          {/* Standard AI Box */}
          <div style={{ padding: '24px', background: 'oklch(.55 .14 25 / 10%)', border: '1px solid var(--destructive)', borderRadius: '12px' }}>
            <span style={{ fontSize: '11px', color: 'var(--destructive)', fontWeight: 700, textTransform: 'uppercase' }}>STANDARD LLM WRAPPERS</span>
            <h4 style={{ fontSize: '16px', margin: '8px 0 16px' }}>Generate → Deliver</h4>
            <ul style={{ paddingLeft: '18px', margin: 0, fontSize: '12px', color: 'var(--muted-foreground)', lineHeight: '1.8' }}>
              <li>Single prompt LLM completion</li>
              <li>No document source cross-checking</li>
              <li>High risk of silent hallucinations</li>
              <li>No audit trail or claim verification</li>
            </ul>
          </div>

          {/* NEXUS VERIFIED Pipeline Box */}
          <div style={{ padding: '24px', background: 'oklch(.7 .12 155 / 10%)', border: '1px solid oklch(.76 .13 155)', borderRadius: '12px' }}>
            <span style={{ fontSize: '11px', color: 'oklch(.76 .13 155)', fontWeight: 700, textTransform: 'uppercase' }}>NEXUS VERIFIED WORKFLOW PIPELINE</span>
            <h4 style={{ fontSize: '16px', margin: '8px 0 16px' }}>
              Generate → Research → Cross-Check → Evidence → Verification → Human Approval → Audited Output
            </h4>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '10px', marginTop: '16px' }}>
              {VERIFIED_PIPELINE_STEPS.slice(0, 4).map(step => (
                <div key={step.step} style={{ background: 'var(--accent)', padding: '10px', borderRadius: '6px', fontSize: '11px' }}>
                  <span style={{ fontSize: '9px', color: 'var(--primary)', fontWeight: 700 }}>STEP {step.step}</span>
                  <strong style={{ display: 'block', margin: '2px 0' }}>{step.title}</strong>
                  <span style={{ fontSize: '10px', color: 'var(--muted-foreground)' }}>{step.badgeText}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* NEXUS API Monetization Section */}
      <div className="panel" style={{ padding: '36px', marginBottom: '60px' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '24px' }}>
          <div>
            <div className="eyebrow" style={{ color: 'var(--primary)', fontWeight: 600, fontSize: '11px', marginBottom: '6px' }}>
              <Code style={{ width: '14px', height: '14px', display: 'inline', marginRight: '4px' }} /> Developer Ecosystem
            </div>
            <h2 style={{ fontSize: '24px', fontWeight: 800, margin: 0 }}>{API_PRICING_CONFIG.title}</h2>
            <p style={{ fontSize: '13px', color: 'var(--muted-foreground)', marginTop: '4px' }}>{API_PRICING_CONFIG.tagline}</p>
          </div>
          <button className="button primary" onClick={() => navigate('/settings')}>
            Generate API Key (nx_live_...)
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '20px', marginBottom: '24px' }}>
          {API_PRICING_CONFIG.models.map((m, idx) => (
            <div key={idx} style={{ padding: '20px', background: 'var(--accent)', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <strong style={{ fontSize: '14px', display: 'block', marginBottom: '4px' }}>{m.tier}</strong>
              <p style={{ fontSize: '12px', color: 'var(--muted-foreground)', margin: '0 0 10px 0', lineHeight: '1.4' }}>{m.description}</p>
              <div style={{ fontSize: '11px', color: 'var(--primary)', fontWeight: 600 }}>Rate Limit: {m.rate_limit || m.rateLimit}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Enterprise Section */}
      <div className="panel" style={{ padding: '40px', marginBottom: '60px', background: 'linear-gradient(135deg, var(--accent) 0%, oklch(.25 .05 250) 100%)', border: '1px solid var(--primary)' }}>
        <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '32px', alignItems: 'center' }}>
          <div>
            <div className="eyebrow" style={{ color: 'var(--primary)', fontWeight: 700, fontSize: '11px', marginBottom: '8px' }}>
              <Building style={{ width: '16px', height: '16px', display: 'inline', marginRight: '6px' }} /> ENTERPRISE OPERATIONAL INFRASTRUCTURE
            </div>
            <h2 style={{ fontSize: '32px', fontWeight: 800, margin: '0 0 12px' }}>
              Nexus AI for Enterprise
            </h2>
            <p style={{ fontSize: '14px', color: 'var(--muted-foreground)', lineHeight: '1.6', margin: '0 0 20px 0' }}>
              Deploy NEXUS AI into your organization's isolated cloud environment (AWS, Azure, GCP VPC). Includes custom SLAs, MicroVM sandboxing, SAML/OIDC SSO, and real-time SIEM audit logging.
            </p>
            <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', fontSize: '12px', fontWeight: 600, color: 'var(--foreground)' }}>
              <span>✓ Dedicated VPC Worker Nodes</span>
              <span>✓ SAML / OIDC Single Sign-On</span>
              <span>✓ SIEM Audit Logs (Datadog/Splunk)</span>
              <span>✓ MicroVM Firecracker Sandboxes</span>
            </div>
          </div>

          <div style={{ textAlign: 'center', background: 'var(--accent)', padding: '24px', borderRadius: '12px', border: '1px solid var(--border)' }}>
            <h4 style={{ fontSize: '16px', margin: '0 0 8px' }}>Enterprise Licensing</h4>
            <p style={{ fontSize: '11px', color: 'var(--muted-foreground)', margin: '0 0 16px 0' }}>Custom procurement contracts, volume pricing, and dedicated onboarding.</p>
            <button className="button primary" style={{ width: '100%', height: '42px', fontWeight: 700 }} onClick={() => setSalesModalOpen(true)}>
              Talk to Enterprise Sales
            </button>
          </div>
        </div>
      </div>

      {/* Feature Comparison Matrix */}
      <div className="panel" style={{ padding: '36px', marginBottom: '60px' }}>
        <div style={{ marginBottom: '24px' }}>
          <h2 style={{ fontSize: '22px', fontWeight: 800, margin: '0 0 6px' }}>Detailed Plan Feature Comparison</h2>
          <p style={{ fontSize: '12px', color: 'var(--muted-foreground)', margin: 0 }}>Compare capabilities across Basic, Pro Workforce, and Enterprise Grid.</p>
        </div>

        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '12px' }}>
            <thead>
              <tr style={{ borderBottom: '2px solid var(--border)', textAlign: 'left' }}>
                <th style={{ padding: '12px', width: '40%' }}>Feature / Capability</th>
                <th style={{ padding: '12px', textAlign: 'center', width: '20%' }}>BASIC ($19/mo)</th>
                <th style={{ padding: '12px', textAlign: 'center', width: '20%', color: 'var(--primary)', fontWeight: 700 }}>PRO ($79/mo)</th>
                <th style={{ padding: '12px', textAlign: 'center', width: '20%' }}>ENTERPRISE ($499/mo)</th>
              </tr>
            </thead>
            <tbody>
              {FEATURE_MATRIX.map((group, gIdx) => (
                <React.Fragment key={gIdx}>
                  <tr style={{ background: 'var(--accent)' }}>
                    <td colSpan={4} style={{ padding: '10px 12px', fontWeight: 700, fontSize: '11px', textTransform: 'uppercase', color: 'var(--primary)' }}>
                      {group.category}
                    </td>
                  </tr>
                  {group.features.map((feat, fIdx) => (
                    <tr key={fIdx} style={{ borderBottom: '1px solid var(--border)' }}>
                      <td style={{ padding: '12px' }}>
                        <strong style={{ display: 'block' }}>{feat.name}</strong>
                        {feat.description && <span style={{ fontSize: '10px', color: 'var(--muted-foreground)' }}>{feat.description}</span>}
                      </td>
                      <td style={{ padding: '12px', textAlign: 'center' }}>
                        {typeof feat.basic === 'boolean' ? (feat.basic ? <Check style={{ width: '16px', height: '16px', color: 'oklch(.76 .13 155)', margin: '0 auto' }} /> : '—') : feat.basic}
                      </td>
                      <td style={{ padding: '12px', textAlign: 'center', fontWeight: 600, color: 'var(--primary)' }}>
                        {typeof feat.pro === 'boolean' ? (feat.pro ? <Check style={{ width: '16px', height: '16px', color: 'oklch(.76 .13 155)', margin: '0 auto' }} /> : '—') : feat.pro}
                      </td>
                      <td style={{ padding: '12px', textAlign: 'center' }}>
                        {typeof feat.enterprise === 'boolean' ? (feat.enterprise ? <Check style={{ width: '16px', height: '16px', color: 'oklch(.76 .13 155)', margin: '0 auto' }} /> : '—') : feat.enterprise}
                      </td>
                    </tr>
                  ))}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Frequently Asked Questions */}
      <div className="panel" style={{ padding: '36px', marginBottom: '40px' }}>
        <div style={{ marginBottom: '24px', textAlign: 'center' }}>
          <h2 style={{ fontSize: '24px', fontWeight: 800, margin: '0 0 6px' }}>Frequently Asked Questions</h2>
          <p style={{ fontSize: '12px', color: 'var(--muted-foreground)', margin: 0 }}>Everything you need to know about NEXUS AI pricing, Work Units, and verified reliability.</p>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '20px' }}>
          {PRICING_FAQ.map((faq, idx) => (
            <div key={idx} style={{ padding: '16px', background: 'var(--accent)', borderRadius: '8px', border: '1px solid var(--border)' }}>
              <strong style={{ fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
                <HelpCircle style={{ width: '16px', height: '16px', color: 'var(--primary)' }} /> {faq.question}
              </strong>
              <p style={{ fontSize: '11px', color: 'var(--muted-foreground)', lineHeight: '1.5', margin: 0 }}>{faq.answer}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Talk to Sales Modal */}
      {salesModalOpen && (
        <div className="modal-backdrop" onClick={() => setSalesModalOpen(false)}>
          <div className="modal-content panel" style={{ maxWidth: '520px', padding: '32px' }} onClick={e => e.stopPropagation()}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px' }}>
              <div>
                <h2 style={{ fontSize: '20px', fontWeight: 700, margin: 0 }}>Talk to Enterprise Sales</h2>
                <p style={{ fontSize: '12px', color: 'var(--muted-foreground)', margin: '4px 0 0' }}>Request custom licensing, VPC deployment, or MSA terms.</p>
              </div>
              <button className="icon-button" onClick={() => setSalesModalOpen(false)}><X /></button>
            </div>

            {salesSuccess ? (
              <div style={{ padding: '20px', textAlign: 'center', background: 'oklch(.7 .12 155 / 15%)', border: '1px solid oklch(.76 .13 155)', borderRadius: '8px' }}>
                <CheckCircle style={{ width: '32px', height: '32px', color: 'oklch(.76 .13 155)', marginBottom: '12px' }} />
                <h3 style={{ margin: '0 0 8px', fontSize: '15px' }}>Inquiry Submitted</h3>
                <p style={{ fontSize: '12px', color: 'var(--foreground)', margin: 0 }}>{salesSuccess}</p>
              </div>
            ) : (
              <form onSubmit={handleSalesSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <div>
                  <label style={{ fontSize: '11px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>Full Name *</label>
                  <input
                    type="text"
                    required
                    value={salesForm.name}
                    onChange={e => setSalesForm({ ...salesForm, name: e.target.value })}
                    style={{ width: '100%', padding: '10px', borderRadius: '8px', background: 'var(--accent)', border: '1px solid var(--border)', color: 'var(--foreground)', fontSize: '13px' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '11px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>Work Email *</label>
                  <input
                    type="email"
                    required
                    value={salesForm.work_email}
                    onChange={e => setSalesForm({ ...salesForm, work_email: e.target.value })}
                    style={{ width: '100%', padding: '10px', borderRadius: '8px', background: 'var(--accent)', border: '1px solid var(--border)', color: 'var(--foreground)', fontSize: '13px' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '11px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>Company Name *</label>
                  <input
                    type="text"
                    required
                    value={salesForm.company_name}
                    onChange={e => setSalesForm({ ...salesForm, company_name: e.target.value })}
                    style={{ width: '100%', padding: '10px', borderRadius: '8px', background: 'var(--accent)', border: '1px solid var(--border)', color: 'var(--foreground)', fontSize: '13px' }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: '11px', fontWeight: 600, display: 'block', marginBottom: '4px' }}>Estimated Team / Workflow Use Case</label>
                  <textarea
                    rows={3}
                    placeholder="Describe your workflows, security requirements, or expected Work Unit volume..."
                    value={salesForm.use_case}
                    onChange={e => setSalesForm({ ...salesForm, use_case: e.target.value })}
                    style={{ width: '100%', padding: '10px', borderRadius: '8px', background: 'var(--accent)', border: '1px solid var(--border)', color: 'var(--foreground)', fontSize: '13px' }}
                  />
                </div>
                <button type="submit" className="button primary" style={{ width: '100%', height: '42px', marginTop: '10px' }} disabled={submittingSales}>
                  {submittingSales ? 'Submitting Request...' : 'Submit Enterprise Inquiry'}
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

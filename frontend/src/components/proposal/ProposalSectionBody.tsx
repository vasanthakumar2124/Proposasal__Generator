import type { ReactNode } from 'react'

function formatMoney(amount: unknown, currency = 'INR', suffix = ''): string {
  const num = Number(amount)
  if (amount === null || amount === undefined || amount === '' || !Number.isFinite(num)) {
    return String(amount ?? '')
  }
  const locale = currency === 'INR' ? 'en-IN' : 'en-US'
  const symbol = currency === 'INR' ? '₹' : currency === 'EUR' ? '€' : currency === 'GBP' ? '£' : '$'
  return `${symbol}${Math.round(num).toLocaleString(locale)}${suffix}`
}

function formatEnum(val: unknown): string {
  const s = String(val ?? '').trim()
  if (!s) return ''
  if (/^below_/i.test(s)) return s.replace(/^below_/i, 'Below ').replace(/_/g, ' ')
  return s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

function formatAllocation(val: unknown): string {
  return String(val ?? '')
    .trim()
    .replace(/_/g, '-')
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

function DataTable({
  headers,
  rows,
}: {
  headers: string[]
  rows: ReactNode[][]
}) {
  if (rows.length === 0) return null
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 my-3">
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="bg-blue-900 text-white text-xs uppercase tracking-wide">
            {headers.map((h) => (
              <th key={h} className="px-3 py-2 text-left font-semibold border-b border-blue-950">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((cells, rIdx) => (
            <tr key={rIdx} className={rIdx % 2 === 1 ? 'bg-slate-50' : 'bg-white'}>
              {cells.map((cell, cIdx) => (
                <td key={cIdx} className="px-3 py-2 border-t border-slate-200 align-top text-slate-700">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function BulletList({ items, ordered = false }: { items: unknown[]; ordered?: boolean }) {
  const clean = items.filter((x) => x !== null && x !== undefined && String(x).trim() !== '')
  if (clean.length === 0) return null
  const Tag = ordered ? 'ol' : 'ul'
  return (
    <Tag className={`${ordered ? 'list-decimal' : 'list-disc'} ml-5 space-y-1.5 text-slate-700 text-sm leading-relaxed`}>
      {clean.map((item, i) => (
        <li key={i}>{typeof item === 'object' ? <GenericBlock data={item} /> : String(item)}</li>
      ))}
    </Tag>
  )
}

function SubHeading({ children }: { children: string }) {
  return <h4 className="text-sm font-semibold text-slate-800 mt-4 mb-2">{children}</h4>
}

function GenericBlock({ data }: { data: unknown }) {
  if (data === null || data === undefined) return null
  if (typeof data === 'string') return <p className="text-sm text-slate-700 leading-relaxed mb-2">{data}</p>
  if (typeof data === 'boolean' || typeof data === 'number') return <span className="text-sm text-slate-700">{String(data)}</span>
  if (Array.isArray(data)) return <BulletList items={data} />
  if (typeof data === 'object') {
    const entries = Object.entries(data as Record<string, unknown>).filter(
      ([, v]) => v !== null && v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0),
    )
    if (entries.length === 0) return null
    return (
      <div className="space-y-3">
        {entries.map(([k, v]) => (
          <div key={k}>
            <SubHeading>{formatEnum(k)}</SubHeading>
            <GenericBlock data={v} />
          </div>
        ))}
      </div>
    )
  }
  return null
}

function PricingSection({ data, currency }: { data: Record<string, unknown>; currency: string }) {
  const cur = String(data.currency || currency || 'INR')
  const summaryRows: ReactNode[][] = []
  if (data.one_time_cost) summaryRows.push(['One-Time Development', formatMoney(data.one_time_cost, cur)])
  if (data.monthly_cost) summaryRows.push(['Monthly Subscription', formatMoney(data.monthly_cost, cur, '/month')])
  if (data.annual_cost) summaryRows.push(['Annual Cost (Year 1)', formatMoney(data.annual_cost, cur)])
  if (data.five_year_tco) summaryRows.push([<strong key="tco-l">5-Year TCO</strong>, <strong key="tco-v">{formatMoney(data.five_year_tco, cur)}</strong>])

  const paymentOptions = Array.isArray(data.payment_options) ? data.payment_options : []
  const breakdown = data.effort_breakdown && typeof data.effort_breakdown === 'object' ? (data.effort_breakdown as Record<string, Record<string, unknown>>) : {}
  const effortRows: ReactNode[][] = Object.entries(breakdown).map(([modName, d]) => [
    modName,
    String(d?.hours ?? ''),
    d?.hourly_rate ? formatMoney(d.hourly_rate, cur, '/hr') : '—',
    formatMoney(d?.cost, cur),
  ])
  if (data.platform_setup_cost) {
    effortRows.push([
      'Platform Architecture, Core Licensing & Environments',
      '—',
      'Fixed Base',
      formatMoney(data.platform_setup_cost, cur),
    ])
  }
  if (data.one_time_cost && data.platform_setup_cost) {
    effortRows.push([
      <strong key="tot-l">Total One-Time Development Investment</strong>,
      <strong key="tot-h">{String(data.total_effort_hours ?? '')}</strong>,
      '',
      <strong key="tot-c">{formatMoney(data.one_time_cost, cur)}</strong>,
    ])
  }

  const roiMetrics = Array.isArray(data.roi_metrics) ? data.roi_metrics : []

  return (
    <div className="space-y-4">
      {summaryRows.length > 0 && <DataTable headers={['Item', 'Amount']} rows={summaryRows} />}
      {(Boolean(data.total_effort_hours) || Boolean(data.support_hours_included)) && (
        <div className="flex flex-wrap gap-3 text-xs text-slate-600">
          {Boolean(data.total_effort_hours) && (
            <span className="rounded-md bg-slate-100 px-2.5 py-1 font-medium">
              Total Effort: {String(data.total_effort_hours)} hours
            </span>
          )}
          {Boolean(data.support_hours_included) && (
            <span className="rounded-md bg-slate-100 px-2.5 py-1 font-medium">
              Support Included: {String(data.support_hours_included)} hours/month
            </span>
          )}
        </div>
      )}
      {paymentOptions.length > 0 && (
        <div>
          <SubHeading>Payment Options</SubHeading>
          <DataTable
            headers={['Option', 'Description', 'Amount']}
            rows={paymentOptions.map((opt) => {
              const o = opt as Record<string, unknown>
              return [String(o.type ?? ''), String(o.description ?? ''), formatMoney(o.amount, cur)]
            })}
          />
        </div>
      )}
      {effortRows.length > 0 && (
        <div>
          <SubHeading>Effort Breakdown</SubHeading>
          <DataTable headers={['Module', 'Hours', 'Rate', 'Cost']} rows={effortRows} />
        </div>
      )}
      {roiMetrics.length > 0 && (
        <div>
          <SubHeading>Projected Return on Investment</SubHeading>
          <DataTable
            headers={['Metric', 'Projected Value']}
            rows={roiMetrics.map((m) => {
              const item = m as Record<string, unknown>
              return [String(item.metric ?? ''), String(item.value ?? '')]
            })}
          />
        </div>
      )}
    </div>
  )
}

function TimelineSection({ data }: { data: Record<string, unknown> }) {
  const phases = Array.isArray(data.phases) ? (data.phases as Record<string, unknown>[]) : []
  const isDetailed = phases.length > 0 && ('output' in phases[0] || 'scope' in phases[0])
  const hasExit = phases.length > 0 && Boolean(phases[0].exit_criterion)
  const milestones = Array.isArray(data.milestones) ? data.milestones : []
  const deadlines = Array.isArray(data.rfp_deadlines) ? (data.rfp_deadlines as Record<string, unknown>[]) : []

  return (
    <div className="space-y-4">
      {phases.length > 0 &&
        (isDetailed ? (
          <DataTable
            headers={['Week', 'Scope', 'Modules Used', 'Output', ...(hasExit ? ['Exit Criterion'] : [])]}
            rows={phases.map((p) => [
              String(p.week_range || (p.duration_weeks ? `${p.duration_weeks} weeks` : '')),
              String(p.scope || p.name || ''),
              Array.isArray(p.modules_used) ? p.modules_used.join(', ') : '',
              String(p.output || ''),
              ...(hasExit ? [String(p.exit_criterion || '')] : []),
            ])}
          />
        ) : (
          <DataTable
            headers={['Phase', 'Duration', 'Activities']}
            rows={phases.map((p) => [
              String(p.name || ''),
              p.duration_weeks ? `${p.duration_weeks} weeks` : '',
              Array.isArray(p.activities) ? p.activities.join(', ') : '',
            ])}
          />
        ))}
      {milestones.length > 0 && (
        <div>
          <SubHeading>Milestones</SubHeading>
          <BulletList items={milestones.map((m) => (typeof m === 'object' && m !== null ? (m as Record<string, unknown>).event || JSON.stringify(m) : m))} />
        </div>
      )}
      {deadlines.length > 0 && (
        <div>
          <SubHeading>RFP Target Deadlines</SubHeading>
          <DataTable
            headers={['Milestone', 'Target Date', 'Mandatory']}
            rows={deadlines.map((d) => [String(d.name || ''), String(d.date || ''), d.mandatory ? 'Yes' : 'No'])}
          />
        </div>
      )}
    </div>
  )
}

function ModuleBreakdownSection({ data }: { data: unknown }) {
  const renderRows = (list: unknown[]) =>
    list.map((raw) => {
      const m = typeof raw === 'object' && raw !== null ? (raw as Record<string, unknown>) : { name: String(raw) }
      const title = String(m.name || m.module_name || '')
      const desc = String(m.description || '')
      const steps = Array.isArray(m.workflow_steps) ? m.workflow_steps.map(String).filter(Boolean) : []
      return [
        <strong key="name" className="text-slate-800">{title}</strong>,
        <div key="desc" className="space-y-1">
          {desc && <p>{desc}</p>}
          {steps.length > 0 && (
            <p className="text-xs text-slate-500">
              <strong className="text-slate-600">Workflow:</strong> {steps.join(' → ')}
            </p>
          )}
        </div>,
      ]
    })

  if (Array.isArray(data)) {
    return <DataTable headers={['Module', 'Description & Workflow']} rows={renderRows(data)} />
  }
  const obj = data as Record<string, unknown>
  const std = Array.isArray(obj.standard_modules) ? obj.standard_modules : []
  const cust = Array.isArray(obj.custom_modules) ? obj.custom_modules : []
  return (
    <div className="space-y-4">
      {std.length > 0 && (
        <div>
          <SubHeading>Standard Modules</SubHeading>
          <DataTable headers={['Module', 'Description & Workflow']} rows={renderRows(std)} />
        </div>
      )}
      {cust.length > 0 && (
        <div>
          <SubHeading>Custom Modules</SubHeading>
          <DataTable headers={['Module', 'Description & Workflow']} rows={renderRows(cust)} />
        </div>
      )}
    </div>
  )
}

function TechStackSection({ data }: { data: Record<string, unknown> }) {
  const alignment = data.alignment && typeof data.alignment === 'object' ? (data.alignment as Record<string, unknown>) : null
  const layers = Object.entries(data).filter(([k, v]) => k !== 'rationale' && k !== 'alignment' && Array.isArray(v) && v.length > 0)
  const rows: ReactNode[][] = layers.map(([layer, items]) => {
    const names = (items as unknown[]).map((t) => (typeof t === 'object' && t !== null ? String((t as Record<string, unknown>).name ?? t) : String(t)))
    return [
      <strong key="l">{formatEnum(layer)}</strong>,
      names.join(', '),
      ...(alignment ? [String(alignment[layer] || '')] : []),
    ]
  })
  return (
    <div className="space-y-3">
      {rows.length > 0 && (
        <DataTable headers={['Layer', 'Technologies', ...(alignment ? ['Requirement Alignment'] : [])]} rows={rows} />
      )}
      {Boolean(data.rationale) && (
        <p className="text-sm text-slate-700 leading-relaxed">
          <strong className="text-slate-900">Why this stack:</strong> {String(data.rationale)}
        </p>
      )}
    </div>
  )
}

function SlaSection({ data }: { data: Record<string, unknown> }) {
  const tiers = Array.isArray(data.sla_tiers) ? (data.sla_tiers as Record<string, unknown>[]) : []
  const credits = data.service_credits && typeof data.service_credits === 'object' ? (data.service_credits as Record<string, unknown>) : {}
  const windows = data.maintenance_windows && typeof data.maintenance_windows === 'object' ? (data.maintenance_windows as Record<string, unknown>) : {}
  const preemptive = Array.isArray(data.preemptive_controls) ? data.preemptive_controls : []
  const amcIn = Array.isArray(data.amc_covered) ? data.amc_covered : []
  const amcOut = Array.isArray(data.amc_excluded) ? data.amc_excluded : []

  return (
    <div className="space-y-4">
      {Boolean(data.uptime_guarantee) && (
        <p className="text-sm text-slate-800">
          <strong>Uptime {String(data.commitment_label || 'Guarantee')}:</strong> {String(data.uptime_guarantee)}
        </p>
      )}
      {tiers.length > 0 && (
        <DataTable
          headers={['Priority', 'Description', 'Response Time', 'Resolution Time']}
          rows={tiers.map((t) => [
            String(t.severity || t.priority || ''),
            String(t.description || ''),
            String(t.response_time || ''),
            String(t.resolution_time || ''),
          ])}
        />
      )}
      {preemptive.length > 0 && (
        <div>
          <SubHeading>Pre-Emptive SLA Controls</SubHeading>
          <BulletList items={preemptive} />
        </div>
      )}
      {(amcIn.length > 0 || amcOut.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {amcIn.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <h5 className="text-xs font-bold uppercase tracking-wide text-blue-900 mb-2">Included Under AMC</h5>
              <BulletList items={amcIn} />
            </div>
          )}
          {amcOut.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <h5 className="text-xs font-bold uppercase tracking-wide text-slate-700 mb-2">Excluded From AMC</h5>
              <BulletList items={amcOut} />
            </div>
          )}
        </div>
      )}
      {Object.keys(credits).length > 0 && (
        <div>
          <SubHeading>Service Credits</SubHeading>
          <DataTable
            headers={['Condition', 'Credit']}
            rows={Object.entries(credits).map(([cond, val]) => [formatEnum(cond), String(val)])}
          />
        </div>
      )}
      {Object.keys(windows).length > 0 && (
        <div>
          <SubHeading>Maintenance Windows</SubHeading>
          <ul className="list-disc ml-5 space-y-1 text-sm text-slate-700">
            {Object.entries(windows).map(([k, v]) => (
              <li key={k}>
                <strong>{formatEnum(k)}:</strong> {String(v)}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function RequirementAnalysisSection({ data }: { data: Record<string, unknown> }) {
  const matrix = data.compliance_matrix && typeof data.compliance_matrix === 'object' ? (data.compliance_matrix as Record<string, unknown>) : null
  const rows = matrix && Array.isArray(matrix.rows) ? (matrix.rows as Record<string, unknown>[]) : []
  const clauses = Array.isArray(data.compliance_clauses) ? data.compliance_clauses : []

  return (
    <div className="space-y-4">
      {Array.isArray(data.functional_requirements) && (
        <div>
          <SubHeading>Functional Requirements</SubHeading>
          <BulletList items={data.functional_requirements} />
        </div>
      )}
      {Array.isArray(data.non_functional_requirements) && (
        <div>
          <SubHeading>Non-Functional Requirements</SubHeading>
          <BulletList items={data.non_functional_requirements} />
        </div>
      )}
      {Array.isArray(data.assumptions) && (
        <div>
          <SubHeading>Assumptions</SubHeading>
          <BulletList items={data.assumptions} />
        </div>
      )}
      {Array.isArray(data.dependencies) && (
        <div>
          <SubHeading>Dependencies</SubHeading>
          <BulletList items={data.dependencies} />
        </div>
      )}
      {rows.length > 0 && (
        <div>
          <SubHeading>RFP Requirements Compliance Matrix</SubHeading>
          <DataTable
            headers={['ID', 'Category', 'Requirement', 'Mandatory', 'Status', 'Notes']}
            rows={rows.map((r) => [
              <span key="id" className="whitespace-nowrap font-medium">{String(r.requirement_id || '')}</span>,
              formatEnum(r.category || ''),
              String(r.description || ''),
              r.mandatory ? 'Yes' : 'No',
              <span
                key="st"
                className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${
                  r.coverage === 'covered'
                    ? 'bg-emerald-100 text-emerald-800'
                    : r.coverage === 'partial'
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-rose-100 text-rose-800'
                }`}
              >
                {formatEnum(r.coverage || '')}
              </span>,
              String(r.gap || 'Included in core delivery scope'),
            ])}
          />
        </div>
      )}
      {clauses.length > 0 && (
        <div>
          <SubHeading>Compliance Clauses</SubHeading>
          <DataTable
            headers={['Clause ID', 'Requirement', 'Source']}
            rows={clauses.map((raw) => {
              const c = typeof raw === 'object' && raw !== null ? (raw as Record<string, unknown>) : { clause: String(raw) }
              return [
                <span key="cid" className="whitespace-nowrap font-medium">{String(c.id || '')}</span>,
                String(c.clause || ''),
                String(c.source_section || ''),
              ]
            })}
          />
        </div>
      )}
    </div>
  )
}

function ProposedSolutionSection({ data }: { data: Record<string, unknown> }) {
  const risks = Array.isArray(data.risk_mitigation) ? (data.risk_mitigation as Record<string, unknown>[]) : []
  const proseOrder = [
    ['overview', ''],
    ['architecture', 'Architecture'],
    ['workflow', 'Workflow'],
    ['data_flow', 'Data Flow'],
    ['operational_optimization', 'Operational & Cost Optimization'],
    ['deployment', 'Deployment'],
    ['security', 'Security'],
    ['scalability', 'Scalability'],
    ['future_expansion', 'Future Expansion'],
  ]
  return (
    <div className="space-y-3">
      {proseOrder.map(([k, title]) => {
        const val = data[k]
        if (!val) return null
        return (
          <div key={k}>
            {title && <SubHeading>{title}</SubHeading>}
            <p className="text-sm text-slate-700 leading-relaxed">{String(val)}</p>
          </div>
        )
      })}
      {risks.length > 0 && (
        <div>
          <SubHeading>Key Risks &amp; Mitigation Plan</SubHeading>
          <DataTable
            headers={['Risk', 'Impact', 'Mitigation Strategy', 'Contingency']}
            rows={risks.map((r) => [
              String(r.risk || ''),
              String(r.impact || ''),
              String(r.mitigation || ''),
              String(r.contingency || ''),
            ])}
          />
        </div>
      )}
    </div>
  )
}

function ExecutiveSummarySection({ data }: { data: Record<string, unknown> }) {
  const kpis = Array.isArray(data.kpi_highlights) ? data.kpi_highlights.map(String) : []
  const benefits = Array.isArray(data.key_benefits) ? data.key_benefits : []
  const fields: [string, string][] = [
    ['business_overview', 'Overview'],
    ['problem_statement', 'Problem Statement'],
    ['proposed_solution', 'Proposed Solution'],
    ['expected_roi', 'Expected ROI'],
    ['business_value', 'Business Value'],
  ]
  return (
    <div className="space-y-3">
      {kpis.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-3">
          {kpis.map((item, idx) => {
            const [val, label] = item.includes('|') ? item.split('|', 2) : [item, '']
            return (
              <div key={idx} className="rounded-lg border border-slate-200 border-t-4 border-t-blue-900 bg-slate-50 p-3">
                <div className="text-base font-bold text-blue-900">{val.trim()}</div>
                {label.trim() && <div className="text-xs text-slate-600 mt-0.5">{label.trim()}</div>}
              </div>
            )
          })}
        </div>
      )}
      {fields.map(([key, label]) =>
        data[key] ? (
          <p key={key} className="text-sm text-slate-700 leading-relaxed">
            <strong className="text-slate-900">{label}:</strong> {String(data[key])}
          </p>
        ) : null,
      )}
      {benefits.length > 0 && (
        <div>
          <SubHeading>Key Benefits</SubHeading>
          <BulletList items={benefits} />
        </div>
      )}
    </div>
  )
}

export default function ProposalSectionBody({
  sectionKey,
  data,
  currency = 'INR',
}: {
  sectionKey: string
  data: unknown
  currency?: string
}) {
  if (data === null || data === undefined) return null
  if (typeof data === 'string') return <p className="text-sm text-slate-700 leading-relaxed">{data}</p>

  if (sectionKey === 'pricing' && typeof data === 'object' && !Array.isArray(data)) {
    return <PricingSection data={data as Record<string, unknown>} currency={currency} />
  }
  if (sectionKey === 'timeline' && typeof data === 'object' && !Array.isArray(data)) {
    return <TimelineSection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'module_breakdown') {
    return <ModuleBreakdownSection data={data} />
  }
  if (sectionKey === 'technology_stack' && typeof data === 'object' && !Array.isArray(data)) {
    return <TechStackSection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'sla' && typeof data === 'object' && !Array.isArray(data)) {
    return <SlaSection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'team' && Array.isArray(data)) {
    return (
      <DataTable
        headers={['Role', 'Seniority', 'Allocation']}
        rows={data.map((raw) => {
          const m = typeof raw === 'object' && raw !== null ? (raw as Record<string, unknown>) : { role: String(raw) }
          return [String(m.role || m.title || ''), String(m.seniority || ''), formatAllocation(m.allocation)]
        })}
      />
    )
  }
  if (sectionKey === 'requirement_analysis' && typeof data === 'object' && !Array.isArray(data)) {
    return <RequirementAnalysisSection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'proposed_solution' && typeof data === 'object' && !Array.isArray(data)) {
    return <ProposedSolutionSection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'executive_summary' && typeof data === 'object' && !Array.isArray(data)) {
    return <ExecutiveSummarySection data={data as Record<string, unknown>} />
  }
  if (sectionKey === 'methodology' && typeof data === 'object' && !Array.isArray(data)) {
    const obj = data as Record<string, unknown>
    return (
      <div className="space-y-3">
        {Boolean(obj.approach) && <p className="text-sm text-slate-700">{String(obj.approach)}</p>}
        {Array.isArray(obj.phases) && <BulletList items={obj.phases} ordered />}
      </div>
    )
  }
  if (sectionKey === 'terms' && typeof data === 'object' && !Array.isArray(data)) {
    const obj = data as Record<string, unknown>
    return (
      <div className="space-y-3">
        {Array.isArray(obj.assumptions) && (<div><SubHeading>Assumptions</SubHeading><BulletList items={obj.assumptions} /></div>)}
        {Array.isArray(obj.exclusions) && (<div><SubHeading>Cost Exclusions</SubHeading><BulletList items={obj.exclusions} /></div>)}
        {Array.isArray(obj.amc_inclusions) && (<div><SubHeading>AMC Inclusions</SubHeading><BulletList items={obj.amc_inclusions} /></div>)}
        {Array.isArray(obj.amc_exclusions) && (<div><SubHeading>AMC Exclusions</SubHeading><BulletList items={obj.amc_exclusions} /></div>)}
        {Boolean(obj.confidentiality) && (<div><SubHeading>Confidentiality</SubHeading><p className="text-sm text-slate-700 leading-relaxed">{String(obj.confidentiality)}</p></div>)}
        {Boolean(obj.warranty) && (<div><SubHeading>Warranty</SubHeading><p className="text-sm text-slate-700 leading-relaxed">{String(obj.warranty)}</p></div>)}
        {Boolean(obj.declaration) && (
          <div className="rounded-r-lg border border-slate-200 border-l-4 border-l-blue-900 bg-slate-50 p-3.5 text-sm text-slate-700">
            <strong className="text-slate-900">Bidder Declaration:</strong> {String(obj.declaration)}
          </div>
        )}
      </div>
    )
  }
  if (sectionKey === 'conclusion' && typeof data === 'object' && !Array.isArray(data)) {
    const obj = data as Record<string, unknown>
    return (
      <div className="space-y-3">
        {Boolean(obj.summary) && <p className="text-sm text-slate-700 leading-relaxed">{String(obj.summary)}</p>}
        {Array.isArray(obj.next_steps) && (
          <div>
            <SubHeading>Next Steps</SubHeading>
            <BulletList items={obj.next_steps} ordered />
          </div>
        )}
      </div>
    )
  }

  return <GenericBlock data={data} />
}

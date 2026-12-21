import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Provider } from 'react-redux'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import GenerateProposal from './GenerateProposal'
import { store } from '../store'
import { proposalsApi } from '../api/proposals'
import { projectsApi } from '../api/projects'
import { rfpApi } from '../api/v2'
import { intelligenceApi } from '../api/intelligence'
import type { RequirementAnalysis, RfpAnalysis } from '../types/generation'
import type { OpportunityIntelligence } from '../types/intelligence'

vi.mock('../api/proposals', () => ({
  proposalsApi: {
    analyzeRequirements: vi.fn(),
    generate: vi.fn(),
    get: vi.fn(),
  },
}))

vi.mock('../api/projects', () => ({
  projectsApi: { list: vi.fn() },
}))

vi.mock('../api/v2', () => ({
  rfpApi: { upload: vi.fn(), analyze: vi.fn(), list: vi.fn() },
}))

vi.mock('../api/intelligence', () => ({
  intelligenceApi: { get: vi.fn(), saveDecisions: vi.fn() },
}))

const MANUAL_ANALYSIS: RequirementAnalysis = {
  source: 'manual',
  requirements: {
    project_name: 'Fleet Tracker',
    domain: 'logistics',
    project_type: 'web_app',
    description: 'A live fleet tracking dashboard with route optimization and invoicing for dispatchers.',
    core_features: ['live tracking', 'route optimization'],
    target_audience: '',
    timeline_constraint: 'normal',
    budget_range: '',
    technical_context: '',
    additional_notes: '',
  },
  domain: 'logistics',
  project_type: 'web_app',
  traceability: [
    { field: 'domain', value: 'logistics', source: 'user_input', confidence: 'explicit', note: '' },
    { field: 'budget_range', value: '', source: 'user_input', confidence: 'missing', note: '' },
    { field: 'target_audience', value: '', source: 'user_input', confidence: 'missing', note: '' },
  ],
  conflicts: [],
  missing_information: [
    { id: 'budget_range', field: 'budget_range', question: 'What budget range is the client working with?', reason: 'Budget tier determines pricing.', priority: 'high' },
    { id: 'target_audience', field: 'target_audience', question: 'Who is the primary target audience?', reason: 'Audience shapes UX.', priority: 'medium' },
  ],
  confidence_summary: { explicit: 1, inferred: 0, missing: 2, conflicting: 0, total: 3 },
  recommendations: ['2 field(s) were not stated and will be assumed unless you answer the questions below.'],
  normalized_context: {
    source: 'manual',
    client_input: 'fleet tracking for a delivery company',
    requirements: {
      project_name: 'Fleet Tracker',
      domain: 'logistics',
      project_type: 'web_app',
      description: 'A live fleet tracking dashboard.',
      core_features: ['live tracking', 'route optimization'],
      target_audience: '',
      budget_range: '',
    },
    domain: 'logistics',
    project_type: 'web_app',
    traceability: [],
    conflicts: [],
    missing_information: [],
    metadata: {},
  },
}

const RFP_ANALYSIS: RfpAnalysis = {
  source: 'rfp',
  rfp_id: 'rfp-1',
  project_id: 'proj-1',
  filename: 'rfp.pdf',
  requirements: {
    project_name: 'State Payment Gateway',
    domain: 'fintech',
    project_type: 'web_app',
    description: 'online payment portal',
    core_features: ['online payment portal'],
    budget_range: '',
    target_audience: '',
  },
  extraction: {
    title: 'State Payment Gateway',
    key_requirements: [
      { id: 'REQ-1', category: 'functional', description: 'online payment portal', mandatory: true },
    ],
    compliance_clauses: [],
    deadlines: [],
    submission_notes: [],
  },
  compliance_matrix: {
    rows: [
      { requirement_id: 'REQ-1', category: 'functional', description: 'online payment portal', mandatory: true, coverage: 'covered', gap: '' },
    ],
    summary: { total: 1, covered: 1, partial: 0, not_covered: 0, coverage_pct: 1 },
  },
  traceability: [
    { field: 'key_requirement:REQ-1', value: 'online payment portal', source: 'rfp', confidence: 'explicit', note: '' },
  ],
  conflicts: [],
  missing_information: [
    { id: 'budget_range', field: 'budget_range', question: 'What budget range is the client working with?', reason: 'Budget tier determines pricing.', priority: 'high' },
  ],
  confidence_summary: { explicit: 1, inferred: 0, missing: 1, conflicting: 0, total: 2 },
  recommendations: ['RFP coverage: 1/1 requirements covered (100%).'],
  normalized_context: {
    source: 'rfp',
    client_input: 'RFP: State Payment Gateway\nKey requirements:\n- online payment portal',
    requirements: {
      project_name: 'State Payment Gateway',
      domain: 'fintech',
      project_type: 'web_app',
      description: 'online payment portal',
      core_features: ['online payment portal'],
      budget_range: '',
      target_audience: '',
    },
    domain: 'fintech',
    project_type: 'web_app',
    project_id: 'proj-1',
    rfp_id: 'rfp-1',
    traceability: [],
    conflicts: [],
    missing_information: [],
    metadata: {},
  },
}

function makeIntelligence(readinessState: OpportunityIntelligence['readiness']['state']): OpportunityIntelligence {
  return {
    source: 'rfp',
    project_id: 'proj-1',
    rfp_id: 'rfp-1',
    filename: 'rfp.pdf',
    requirements_detail: [
      {
        id: 'REQ-1',
        title: 'Online payment portal',
        description: 'A secure online payment portal.',
        category: 'functional',
        priority: 'mandatory',
        mandatory: true,
        status: 'identified',
        confidence: 'high',
        confidence_basis: 'explicit',
        source: { source_type: 'rfp', label: 'rfp.pdf' },
        source_reference: 'Section 3.1',
        dependencies: [],
        evidence: 'Documented.',
        evidence_status: 'referenced',
        related_risks: [],
        notes: '',
      },
    ],
    compliance: [],
    compliance_summary: { total: 0, covered: 0, partial: 0, not_covered: 0 },
    evaluation_criteria: [],
    gaps: [
      {
        id: 'gap:budget_range',
        kind: 'required',
        field: 'budget_range',
        description: 'Budget range is missing.',
        priority: 'high',
        status: 'open',
      },
    ],
    conflicts: [],
    risks: [],
    constraints: [],
    deliverables: [],
    timeline: { milestones: [], delivery_dates: [], implementation_phases: [], evaluation_dates: [] },
    win_strategy: {
      win_themes: [],
      differentiators: [],
      evaluation_priorities: [],
      proof_points: [],
      past_win_evidence: [],
      risk_mitigation: [],
      client_priorities: [],
      competitive_positioning: [],
    },
    knowledge_context: { knowledge_base: [], case_studies: [], past_wins: [], retrieval_metadata: [] },
    score: { dimensions: [], overall: 0, label: '', is_heuristic: true, explanation: '' },
    readiness:
      readinessState === 'ready'
        ? { state: 'ready' as const, score: 90, reasons: ['All addressed.'] as string[], warnings: [] as string[], blocking: [] as string[] }
        : readinessState === 'ready_with_warnings'
          ? { state: 'ready_with_warnings' as const, score: 65, reasons: ['Most addressed.'] as string[], warnings: ['Budget range not confirmed.'] as string[], blocking: [] as string[] }
          : {
              state: 'blocked' as const,
              score: 40,
              reasons: [] as string[],
              warnings: [] as string[],
              blocking: ['Immediate budgets must be stated.'],
            },
    analysis_version: 1,
    user_decisions: {},
    source_references: [{ source_type: 'rfp', label: 'rfp.pdf' }],
  }
}

function renderPage(initialEntry = '/generate') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <Provider store={store}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/generate" element={<GenerateProposal />} />
            <Route path="/proposals/:id" element={<div>PROPOSAL PAGE</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </Provider>
  )
}

class MockEventSource {
  onerror: (() => void) | null = null
  addEventListener = vi.fn()
  removeEventListener = vi.fn()
  close = vi.fn()
  constructor() {
    setTimeout(() => this.onerror?.(), 0)
  }
}

beforeEach(() => {
  vi.mocked(proposalsApi.analyzeRequirements).mockReset()
  vi.mocked(proposalsApi.generate).mockReset()
  vi.mocked(proposalsApi.get).mockReset()
  vi.mocked(projectsApi.list).mockReset()
  vi.mocked(projectsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
  vi.mocked(rfpApi.upload).mockReset()
  vi.mocked(rfpApi.analyze).mockReset()
  vi.mocked(rfpApi.list).mockReset()
  vi.mocked(rfpApi.list).mockResolvedValue({ data: [] } as never)
  vi.mocked(intelligenceApi.saveDecisions).mockReset()
  ;(globalThis as Record<string, unknown>).EventSource = MockEventSource
})

describe('GenerateProposal manual path', () => {
  it('analyzes requirements, shows the review, and generates with normalized context', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.analyzeRequirements).mockResolvedValue({ data: MANUAL_ANALYSIS } as never)
    vi.mocked(proposalsApi.generate).mockResolvedValue({ data: { _id: 'prop-1', status: 'processing' } } as never)
    vi.mocked(proposalsApi.get).mockResolvedValue({ data: { status: 'draft' } } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /describe requirements manually/i }))

    const textarea = screen.getByPlaceholderText(/describe your project, goals/i)
    await user.type(textarea, 'Build a live fleet tracking dashboard for our delivery company.')
    await user.click(screen.getByRole('button', { name: /analyze requirements/i }))

    expect(await screen.findByText('Fleet Tracker')).toBeInTheDocument()
    expect(screen.getByText(/What budget range is the client working with/i)).toBeInTheDocument()

    const answerBoxes = screen.getAllByPlaceholderText('Type your answer...')
    await user.type(answerBoxes[0], 'mid')

    await user.click(screen.getByRole('button', { name: /continue to proposal preparation/i }))
    expect(screen.getByText('Proposal Preparation')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /generate proposal/i }))
    expect(await screen.findByText('PROPOSAL PAGE')).toBeInTheDocument()

    const payload = vi.mocked(proposalsApi.generate).mock.calls[0][0]
    expect(payload.normalized_context?.source).toBe('manual')
    expect(payload.normalized_context?.requirements.budget_range).toBe('mid')
    expect(payload.client_input).toContain('CLARIFICATIONS CONFIRMED BY CLIENT')
  })

  it('shows quick-select presets for thin prompts and splits selected modules cleanly', async () => {
    const user = userEvent.setup()
    const thinAnalysis: RequirementAnalysis = {
      ...MANUAL_ANALYSIS,
      requirements: {
        project_name: 'Restaurant Portal',
        domain: 'hospitality',
        project_type: 'web_app',
        description: 'Restaurant site.',
        core_features: [],
        target_audience: '',
        timeline_constraint: '',
        budget_range: '',
        project_scale: 'lean',
      },
      missing_information: [
        { id: 'budget_range', field: 'budget_range', question: 'What budget range is the client working with?', reason: 'Budget tier determines pricing.', priority: 'high' },
        { id: 'timeline_constraint', field: 'timeline_constraint', question: 'What is the expected delivery timeline?', reason: 'Delivery dates drive milestones.', priority: 'high' },
        { id: 'core_features', field: 'core_features', question: 'What are the 3-5 core features?', reason: 'Features scope modules.', priority: 'high' },
      ],
    }
    vi.mocked(proposalsApi.analyzeRequirements).mockResolvedValue({ data: thinAnalysis } as never)
    vi.mocked(proposalsApi.generate).mockResolvedValue({ data: { _id: 'prop-2', status: 'processing' } } as never)
    vi.mocked(proposalsApi.get).mockResolvedValue({ data: { status: 'draft' } } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /describe requirements manually/i }))
    await user.type(screen.getByPlaceholderText(/describe your project, goals/i), 'Food restaurant website')
    await user.click(screen.getByRole('button', { name: /analyze requirements/i }))

    expect(await screen.findByText('Restaurant Portal')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '₹1.5L – ₹3L (Lean)' }))
    await user.click(screen.getByRole('button', { name: '2 Months (8w)' }))
    await user.click(screen.getByRole('button', { name: '+ Menu Catalog' }))
    await user.click(screen.getByRole('button', { name: '+ Table Reservations' }))

    await user.click(screen.getByRole('button', { name: /continue to proposal preparation/i }))
    await user.click(screen.getByRole('button', { name: /generate proposal/i }))
    expect(await screen.findByText('PROPOSAL PAGE')).toBeInTheDocument()

    const payload = vi.mocked(proposalsApi.generate).mock.calls[0][0]
    expect(payload.normalized_context?.requirements.budget_range).toBe('3 lakhs INR')
    expect(payload.normalized_context?.requirements.timeline_constraint).toBe('2 months')
    expect(payload.normalized_context?.requirements.core_features).toEqual(['Menu Catalog', 'Table Reservations'])
  })

  it('displays extracted budget/timeline constraints and zero-question ready banner when complete', async () => {
    const user = userEvent.setup()
    const completeAnalysis: RequirementAnalysis = {
      ...MANUAL_ANALYSIS,
      requirements: {
        project_name: 'Cafe Website',
        domain: 'hospitality',
        project_type: 'web_app',
        description: 'Complete restaurant site with digital menu, online ordering, and table bookings.',
        core_features: ['Menu', 'Ordering', 'Table Booking'],
        budget_amount: 300000,
        budget_currency: 'INR',
        budget_range: 'low',
        target_duration_weeks: 8,
        timeline_constraint: 'urgent',
        project_scale: 'lean',
      },
      missing_information: [],
      conflicts: [],
    }
    vi.mocked(proposalsApi.analyzeRequirements).mockResolvedValue({ data: completeAnalysis } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /describe requirements manually/i }))
    await user.type(screen.getByPlaceholderText(/describe your project, goals/i), 'Food restaurant website with 3 lakhs budget and 2 months timeline')
    await user.click(screen.getByRole('button', { name: /analyze requirements/i }))

    expect(await screen.findByText('Cafe Website')).toBeInTheDocument()
    expect(screen.getByText('₹3,00,000 (low)')).toBeInTheDocument()
    expect(screen.getByText('8 weeks (urgent)')).toBeInTheDocument()
    expect(screen.getByText(/All critical inputs \(scope, budget, timeline\) are clear/i)).toBeInTheDocument()
  })
})

describe('GenerateProposal RFP path', () => {
  it('uploads an RFP, analyzes it, and shows compliance coverage', async () => {
    const user = userEvent.setup()
    vi.mocked(projectsApi.list).mockResolvedValue({
      data: { items: [{ _id: 'proj-1', name: 'Acme Portal' }], total: 1 },
    } as never)
    vi.mocked(rfpApi.upload).mockResolvedValue({
      data: { _id: 'rfp-1', project_id: 'proj-1', filename: 'rfp.pdf', status: 'extracted' },
    } as never)
    vi.mocked(rfpApi.analyze).mockResolvedValue({ data: RFP_ANALYSIS } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /generate from an rfp document/i }))

    const combobox = screen.getAllByRole('combobox')[0]
    fireEvent.change(combobox, { target: { value: 'proj-1' } })
    expect(await screen.findByText('Acme Portal')).toBeInTheDocument()

    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['rfp content'], 'rfp.pdf', { type: 'application/pdf' })
    await user.upload(fileInput, file)

    expect((await screen.findAllByText(/online payment portal/)).length).toBeGreaterThan(0)
    expect(screen.getByText(/Covered: 1/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /continue to proposal preparation/i }))
    expect(screen.getByText('Proposal Preparation')).toBeInTheDocument()
  })

  it('loads an existing RFP when a project with an RFP is selected', async () => {
    const user = userEvent.setup()
    vi.mocked(projectsApi.list).mockResolvedValue({
      data: { items: [{ _id: 'proj-2', name: 'Gov Portal' }], total: 1 },
    } as never)
    vi.mocked(rfpApi.list).mockResolvedValue({
      data: [
        { _id: 'rfp-existing', project_id: 'proj-2', filename: 'existing.pdf', status: 'extracted', created_at: '2025-01-01T00:00:00Z' },
      ],
    } as never)
    vi.mocked(rfpApi.analyze).mockResolvedValue({ data: RFP_ANALYSIS } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /generate from an rfp document/i }))

    const combobox = screen.getAllByRole('combobox')[0]
    fireEvent.change(combobox, { target: { value: 'proj-2' } })

    await waitFor(() => {
      expect(rfpApi.list).toHaveBeenCalledWith('proj-2')
    })

    await waitFor(() => {
      const btn = screen.getByRole('button', { name: /analyze rfp/i })
      expect(btn).not.toBeDisabled()
    })

    await user.click(screen.getByRole('button', { name: /analyze rfp/i }))

    expect((await screen.findAllByText(/online payment portal/)).length).toBeGreaterThan(0)
  })
})

describe('GenerateProposal intelligence review integration', () => {
  async function goToReview(user: ReturnType<typeof userEvent.setup>, state: 'ready' | 'blocked' | 'ready_with_warnings' = 'ready') {
    vi.mocked(projectsApi.list).mockResolvedValue({
      data: { items: [{ _id: 'proj-1', name: 'Acme Portal' }], total: 1 },
    } as never)
    vi.mocked(rfpApi.upload).mockResolvedValue({
      data: { _id: 'rfp-1', project_id: 'proj-1', filename: 'rfp.pdf', status: 'extracted' },
    } as never)
    vi.mocked(rfpApi.analyze).mockResolvedValue({
      data: {
        ...RFP_ANALYSIS,
        intelligence: makeIntelligence(state),
        normalized_context: { ...RFP_ANALYSIS.normalized_context, readiness: makeIntelligence(state).readiness },
      },
    } as never)

    renderPage()
    await user.click(screen.getByRole('button', { name: /generate from an rfp document/i }))
    const combobox = screen.getAllByRole('combobox')[0]
    fireEvent.change(combobox, { target: { value: 'proj-1' } })
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['rfp content'], 'rfp.pdf', { type: 'application/pdf' })
    await user.upload(fileInput, file)
    await screen.findByRole('region', { name: 'Opportunity Intelligence Review' })
  }

  it('replaces the legacy continue CTA with the intelligence review CTA and continues on ready', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.generate).mockResolvedValue({ data: { _id: 'prop-1', status: 'processing' } } as never)
    vi.mocked(proposalsApi.get).mockResolvedValue({ data: { status: 'draft' } } as never)

    await goToReview(user, 'ready')
    expect(screen.queryByRole('button', { name: /continue to proposal preparation/i })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /generate proposal/i }))
    expect(screen.getByText('Proposal Preparation')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /generate proposal/i }))
    expect(await screen.findByText('PROPOSAL PAGE')).toBeInTheDocument()

    const payload = vi.mocked(proposalsApi.generate).mock.calls[0][0]
    expect(payload.normalized_context?.readiness?.state).toBe('ready')
  })

  it('sends decisions via the intelligence API with the selected project id', async () => {
    const user = userEvent.setup()
    const updated = makeIntelligence('ready')
    vi.mocked(intelligenceApi.saveDecisions).mockResolvedValue({
      data: { intelligence: updated },
    } as never)

    await goToReview(user, 'ready')
    await user.click(screen.getByRole('tab', { name: 'Gaps' }))
    await user.click(screen.getByRole('button', { name: /mark as known/i }))

    await waitFor(() =>
      expect(intelligenceApi.saveDecisions).toHaveBeenCalledWith(
        'proj-1',
        expect.objectContaining({
          source: 'rfp',
          rfp_id: 'rfp-1',
          decisions: [{ decision_type: 'GAP_MARKED_KNOWN', target_id: 'gap:budget_range', value: {}, reason: '' }],
        })
      )
    )
  })

  it('disables the continue CTA when readiness is blocked', async () => {
    const user = userEvent.setup()
    await goToReview(user, 'blocked')
    const cta = screen.getByRole('button', { name: /resolve issues to continue/i })
    expect(cta).toBeDisabled()
  })

  it('allows generation when readiness is ready_with_warnings', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.generate).mockResolvedValue({ data: { _id: 'prop-1', status: 'processing' } } as never)
    vi.mocked(proposalsApi.get).mockResolvedValue({ data: { status: 'draft' } } as never)

    await goToReview(user, 'ready_with_warnings')
    const cta = screen.getByRole('button', { name: /generate proposal/i })
    expect(cta).toBeEnabled()

    await user.click(cta)
    expect(screen.getByText('Proposal Preparation')).toBeInTheDocument()
  })

  it('renders the full review UI when readiness is blocked (regression: error boundary crash)', async () => {
    const user = userEvent.setup()
    await goToReview(user, 'blocked')

    expect(screen.getByRole('region', { name: 'Opportunity Intelligence Review' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Overview' })).toBeInTheDocument()
    expect(screen.getByText('Intelligence Score')).toBeInTheDocument()
    expect(screen.getAllByText('BLOCKED').length).toBeGreaterThanOrEqual(1)
  })

  it('renders the 3-step stepper and prefills project_id when launched from ProjectHub', async () => {
    vi.mocked(projectsApi.list).mockResolvedValue({
      data: { items: [{ _id: 'proj-9', name: 'Enterprise ERP' }], total: 1 },
    } as never)

    renderPage('/generate?project_id=proj-9&source=rfp')

    expect(screen.getByRole('list', { name: 'Proposal generation steps' })).toBeInTheDocument()
    expect(screen.getByText('1. Source & Brief')).toBeInTheDocument()
    expect(screen.getByText('2. Gaps & Assumptions')).toBeInTheDocument()
    expect(screen.getByText('3. Generate & Stream')).toBeInTheDocument()

    expect(await screen.findByText('Enterprise ERP')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /back to project hub/i })).toBeInTheDocument()
    expect((screen.getAllByRole('combobox')[0] as HTMLSelectElement).value).toBe('proj-9')
  })
})

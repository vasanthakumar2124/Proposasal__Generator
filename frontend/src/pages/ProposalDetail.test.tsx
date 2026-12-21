import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Provider } from 'react-redux'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ProposalDetail from './ProposalDetail'
import { store } from '../store'
import { proposalsApi } from '../api/proposals'
import { proposalDocumentApi } from '../api/proposalDocument'
import { proposalLifecycleApi } from '../api/v2'

vi.mock('../api/proposals', () => ({
  proposalsApi: {
    get: vi.fn(),
    generate: vi.fn(),
  },
}))

vi.mock('../api/v2', () => ({
  proposalLifecycleApi: {
    changeStatus: vi.fn().mockResolvedValue({ data: { status: 'review' } }),
    setOutcome: vi.fn().mockResolvedValue({ data: { outcome: 'won' } }),
  },
}))

vi.mock('../api/proposalDocument', () => ({
  proposalDocumentApi: {
    getPreview: vi.fn().mockResolvedValue({ data: '<html><body><h1>Preview Doc</h1></body></html>' }),
    getDocument: vi.fn().mockResolvedValue({
      data: {
        _id: 'prop-draft-1',
        title: 'Food Website',
        version: 1,
        sections_typed: [
          {
            key: 'executive_summary',
            title: 'Executive Summary',
            section_type: 'rich_text',
            content: { business_overview: 'Ready' },
            visible: true,
            order: 0,
          },
        ],
        document: {},
      },
    }),
  },
}))

const mockExportProposal = vi.fn()

vi.mock('../hooks/useExportProposal', () => ({
  useExportProposal: () => ({
    exportProposal: mockExportProposal,
    exporting: null,
    exportError: null,
    setExportError: vi.fn(),
  }),
}))

const ERROR_PROPOSAL = {
  data: {
    _id: 'prop-error-1',
    title: 'Food Website',
    organization_id: 'org-1',
    project_id: 'proj-1',
    client_id: null,
    workspace_id: null,
    version: 1,
    status: 'error',
    sections: {},
    ai_generated: true,
    generation_metadata: {},
    error: 'All LLM providers failed',
    created_by: 'user-1',
    approved_by: null,
    outcome: 'pending',
    outcome_recorded_at: null,
    outcome_notes: null,
    created_at: '2026-08-27T10:00:00Z',
    updated_at: '2026-08-27T10:00:00Z',
    client_input: 'Build a food delivery website with real-time tracking.',
  },
}

const NEW_PROPOSAL_RESPONSE = {
  data: { _id: 'prop-new-1', status: 'processing' },
}

function renderPage(proposalId = 'prop-error-1') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <Provider store={store}>
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[`/proposals/${proposalId}`]}>
          <Routes>
            <Route path="/proposals/:id" element={<ProposalDetail />} />
            <Route path="/proposals" element={<div>PROPOSALS LIST</div>} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </Provider>,
  )
}

beforeEach(() => {
  vi.mocked(proposalsApi.get).mockReset()
  vi.mocked(proposalsApi.generate).mockReset()
  mockExportProposal.mockReset()
  vi.mocked(proposalsApi.get).mockResolvedValue(ERROR_PROPOSAL as never)
})

describe('ProposalDetail retry', () => {
  it('shows Generation Failed for error-status proposals', async () => {
    renderPage()
    expect(await screen.findByText('Generation Failed')).toBeInTheDocument()
    expect(screen.getByText('Try Again')).toBeInTheDocument()
  })

  it('clicking Try Again calls proposalsApi.generate with client_input', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.generate).mockResolvedValue(NEW_PROPOSAL_RESPONSE as never)
    renderPage()
    await screen.findByText('Generation Failed')
    await user.click(screen.getByText('Try Again'))
    await waitFor(() => {
      expect(proposalsApi.generate).toHaveBeenCalledOnce()
    })
    const callArgs = vi.mocked(proposalsApi.generate).mock.calls[0]
    expect(callArgs[0].client_input).toBe('Build a food delivery website with real-time tracking.')
    expect(callArgs[0].project_id).toBe('proj-1')
  })

  it('Try Again button is disabled while retrying', async () => {
    const user = userEvent.setup()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    let resolveGenerate: (v: any) => void
    vi.mocked(proposalsApi.generate).mockReturnValue(
      new Promise((resolve) => { resolveGenerate = resolve }),
    )
    renderPage()
    await screen.findByText('Generation Failed')
    await user.click(screen.getByText('Try Again'))
    await waitFor(() => {
      expect(screen.getByText('Generating...')).toBeInTheDocument()
    })
    expect(screen.getByText('Generating...').closest('button')).toBeDisabled()
    resolveGenerate!(NEW_PROPOSAL_RESPONSE)
  })

  it('shows toast on retry API failure', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.generate).mockRejectedValue(new Error('Network error'))
    renderPage()
    await screen.findByText('Generation Failed')
    await user.click(screen.getByText('Try Again'))
    await waitFor(() => {
      expect(screen.getByText('Network error')).toBeInTheDocument()
    })
  })

  it('does not call generate when client_input is missing', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: { ...ERROR_PROPOSAL.data, client_input: undefined },
    } as never)
    renderPage()
    await screen.findByText('Generation Failed')
    await user.click(screen.getByText('Try Again'))
    await waitFor(() => {
      expect(screen.getByText('Cannot retry: original input not available')).toBeInTheDocument()
    })
    expect(proposalsApi.generate).not.toHaveBeenCalled()
  })

  it('switches into inline Split-Pane Editor mode for completed proposals', async () => {
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: {
        ...ERROR_PROPOSAL.data,
        _id: 'prop-draft-1',
        status: 'draft',
        error: null,
        sections: { executive_summary: { business_overview: 'Ready' } },
      },
    } as never)

    renderPage('prop-draft-1')
    const splitBtn = await screen.findByRole('button', { name: /split-pane editor/i })
    await userEvent.setup().click(splitBtn)

    expect(await screen.findByRole('button', { name: /reader & collaboration/i })).toBeInTheDocument()
  })

  it('opens A4 Preview with Edit Proposal and PDF/DOCX download before exporting', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: {
        ...ERROR_PROPOSAL.data,
        _id: 'prop-draft-1',
        status: 'draft',
        error: null,
        sections: { executive_summary: { business_overview: 'Ready' } },
      },
    } as never)

    renderPage('prop-draft-1')
    await user.click(await screen.findByRole('button', { name: /a4 preview/i }))

    expect(await screen.findByText('Proposal Preview')).toBeInTheDocument()
    expect(proposalDocumentApi.getPreview).toHaveBeenCalledWith('prop-draft-1')

    await user.click(screen.getByRole('button', { name: /download pdf/i }))
    expect(mockExportProposal).toHaveBeenCalledWith('prop-draft-1', 'pdf', 'Food Website')

    await user.click(screen.getByRole('button', { name: /edit proposal/i }))
    expect(await screen.findByRole('button', { name: /reader & collaboration/i })).toBeInTheDocument()
  })

  it('opens section-focused Split-Pane Editor from section card Edit button', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: {
        ...ERROR_PROPOSAL.data,
        _id: 'prop-draft-1',
        status: 'draft',
        error: null,
        sections: { executive_summary: { business_overview: 'Ready' } },
      },
    } as never)

    renderPage('prop-draft-1')
    await user.click(await screen.findByRole('button', { name: /edit executive summary/i }))
    expect(await screen.findByRole('button', { name: /reader & collaboration/i })).toBeInTheDocument()
  })

  it('keeps action toolbar grouped cleanly with Export dropdown and select controls', async () => {
    const user = userEvent.setup()
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: {
        ...ERROR_PROPOSAL.data,
        _id: 'prop-draft-1',
        status: 'draft',
        error: null,
        sections: { executive_summary: { business_overview: 'Ready' } },
      },
    } as never)

    renderPage('prop-draft-1')
    const outcomeSelect = await screen.findByLabelText('Proposal outcome')
    const statusSelect = screen.getByLabelText('Workflow status')

    await user.selectOptions(outcomeSelect, 'won')
    expect(proposalLifecycleApi.setOutcome).toHaveBeenCalledWith('prop-draft-1', 'won')

    await user.selectOptions(statusSelect, 'review')
    expect(proposalLifecycleApi.changeStatus).toHaveBeenCalledWith('prop-draft-1', 'review')

    await user.click(screen.getByRole('button', { name: /export/i }))
    expect(screen.getByRole('menuitem', { name: /pdf document/i })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /fullscreen edit/i })).toBeInTheDocument()

    await user.click(screen.getByRole('menuitem', { name: /word \(\.docx\)/i }))
    expect(mockExportProposal).toHaveBeenCalledWith('prop-draft-1', 'docx', 'Food Website')
  })

  it('renders structured tables and INR formatting instead of raw JSON dumps in reader view', async () => {
    vi.mocked(proposalsApi.get).mockResolvedValue({
      data: {
        ...ERROR_PROPOSAL.data,
        _id: 'prop-draft-1',
        status: 'draft',
        error: null,
        sections: {
          pricing: {
            currency: 'INR',
            one_time_cost: 3796000,
            platform_setup_cost: 2500000,
            monthly_cost: 169440,
            total_effort_hours: 640,
            effort_breakdown: {
              'Traffic Data Ingestion': { hours: 80, hourly_rate: 2025, cost: 162000 },
            },
          },
          timeline: {
            phases: [{ week_range: 'Weeks 1-3', scope: 'Discovery', modules_used: ['Ingestion'], output: 'Blueprint' }],
          },
          sla: {
            uptime_guarantee: '99.9%',
            service_credits: { 'below_99.9%': '10% monthly credit' },
          },
          team: [{ role: 'Project Manager', seniority: 'Senior', allocation: 'full_time' }],
        },
      },
    } as never)

    renderPage('prop-draft-1')

    expect((await screen.findAllByText('₹37,96,000')).length).toBeGreaterThanOrEqual(1)
    expect(screen.getByText('Platform Architecture, Core Licensing & Environments')).toBeInTheDocument()
    expect(screen.getByText('Weeks 1-3')).toBeInTheDocument()
    expect(screen.getByText('Below 99.9%')).toBeInTheDocument()
    expect(screen.getByText('Full-Time')).toBeInTheDocument()
    expect(screen.queryByText('below_99.9%')).not.toBeInTheDocument()
    expect(screen.queryByText('full_time')).not.toBeInTheDocument()
  })
})

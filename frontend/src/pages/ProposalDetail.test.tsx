import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Provider } from 'react-redux'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ProposalDetail from './ProposalDetail'
import { store } from '../store'
import { proposalsApi } from '../api/proposals'

vi.mock('../api/proposals', () => ({
  proposalsApi: {
    get: vi.fn(),
    generate: vi.fn(),
  },
}))

vi.mock('../hooks/useExportProposal', () => ({
  useExportProposal: () => ({
    exportProposal: vi.fn(),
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
})

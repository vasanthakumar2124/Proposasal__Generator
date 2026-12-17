import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ProposalHistory from '../pages/ProposalHistory'

vi.mock('../api/proposals', () => ({
  proposalsApi: {
    listWithParams: vi.fn(),
    delete: vi.fn(),
  },
}))

import { proposalsApi } from '../api/proposals'

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <ProposalHistory />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ProposalHistory UI deletion dialog', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(proposalsApi.listWithParams).mockResolvedValue({
      data: {
        items: [
          {
            _id: 'prop-1',
            title: 'City Traffic Proposal',
            status: 'draft',
            version: 1,
            created_at: '2026-12-17T00:00:00Z',
            outcome: 'pending',
          },
        ],
        total: 1,
      },
    } as never)
    vi.mocked(proposalsApi.delete).mockResolvedValue({
      data: { message: 'Proposal archived' },
    } as never)
  })

  it('opens an in-UI confirmation dialog instead of window.confirm and deletes on confirm', async () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockImplementation(() => true)
    const user = userEvent.setup()

    renderPage()

    const deleteTrigger = await screen.findByRole('button', { name: 'Delete City Traffic Proposal' })
    await user.click(deleteTrigger)

    expect(confirmSpy).not.toHaveBeenCalled()
    expect(await screen.findByText('Delete Proposal')).toBeInTheDocument()
    expect(screen.getByText(/Are you sure you want to delete/i)).toBeInTheDocument()

    // Cancel closes dialog without calling delete API
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    await waitFor(() => {
      expect(screen.queryByText('Delete Proposal')).not.toBeInTheDocument()
    })
    expect(proposalsApi.delete).not.toHaveBeenCalled()

    // Reopen and confirm delete
    await user.click(deleteTrigger)
    expect(await screen.findByText('Delete Proposal')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Delete' }))

    await waitFor(() => {
      expect(proposalsApi.delete).toHaveBeenCalledWith('prop-1')
    })

    confirmSpy.mockRestore()
  })
})

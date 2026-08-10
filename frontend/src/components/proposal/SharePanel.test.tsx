import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import SharePanel from './SharePanel'
import { proposalCollabApi, type ProposalShare } from '../../api/v2'

vi.mock('../../api/v2', () => ({
  proposalCollabApi: {
    listShares: vi.fn(),
    createShare: vi.fn(),
    revokeShare: vi.fn(),
  },
}))

const writeText = vi.fn().mockResolvedValue(undefined)

function renderPanel() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <SharePanel proposalId="prop-1" />
    </QueryClientProvider>
  )
}

function makeShare(overrides: Partial<ProposalShare> = {}): ProposalShare {
  return {
    _id: 's1',
    proposal_id: 'prop-1',
    created_by: 'u1',
    token: 'tok123',
    revoked: false,
    expires_at: new Date(Date.now() + 7 * 86400000).toISOString(),
    created_at: '2026-01-01T00:00:00Z',
    ...overrides,
  }
}

describe('SharePanel', () => {
  beforeEach(() => {
    vi.mocked(proposalCollabApi.listShares).mockReset()
    vi.mocked(proposalCollabApi.createShare).mockReset()
    vi.mocked(proposalCollabApi.revokeShare).mockReset()
    Object.assign(navigator, { clipboard: { writeText } })
    writeText.mockClear()
  })

  it('shows empty state when no links exist', async () => {
    vi.mocked(proposalCollabApi.listShares).mockResolvedValue({
      data: { proposal_id: 'prop-1', shares: [] },
    } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    expect(await screen.findByText('No share links created.')).toBeInTheDocument()
  })

  it('creates a link with the selected expiry', async () => {
    let shares: ProposalShare[] = []
    vi.mocked(proposalCollabApi.listShares).mockImplementation(async () => ({
      data: { proposal_id: 'prop-1', shares },
    }) as never)
    vi.mocked(proposalCollabApi.createShare).mockImplementation(async (_, days) => {
      const s = makeShare({ expires_at: new Date(Date.now() + days * 86400000).toISOString() })
      shares = [s, ...shares]
      return s as never
    })
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    await userEvent.selectOptions(screen.getByRole('combobox'), '14')
    await userEvent.click(screen.getByRole('button', { name: 'Create link' }))
    expect(proposalCollabApi.createShare).toHaveBeenCalledWith('prop-1', 14)
    expect(await screen.findByText(/tok123/)).toBeInTheDocument()
  })

  it('copies the full link to the clipboard', async () => {
    vi.mocked(proposalCollabApi.listShares).mockResolvedValue({
      data: { proposal_id: 'prop-1', shares: [makeShare()] },
    } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    await userEvent.click(await screen.findByRole('button', { name: /copy/i }))
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/shared/tok123`)
    expect(await screen.findByRole('button', { name: 'Copied' })).toBeInTheDocument()
  })

  it('revokes a link', async () => {
    const share = makeShare()
    vi.mocked(proposalCollabApi.listShares).mockResolvedValue({
      data: { proposal_id: 'prop-1', shares: [share] },
    } as never)
    vi.mocked(proposalCollabApi.revokeShare).mockResolvedValue({ ...share, revoked: true } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    await userEvent.click(await screen.findByRole('button', { name: /revoke/i }))
    await waitFor(() => expect(proposalCollabApi.revokeShare).toHaveBeenCalledWith('prop-1', 's1'))
  })

  it('marks expired links as expired and disables actions', async () => {
    vi.mocked(proposalCollabApi.listShares).mockResolvedValue({
      data: {
        proposal_id: 'prop-1',
        shares: [makeShare({ expires_at: new Date(Date.now() - 1000).toISOString() })],
      },
    } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    expect(await screen.findByText('Expired')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /copy/i })).toBeDisabled()
    expect(screen.getByRole('button', { name: /revoke/i })).toBeDisabled()
  })
})

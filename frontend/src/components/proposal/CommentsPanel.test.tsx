import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import CommentsPanel from './CommentsPanel'
import { proposalCollabApi, type ProposalComment } from '../../api/v2'

vi.mock('../../api/v2', () => ({
  proposalCollabApi: {
    listComments: vi.fn(),
    addComment: vi.fn(),
    resolveComment: vi.fn(),
  },
}))

function renderPanel() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <CommentsPanel proposalId="prop-1" />
    </QueryClientProvider>
  )
}

describe('CommentsPanel', () => {
  beforeEach(() => {
    vi.mocked(proposalCollabApi.listComments).mockReset()
    vi.mocked(proposalCollabApi.addComment).mockReset()
    vi.mocked(proposalCollabApi.resolveComment).mockReset()
  })

  it('shows empty state when there are no comments', async () => {
    vi.mocked(proposalCollabApi.listComments).mockResolvedValue({
      data: { proposal_id: 'prop-1', comments: [] },
    } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    expect(await screen.findByText('No comments yet.')).toBeInTheDocument()
  })

  it('renders comments with section and resolution state', async () => {
    const comments: ProposalComment[] = [
      {
        _id: 'c1',
        proposal_id: 'prop-1',
        author_id: 'u1',
        text: 'Expand the security section',
        section: 'security',
        resolved: false,
        created_at: '2026-01-01T00:00:00Z',
      },
      {
        _id: 'c2',
        proposal_id: 'prop-1',
        author_id: 'u1',
        text: 'Fixed in v2',
        section: null,
        resolved: true,
        created_at: '2026-01-02T00:00:00Z',
      },
    ]
    vi.mocked(proposalCollabApi.listComments).mockResolvedValue({
      data: { proposal_id: 'prop-1', comments },
    } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    expect(await screen.findByText('Expand the security section')).toBeInTheDocument()
    expect(screen.getByText('in security')).toBeInTheDocument()
    expect(screen.getByText('Fixed in v2')).toBeInTheDocument()
    expect(screen.getAllByText('Open')).toHaveLength(1)
    expect(screen.getByText('Resolved')).toBeInTheDocument()
  })

  it('adds a comment and refetches the list', async () => {
    let comments: ProposalComment[] = []
    vi.mocked(proposalCollabApi.listComments).mockImplementation(async () => ({
      data: { proposal_id: 'prop-1', comments },
    }) as never)
    vi.mocked(proposalCollabApi.addComment).mockImplementation(async (_, text, section) => {
      comments = [
        { _id: 'c9', proposal_id: 'prop-1', author_id: 'u1', text, section: section ?? null, resolved: false, created_at: '2026-01-03T00:00:00Z' },
        ...comments,
      ]
      return comments[0] as never
    })
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    await userEvent.type(screen.getByPlaceholderText('Leave a review comment...'), 'Review note')
    await userEvent.click(screen.getByRole('button', { name: 'Add' }))
    expect(proposalCollabApi.addComment).toHaveBeenCalledWith('prop-1', 'Review note', undefined)
    expect(await screen.findByText('Review note')).toBeInTheDocument()
  })

  it('resolves a comment via the resolve button', async () => {
    const comments: ProposalComment[] = [
      {
        _id: 'c1',
        proposal_id: 'prop-1',
        author_id: 'u1',
        text: 'Open item',
        section: null,
        resolved: false,
        created_at: '2026-01-01T00:00:00Z',
      },
    ]
    vi.mocked(proposalCollabApi.listComments).mockResolvedValue({
      data: { proposal_id: 'prop-1', comments },
    } as never)
    vi.mocked(proposalCollabApi.resolveComment).mockResolvedValue({ ...comments[0], resolved: true } as never)
    renderPanel()
    await userEvent.click(screen.getByRole('button', { name: /show/i }))
    await userEvent.click(await screen.findByRole('button', { name: /resolve/i }))
    await waitFor(() => expect(proposalCollabApi.resolveComment).toHaveBeenCalledWith('prop-1', 'c1'))
  })
})

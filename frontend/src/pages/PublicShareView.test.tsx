import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import PublicShareView from './PublicShareView'
import { publicShareApi, type PublicShareView as PublicShareViewType } from '../api/v2'

vi.mock('../api/v2', () => ({
  publicShareApi: {
    view: vi.fn(),
  },
}))

function makeShare(overrides: Partial<PublicShareViewType> = {}): PublicShareViewType {
  return {
    proposal_id: 'prop-1',
    title: 'Test Proposal',
    sections: {},
    status: 'draft',
    version: 1,
    ...overrides,
  }
}

function renderShareView(token = 'tok123') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/share/${token}`]}>
        <Routes>
          <Route path="/share/:token" element={<PublicShareView />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('PublicShareView', () => {
  beforeEach(() => {
    vi.mocked(publicShareApi.view).mockReset()
  })

  it('shows loading skeletons', () => {
    vi.mocked(publicShareApi.view).mockReturnValue(new Promise(() => {}))
    renderShareView()
    const skeletons = document.querySelectorAll('[class*="animate-pulse"]')
    expect(skeletons.length).toBeGreaterThanOrEqual(1)
  })

  it('shows error state on failure', async () => {
    vi.mocked(publicShareApi.view).mockRejectedValue(new Error('expired') as never)
    renderShareView()

    expect(await screen.findByText('Link unavailable')).toBeInTheDocument()
    expect(
      screen.getByText(/share link has expired/i),
    ).toBeInTheDocument()
  })

  it('shows error details on button click', async () => {
    vi.mocked(publicShareApi.view).mockRejectedValue(new Error('revoked') as never)
    renderShareView()

    await screen.findByText('Link unavailable')
    await userEvent.click(screen.getByRole('button', { name: /details/i }))
    expect(screen.getByText('revoked')).toBeInTheDocument()
  })

  it('renders rendered_html in iframe when available', async () => {
    const html = '<html><body><h1>Shared Proposal</h1></body></html>'
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ rendered_html: html }),
    } as never)
    renderShareView()

    const iframe = await waitFor(() => screen.getByTitle('Shared proposal'))
    expect(iframe).toHaveAttribute('srcDoc', html)
  })

  it('shows title and version in rendered_html mode', async () => {
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ title: 'My Proposal', version: 3, status: 'final', rendered_html: '<html/>' }),
    } as never)
    renderShareView()

    const iframe = await waitFor(() => screen.getByTitle('Shared proposal'))
    expect(iframe).toBeInTheDocument()
    expect(screen.getByText('My Proposal')).toBeInTheDocument()
    expect(screen.getByText(/v3/)).toBeInTheDocument()
  })

  it('shows shared read-only badge in rendered_html mode', async () => {
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ rendered_html: '<html/>' }),
    } as never)
    renderShareView()

    await waitFor(() => screen.getByTitle('Shared proposal'))
    expect(screen.getByText('Shared read-only')).toBeInTheDocument()
  })

  it('falls back to title-only view when no rendered_html', async () => {
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ rendered_html: undefined }),
    } as never)
    renderShareView()

    expect(await screen.findByText('Test Proposal')).toBeInTheDocument()
    expect(screen.getByText('Shared read-only')).toBeInTheDocument()
    expect(screen.queryByTitle('Shared proposal')).not.toBeInTheDocument()
  })

  it('renders iframe with sandbox attribute', async () => {
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ rendered_html: '<html/>' }),
    } as never)
    renderShareView()

    const iframe = await waitFor(() => screen.getByTitle('Shared proposal'))
    expect(iframe).toHaveAttribute('sandbox', 'allow-same-origin')
  })

  it('shows read-only footer in non-rendered mode', async () => {
    vi.mocked(publicShareApi.view).mockResolvedValue({
      data: makeShare({ rendered_html: undefined }),
    } as never)
    renderShareView()

    expect(
      await screen.findByText(/Shared via Proposal Generator/),
    ).toBeInTheDocument()
  })
})

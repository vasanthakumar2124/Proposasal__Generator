import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes, useSearchParams } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { Topbar } from './Topbar'
import { activityApi } from '../../api/activity'

vi.mock('../../api/activity', () => ({
  activityApi: { list: vi.fn() },
}))

vi.mock('../../store/hooks', () => ({
  useAppDispatch: () => vi.fn(),
  useAppSelector: () => ({ user: { name: 'Test User' } }),
}))

vi.mock('../../providers/ThemeProvider', () => ({
  useTheme: () => ({ theme: 'light', setTheme: vi.fn() }),
}))

function HistoryProbe() {
  const [params] = useSearchParams()
  return (
    <div>
      <span>HistoryPage</span>
      <span data-testid="q">{params.get('q') || ''}</span>
    </div>
  )
}

function SettingsProbe() {
  const [params] = useSearchParams()
  return (
    <div>
      <span>SettingsPage</span>
      <span data-testid="tab">{params.get('tab') || ''}</span>
    </div>
  )
}

function renderTopbar() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<Topbar />} />
          <Route path="/history" element={<HistoryProbe />} />
          <Route path="/settings" element={<SettingsProbe />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Topbar', () => {
  beforeEach(() => {
    vi.mocked(activityApi.list).mockReset()
  })

  it('shows recent activity events in the bell dropdown', async () => {
    vi.mocked(activityApi.list).mockResolvedValue({
      data: {
        items: [
          { _id: 'e1', event_type: 'proposal.created', payload: { title: 'Security Proposal' }, occurred_at: '2026-01-01T00:00:00Z' },
          { _id: 'e2', event_type: 'user.registered', payload: { name: 'Jane' }, occurred_at: '2026-01-02T00:00:00Z' },
        ],
        total: 2,
      },
    } as never)
    renderTopbar()
    await userEvent.click(screen.getByRole('button', { name: /notifications/i }))
    expect(await screen.findByText('Security Proposal')).toBeInTheDocument()
    expect(screen.getByText('Jane')).toBeInTheDocument()
    expect(screen.getByText('2 recent')).toBeInTheDocument()
    expect(activityApi.list).toHaveBeenCalledWith({ limit: 5 })
  })

  it('shows empty state when there is no activity', async () => {
    vi.mocked(activityApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderTopbar()
    await userEvent.click(screen.getByRole('button', { name: /notifications/i }))
    expect(await screen.findByText('No recent activity')).toBeInTheDocument()
  })

  it('navigates to history with the search query on submit', async () => {
    renderTopbar()
    await userEvent.type(screen.getByPlaceholderText('Search proposals...'), 'rfp-2026')
    await userEvent.keyboard('{Enter}')
    expect(await screen.findByText('HistoryPage')).toBeInTheDocument()
    expect(screen.getByTestId('q')).toHaveTextContent('rfp-2026')
  })

  it('has a working theme toggle button', async () => {
    renderTopbar()
    await waitFor(() => expect(screen.getByRole('button', { name: /toggle theme/i })).toBeInTheDocument())
  })

  it('navigates to /settings?tab=activity when clicking View all activity', async () => {
    vi.mocked(activityApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderTopbar()
    await userEvent.click(screen.getByRole('button', { name: /notifications/i }))
    await userEvent.click(await screen.findByRole('button', { name: /view all activity/i }))
    expect(await screen.findByText('SettingsPage')).toBeInTheDocument()
    expect(screen.getByTestId('tab')).toHaveTextContent('activity')
  })

  it('opens the command palette via the command button and filters commands', async () => {
    renderTopbar()
    await userEvent.click(screen.getByRole('button', { name: /open command bar/i }))
    const paletteInput = await screen.findByPlaceholderText('Type a command or search proposals...')
    expect(paletteInput).toBeInTheDocument()
    await userEvent.type(paletteInput, 'Analytics')
    expect(screen.getByText('Detailed Win Analytics')).toBeInTheDocument()
  })
})

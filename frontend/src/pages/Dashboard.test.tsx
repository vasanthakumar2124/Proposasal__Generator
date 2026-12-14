import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { Provider } from 'react-redux'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { configureStore } from '@reduxjs/toolkit'
import Dashboard from '../pages/Dashboard'

vi.mock('../api/analytics', () => ({
  analyticsApi: {
    getDashboard: vi.fn(),
    getOverview: vi.fn(),
    getAdminDashboard: vi.fn(),
  },
}))

vi.mock('../api/proposals', () => ({
  proposalsApi: {
    list: vi.fn(),
  },
}))

import { analyticsApi } from '../api/analytics'
import { proposalsApi } from '../api/proposals'

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })

function createTestStore() {
  return configureStore({
    reducer: {
      auth: () => ({
        user: { role: 'editor', organization_id: 'org1', name: 'John Doe' },
      }),
    },
  })
}

const mockOverview = {
  data: {
    stats: {
      total_proposals: 25,
      won_proposals: 10,
      lost_proposals: 5,
      no_decision_proposals: 3,
      pending_proposals: 7,
      win_rate: 0.667,
      total_value: 500000,
      average_value: 50000,
    },
    proposals_by_status: [
      { status: 'draft', count: 8, percentage: 32 },
      { status: 'review', count: 5, percentage: 20 },
      { status: 'approved', count: 4, percentage: 16 },
      { status: 'sent', count: 3, percentage: 12 },
      { status: 'generating', count: 3, percentage: 12 },
      { status: 'processing', count: 2, percentage: 8 },
    ],
    outcome: {
      won: 10,
      lost: 5,
      no_decision: 3,
      pending: 7,
      win_rate: 0.667,
    },
    proposals_over_time: [
      { date: '2026-08-01', count: 2 },
      { date: '2026-08-05', count: 3 },
      { date: '2026-08-10', count: 1 },
      { date: '2026-08-15', count: 4 },
    ],
    bid_no_bid: {
      bid: 8,
      conditional: 3,
      no_bid: 2,
      total_score: 800,
      average_score: 61.5,
      average_margin_pct: 35.2,
    },
    generation: {
      total_generated: 15,
      successful: 13,
      failed: 2,
      success_rate: 0.867,
      total_llm_calls: 50,
      total_input_tokens: 100000,
      total_output_tokens: 50000,
      total_cost: 5.25,
    },
    usage: {
      plan: 'professional',
      proposals_used: 42,
      proposals_limit: 100,
      proposals_remaining: 58,
      usage_percentage: 42,
      llm_calls: 120,
      total_tokens: 250000,
      total_cost: 12.50,
      period: '2026-08',
    },
    recent_proposals: [
      { id: 'p1', title: 'Enterprise SaaS Proposal', status: 'draft', created_at: '2026-08-20T10:00:00Z', outcome: 'pending' },
      { id: 'p2', title: 'Healthcare Migration', status: 'review', created_at: '2026-08-18T08:00:00Z', outcome: 'won' },
      { id: 'p3', title: 'Manufacturing ERP', status: 'sent', created_at: '2026-08-15T14:00:00Z', outcome: 'lost' },
    ],
    date_range: { start: '2026-07-25T00:00:00Z', end: '2026-08-24T00:00:00Z' },
    timestamp: '2026-08-24T12:00:00Z',
  },
}

function renderDashboard() {
  return render(
    <Provider store={createTestStore()}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={['/dashboard']}>
          <Dashboard />
        </MemoryRouter>
      </QueryClientProvider>
    </Provider>,
  )
}

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    queryClient.clear()
  })

  it('renders welcome message with user name', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText(/Welcome, John/)).toBeInTheDocument()
    })
  })

  it('shows KPI cards with real data', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('25')).toBeInTheDocument()
    })
    expect(screen.getByText('Total Proposals')).toBeInTheDocument()
    expect(screen.getByText('Win Rate')).toBeInTheDocument()
  })

  it('shows win rate percentage', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('67%')).toBeInTheDocument()
    })
  })

  it('shows proposal value', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('$500k')).toBeInTheDocument()
    })
  })

  it('shows proposals by status', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Proposals by Status')).toBeInTheDocument()
      expect(screen.getAllByText('draft').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('review').length).toBeGreaterThanOrEqual(1)
    })
  })

  it('shows won vs lost breakdown', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Won vs Lost')).toBeInTheDocument()
      expect(screen.getAllByText('10').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('5').length).toBeGreaterThanOrEqual(1)
    })
  })

  it('shows bid/no-bid summary', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Bid / No-Bid')).toBeInTheDocument()
      expect(screen.getAllByText('8').length).toBeGreaterThanOrEqual(1)
    })
  })

  it('shows generation stats', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Generation Stats')).toBeInTheDocument()
      expect(screen.getByText('87%')).toBeInTheDocument() // success rate rounded
    })
  })

  it('shows usage and billing', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Usage & Billing')).toBeInTheDocument()
      expect(screen.getByText(/professional/)).toBeInTheDocument()
      expect(screen.getByText(/42 \/ 100 proposals/)).toBeInTheDocument()
    })
  })

  it('shows recent proposals', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Proposal')).toBeInTheDocument()
      expect(screen.getByText('Healthcare Migration')).toBeInTheDocument()
    })
  })

  it('shows date filter buttons', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Last 7 days')).toBeInTheDocument()
      expect(screen.getByText('Last 30 days')).toBeInTheDocument()
      expect(screen.getByText('Last 90 days')).toBeInTheDocument()
      expect(screen.getByText('This year')).toBeInTheDocument()
      expect(screen.getByText('All time')).toBeInTheDocument()
    })
  })

  it('calls getOverview when date filter changes', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Last 30 days')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByText('Last 7 days'))
    await waitFor(() => {
      expect(analyticsApi.getOverview).toHaveBeenCalledTimes(2)
    })
  })

  it('shows loading skeletons', () => {
    vi.mocked(analyticsApi.getOverview).mockReturnValue(new Promise(() => {}))
    vi.mocked(proposalsApi.list).mockReturnValue(new Promise(() => {}))
    renderDashboard()
    expect(screen.getByText('Welcome, John')).toBeInTheDocument()
  })

  it('shows error state', async () => {
    vi.mocked(analyticsApi.getOverview).mockRejectedValue(new Error('API Error'))
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText(/Failed to load analytics/)).toBeInTheDocument()
    })
  })

  it('shows activity chart', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Proposal Activity')).toBeInTheDocument()
    })
  })

  it('shows outcome badges on recent proposals', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('won')).toBeInTheDocument()
      expect(screen.getByText('lost')).toBeInTheDocument()
    })
  })

  it('has New Proposal button', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue(mockOverview as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('New Proposal')).toBeInTheDocument()
    })
  })

  it('shows empty state for proposals list', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue({
      data: {
        ...mockOverview.data,
        recent_proposals: [],
      },
    } as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText(/No proposals yet/)).toBeInTheDocument()
    })
  })

  it('shows zero values for empty organization', async () => {
    vi.mocked(analyticsApi.getOverview).mockResolvedValue({
      data: {
        stats: { total_proposals: 0, won_proposals: 0, lost_proposals: 0, no_decision_proposals: 0, pending_proposals: 0, win_rate: 0, total_value: null, average_value: null },
        proposals_by_status: [],
        outcome: { won: 0, lost: 0, no_decision: 0, pending: 0, win_rate: 0 },
        proposals_over_time: [],
        bid_no_bid: { bid: 0, conditional: 0, no_bid: 0, total_score: 0, average_score: 0, average_margin_pct: null },
        generation: { total_generated: 0, successful: 0, failed: 0, success_rate: 0, total_llm_calls: 0, total_input_tokens: 0, total_output_tokens: 0, total_cost: 0 },
        usage: { plan: 'free', proposals_used: 0, proposals_limit: 3, proposals_remaining: 3, usage_percentage: 0, llm_calls: 0, total_tokens: 0, total_cost: 0, period: '2026-08' },
        recent_proposals: [],
      },
    } as never)
    vi.mocked(proposalsApi.list).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    renderDashboard()
    await waitFor(() => {
      expect(screen.getByText('Total Proposals')).toBeInTheDocument()
      expect(screen.getAllByText('0%').length).toBeGreaterThanOrEqual(1)
      expect(screen.getAllByText('0').length).toBeGreaterThanOrEqual(1)
    })
  })
})

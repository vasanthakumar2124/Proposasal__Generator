import apiClient from './client'

export interface AnalyticsOverview {
  stats: {
    total_proposals: number
    won_proposals: number
    lost_proposals: number
    no_decision_proposals: number
    pending_proposals: number
    win_rate: number
    total_value: number | null
    average_value: number | null
  }
  proposals_by_status: Array<{ status: string; count: number; percentage: number }>
  outcome: {
    won: number
    lost: number
    no_decision: number
    pending: number
    win_rate: number
  }
  proposals_over_time: Array<{ date: string; count: number }>
  bid_no_bid: {
    bid: number
    conditional: number
    no_bid: number
    total_score: number
    average_score: number
    average_margin_pct: number | null
  }
  generation: {
    total_generated: number
    successful: number
    failed: number
    success_rate: number
    total_llm_calls: number
    total_input_tokens: number
    total_output_tokens: number
    total_cost: number
  }
  usage: {
    plan: string
    proposals_used: number
    proposals_limit: number
    proposals_remaining: number
    usage_percentage: number
    llm_calls: number
    total_tokens: number
    total_cost: number
    period: string
  }
  recent_proposals: Array<{
    id: string
    title: string
    status: string
    created_at: string | null
    outcome: string | null
  }>
  date_range: { start: string | null; end: string | null } | null
  timestamp: string
}

export const analyticsApi = {
  getDashboard: () => apiClient.get('/analytics/dashboard'),

  getOverview: (params?: { from?: string; to?: string }) =>
    apiClient.get<AnalyticsOverview>('/analytics/overview', { params }),

  getAdminDashboard: () => apiClient.get('/analytics/admin/dashboard'),
}

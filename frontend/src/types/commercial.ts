/** Commercial intelligence & bid/no-bid analysis types (mirror backend app/schemas/commercial.py). */

export type RevenueBand =
  | 'under_25k'
  | '25k_50k'
  | '50k_100k'
  | '100k_250k'
  | '250k_500k'
  | '500k_1m'
  | '1m_plus'

export type ComplexityLevel = 'low' | 'medium' | 'high' | 'very_high'
export type ConfidenceLevel = 'high' | 'medium' | 'low'
export type RevenueStatus = 'known' | 'estimated' | 'unknown'
export type MarginStatus = 'exact' | 'estimated' | 'not_available'
export type BidRecommendation = 'bid' | 'conditional' | 'no_bid'

export interface CommercialUserInput {
  modules: string[]
  features: string[]
  complexity?: ComplexityLevel | null
  revenue?: number | null
  revenue_band?: RevenueBand | null
  effort_hours?: number | null
  team_size?: number | null
  timeline_days?: number | null
  extra_costs: number
  contingency_pct: number
  strategic_fit?: number | null
}

export interface CommercialConfig {
  weights: Record<string, number>
  margin_floor_pct: number
  bid_threshold: number
  no_bid_threshold: number
  version: number
}

export interface CostEstimate {
  currency: string
  one_time_cost: number
  monthly_cost: number
  extra_costs: number
  contingency_pct: number
  contingency_cost: number
  total_cost: number
  total_effort_hours: number
  effort_breakdown: Record<string, { hours: number; hourly_rate: number; cost: number; type: string }>
  tier: string
  tier_label: string
  basis: 'user_provided' | 'derived'
}

export interface RevenueEstimate {
  status: RevenueStatus
  amount?: number | null
  band?: string | null
  band_label: string
  lower_bound?: number | null
  source: string
  currency: string
}

export interface MarginEstimate {
  status: MarginStatus
  percentage?: number | null
  gross_profit?: number | null
  below_floor: boolean
  floor_pct: number
  reason: string
}

export interface CommercialConfidence {
  cost_level: ConfidenceLevel
  cost_basis: string
  revenue_level: ConfidenceLevel
  overall_level: ConfidenceLevel
}

export interface BidDimension {
  key: string
  name: string
  weight: number
  score: number
  max: number
  explanation: string
  source: string
}

export interface BidDecision {
  recommendation: BidRecommendation
  overall_score: number
  dimensions: BidDimension[]
  reasons: string[]
  conditions: string[]
  blockers: string[]
  is_estimate: boolean
}

export interface CommercialSnapshot {
  analysis_version: number
  config_version: number
  engine_version: string
  pricing_version: string
  input_signature: string
  computed_at: string
}

export interface CommercialInputsSummary {
  requirements_count: number
  complexity: string
  complexity_source: string
  cost_basis: string
  modules_count: number
  features_count: number
  has_revenue: boolean
  has_effort: boolean
  has_team: boolean
  has_timeline: boolean
  has_strategic_fit: boolean
  input_provided_count: number
}

export interface CommercialAnalysis {
  is_estimate: boolean
  version: number
  config: CommercialConfig
  inputs: CommercialInputsSummary
  cost: CostEstimate
  revenue: RevenueEstimate
  margin: MarginEstimate
  confidence: CommercialConfidence
  bid: BidDecision
  snapshot: CommercialSnapshot
  gaps: string[]
}

export interface CommercialReviewResponse {
  analysis: CommercialAnalysis
  user_input: CommercialUserInput
  saved: boolean
  stored_at: string
}

export interface CommercialUpdateRequest {
  user_input: Partial<CommercialUserInput>
  rfp_id?: string | null
  client_input?: string | null
}
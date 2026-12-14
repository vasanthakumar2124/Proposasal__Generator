import type { ComplianceMatrix } from './project'
import type {
  ConstraintIntelligence,
  DeliverableIntelligence,
  EvaluationCriterion,
  GenerationReadiness,
  InformationGap,
  IntelligenceScore,
  KnowledgeContext,
  OpportunityIntelligence,
  RequirementIntelligence,
  RiskIntelligence,
  SourceReference,
  TimelineIntelligence,
  WinStrategy,
} from './intelligence'

export type SourceType = 'user_input' | 'rfp' | 'knowledge_base' | 'past_proposal' | 'ai_inference'
export type ConfidenceLevel = 'explicit' | 'inferred' | 'missing' | 'conflicting'
export type ConflictSeverity = 'high' | 'medium' | 'low'
export type QuestionPriority = 'high' | 'medium' | 'low'

export interface RequirementTrace {
  field: string
  value?: unknown
  source: SourceType
  confidence: ConfidenceLevel
  note: string
}

export interface RequirementConflict {
  conflict_type: string
  source_a: string
  source_b: string
  description: string
  severity: ConflictSeverity
  resolution_status: 'unresolved' | 'resolved'
}

export interface MissingInfoQuestion {
  id: string
  field: string
  question: string
  reason: string
  priority: QuestionPriority
}

export interface ConfidenceSummary {
  explicit: number
  inferred: number
  missing: number
  conflicting: number
  total: number
}

export interface NormalizedGenerationContext {
  source: 'manual' | 'rfp'
  client_input: string
  requirements: Record<string, unknown>
  domain?: string | null
  project_type?: string | null
  project_id?: string | null
  rfp_id?: string | null
  client_id?: string | null
  traceability: RequirementTrace[]
  conflicts: RequirementConflict[]
  missing_information: MissingInfoQuestion[]
  metadata: Record<string, unknown>
  requirements_detail?: RequirementIntelligence[]
  gaps?: InformationGap[]
  risks?: RiskIntelligence[]
  evaluation_criteria?: EvaluationCriterion[]
  constraints?: ConstraintIntelligence[]
  deliverables?: DeliverableIntelligence[]
  timeline?: TimelineIntelligence
  win_strategy?: WinStrategy
  knowledge_context?: KnowledgeContext
  intelligence_score?: IntelligenceScore
  readiness?: GenerationReadiness
  analysis_version?: number
  source_references?: SourceReference[]
  updated_at?: string | null
}

export interface RequirementAnalysis {
  source: 'manual'
  requirements: Record<string, unknown>
  domain: string | null
  project_type: string | null
  traceability: RequirementTrace[]
  conflicts: RequirementConflict[]
  missing_information: MissingInfoQuestion[]
  confidence_summary: ConfidenceSummary
  recommendations: string[]
  normalized_context: NormalizedGenerationContext
  intelligence?: OpportunityIntelligence | null
}

export interface RfpAnalysis {
  source: 'rfp'
  rfp_id: string
  project_id: string
  filename: string
  requirements: Record<string, unknown>
  extraction: Record<string, unknown>
  compliance_matrix: ComplianceMatrix
  traceability: RequirementTrace[]
  conflicts: RequirementConflict[]
  missing_information: MissingInfoQuestion[]
  confidence_summary: ConfidenceSummary
  recommendations: string[]
  normalized_context: NormalizedGenerationContext
  intelligence?: OpportunityIntelligence | null
}

export type GenerationAnalysis = RequirementAnalysis | RfpAnalysis

export interface GenerateProposalInput {
  client_input: string
  domain?: string
  project_type?: string
  project_id?: string
  client_id?: string
  template_id?: string
  normalized_context?: NormalizedGenerationContext
}

import type { MissingInfoQuestion } from './generation'

/** Where a piece of intelligence came from (never invented by the engine). */
export type IntelligenceSource = 'rfp' | 'user_input' | 'ai_inference' | 'knowledge_base' | 'past_proposal'

export type IntelligenceConfidence = 'high' | 'medium' | 'low'
export type ConfidenceBasis = 'explicit' | 'inferred' | 'uncertain'
export type RequirementPriority = 'mandatory' | 'high' | 'medium' | 'low'
export type Severity = 'high' | 'medium' | 'low'

export type RequirementStatus =
  | 'identified'
  | 'covered'
  | 'partially_covered'
  | 'not_covered'
  | 'needs_clarification'
  | 'conflict'

export type Coverage = 'covered' | 'partial' | 'not_covered'

export type GapKind = 'required' | 'nice_to_have'
export type GapStatus = 'open' | 'answered' | 'known' | 'dismissed'
export type ConflictResolutionStatus = 'open' | 'resolved' | 'accepted' | 'rejected' | 'unresolved'

export interface SourceReference {
  source_type: IntelligenceSource
  source_document_id?: string | null
  page?: number | null
  section?: string | null
  reference?: string | null
  label: string
}

export interface DuplicateHint {
  requirement_id: string
  similarity: number
  reason: string
  sources: string[]
}

export interface RequirementIntelligence {
  id: string
  title: string
  description: string
  category: string
  priority: RequirementPriority
  mandatory: boolean
  status: RequirementStatus
  confidence: IntelligenceConfidence
  confidence_basis: ConfidenceBasis
  source: SourceReference
  source_reference: string
  dependencies: string[]
  evidence: string
  evidence_status: 'pending' | 'referenced'
  proposal_section?: string | null
  related_risks: string[]
  possible_duplicate?: DuplicateHint | null
  notes: string
}

export interface ComplianceIntelligence {
  requirement_id: string
  requirement: string
  proposal_response: string
  coverage: Coverage
  evidence: string
  gap: string
  risk: string
  status: RequirementStatus
  proposal_section?: string | null
  proposal_content_reference?: string | null
}

export interface InformationGap {
  id: string
  kind: GapKind
  field: string
  description: string
  priority: Severity
  status: GapStatus
  related_requirement?: string | null
}

export interface EvaluationCriterion {
  criterion: string
  weight?: string | null
  description: string
  evidence_required: string[]
  proposal_implication: string
}

export interface RequirementConflict {
  conflict_type: string
  source_a: string
  source_b: string
  description: string
  severity: Severity
  requirement_a?: string | null
  requirement_b?: string | null
  resolution_status: ConflictResolutionStatus
}

export interface RiskIntelligence {
  id: string
  title: string
  description: string
  category: string
  severity: Severity
  probability: Severity | 'unknown'
  impact?: string | null
  mitigation: string
  source: SourceReference
}

export interface ConstraintIntelligence {
  id: string
  type: string
  description: string
  source: SourceReference
}

export interface DeliverableIntelligence {
  id: string
  deliverable: string
  description: string
  deadline?: string | null
  dependencies: string[]
  acceptance_criteria: string[]
  source: SourceReference
}

export interface TimelineIntelligence {
  rfp_deadline?: string | null
  project_start?: string | null
  milestones: string[]
  delivery_dates: string[]
  implementation_phases: string[]
  evaluation_dates: string[]
}

export interface WinTheme {
  theme: string
  description: string
  supporting_evidence: SourceReference[]
}

export interface PastWinEvidence {
  id: string
  title: string
  relevance: string
  source: SourceReference
}

export interface WinStrategy {
  win_themes: WinTheme[]
  differentiators: string[]
  evaluation_priorities: string[]
  proof_points: string[]
  past_win_evidence: PastWinEvidence[]
  risk_mitigation: string[]
  client_priorities: string[]
  competitive_positioning: string[]
}

export interface ScoreDimension {
  name: string
  score: number
  max: number
  label: string
}

export interface IntelligenceScore {
  dimensions: ScoreDimension[]
  overall: number
  label: string
  is_heuristic: boolean
  explanation: string
}

export interface GenerationReadiness {
  state: 'ready' | 'ready_with_warnings' | 'blocked'
  score: number
  reasons: string[]
  warnings: string[]
  blocking: string[]
}

export interface KnowledgeContext {
  knowledge_base: string[]
  case_studies: Record<string, unknown>[]
  past_wins: Record<string, unknown>[]
  retrieval_metadata: Record<string, unknown>[]
}

export interface OpportunityIntelligence {
  source: 'manual' | 'rfp'
  project_id?: string | null
  rfp_id?: string | null
  filename: string
  requirements_detail: RequirementIntelligence[]
  compliance: ComplianceIntelligence[]
  compliance_summary: Record<string, unknown>
  evaluation_criteria: EvaluationCriterion[]
  gaps: InformationGap[]
  conflicts: RequirementConflict[]
  risks: RiskIntelligence[]
  constraints: ConstraintIntelligence[]
  deliverables: DeliverableIntelligence[]
  timeline: TimelineIntelligence
  win_strategy: WinStrategy
  knowledge_context: KnowledgeContext
  score: IntelligenceScore
  readiness: GenerationReadiness
  analysis_version: number
  user_decisions: Record<string, unknown>
  updated_at?: string | null
  source_references: SourceReference[]
}

export type IntelligenceDecisionType =
  | 'GAP_DISMISSED'
  | 'GAP_MARKED_KNOWN'
  | 'GAP_ANSWERED'
  | 'CONFLICT_RESOLVED'
  | 'CONFLICT_ACCEPTED'
  | 'CONFLICT_REJECTED'

export interface IntelligenceDecisionCreate {
  decision_type: IntelligenceDecisionType
  target_id: string
  value: Record<string, unknown>
  reason: string
}

export interface IntelligenceDecisionRecord {
  id: string
  organization_id: string
  project_id: string
  rfp_id?: string | null
  user_id: string
  source: 'rfp' | 'manual'
  decision_type: IntelligenceDecisionType
  target_id: string
  value: Record<string, unknown>
  reason: string
  created_by: string
  created_at: string
  updated_by: string
  updated_at: string
}

export interface IntelligenceReviewResponse {
  intelligence: OpportunityIntelligence
  decisions: IntelligenceDecisionRecord[]
  questions: MissingInfoQuestion[]
  readiness_before: GenerationReadiness
  readiness_after: GenerationReadiness
}

export interface SaveDecisionsRequest {
  source: 'rfp' | 'manual'
  rfp_id?: string | null
  client_input?: string | null
  decisions: IntelligenceDecisionCreate[]
}

/** Stable identity used by the backend as the decision target for a conflict. */
export function conflictIdentity(conflict: RequirementConflict): string {
  return `${conflict.conflict_type}:${conflict.requirement_a ?? ''}:${conflict.requirement_b ?? ''}`
}
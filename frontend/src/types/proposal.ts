export interface Proposal {
  _id: string
  organization_id: string
  project_id: string | null
  client_id: string | null
  workspace_id: string | null
  version: number
  status: 'draft' | 'processing' | 'generating' | 'review' | 'approved' | 'rejected' | 'sent' | 'error'
  title: string
  sections: Record<string, unknown>
  ai_generated: boolean
  generation_metadata: Record<string, unknown>
  created_by: string
  approved_by: string | null
  outcome: 'pending' | 'won' | 'lost' | 'no_decision'
  outcome_recorded_at: string | null
  outcome_notes: string | null
  created_at: string
  updated_at: string
  client_input?: string
  error?: string | null
  domain?: string | null
  project_type?: string | null
}

export interface ProposalCreateRequest {
  title: string
  project_id?: string | null
  client_id?: string | null
  workspace_id?: string | null
}

export interface ProposalUpdateRequest {
  title?: string
  status?: string
}

export interface GenerationStartedResponse {
  _id: string
  status: string
  title: string
  error: string | null
  proposal_id: string
  client_input: string
  project_id: string | null
  client_id: string | null
  organization_id: string
  created_by: string
  version: number
  ai_generated: boolean
  generation_metadata: Record<string, unknown>
  created_at: string
  updated_at: string
}

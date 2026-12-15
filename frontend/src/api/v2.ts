import { createApiClient } from './client'
import type { Project, ProjectHub, ProjectHubUpdate, RfpDocument } from '../types/project'
import type { NormalizedGenerationContext, RfpAnalysis } from '../types/generation'

const v2Client = createApiClient('/api/v2')

export interface GenerateForProjectInput {
  client_input: string
  domain?: string
  project_type?: string
  normalized_context?: NormalizedGenerationContext
}

export const projectHubApi = {
  getHub: (projectId: string) => v2Client.get<ProjectHub>(`/projects/${projectId}/hub`),
  updateFields: (projectId: string, data: ProjectHubUpdate) =>
    v2Client.patch<Project>(`/projects/${projectId}`, data),
  generate: (projectId: string, data: GenerateForProjectInput, idempotencyKey: string) =>
    v2Client.post<{ _id: string; status: string }>(`/projects/${projectId}/generate`, data, {
      headers: { 'Idempotency-Key': idempotencyKey },
    }),
}

export const rfpApi = {
  upload: (projectId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return v2Client.post<RfpDocument>(`/projects/${projectId}/rfp`, form, {
      headers: { 'Content-Type': undefined },
    })
  },
  getLatest: (projectId: string) => v2Client.get<RfpDocument>(`/projects/${projectId}/rfp`),
  list: (projectId: string) => v2Client.get<RfpDocument[]>(`/projects/${projectId}/rfps`),
  listOrg: (limit?: number) => v2Client.get<RfpDocument[]>('/rfps', { params: limit ? { limit } : undefined }),
  analyze: (projectId: string, rfpId?: string) =>
    v2Client.post<RfpAnalysis>(`/projects/${projectId}/analyze-rfp`, { rfp_id: rfpId }),
  delete: (projectId: string, rfpId: string) =>
    v2Client.delete<{ deleted: boolean }>(`/projects/${projectId}/rfps/${rfpId}`),
}

export interface ProposalVersion {
  _id: string
  proposal_id: string
  version: number
  author_id: string
  title: string
  sections_snapshot: Record<string, unknown>
  status: string
  note: string | null
  parent_version: number | null
  created_at: string
}

export interface VersionDiff {
  proposal_id: string
  from_version: number
  to_version: number
  changes: Record<string, { from: unknown; to: unknown }>
}

export const proposalLifecycleApi = {
  changeStatus: (proposalId: string, target: string) =>
    v2Client.post<{ _id: string; status: string }>(`/proposals/${proposalId}/status`, { target }),
  listVersions: (proposalId: string) =>
    v2Client.get<{ proposal_id: string; versions: ProposalVersion[] }>(`/proposals/${proposalId}/versions`),
  diffVersions: (proposalId: string, fromVersion: string, toVersion: string) =>
    v2Client.get<VersionDiff>(`/proposals/${proposalId}/versions/diff`, {
      params: { from_version: fromVersion, to_version: toVersion },
    }),
  restoreVersion: (proposalId: string, versionId: string) =>
    v2Client.post<ProposalVersion>(`/proposals/${proposalId}/versions/${versionId}/restore`),
  setOutcome: (proposalId: string, outcome: string, notes?: string) =>
    v2Client.post<{ _id: string; outcome: string }>(`/proposals/${proposalId}/outcome`, { outcome, notes }),
}

export interface ProposalComment {
  _id: string
  proposal_id: string
  author_id: string
  text: string
  section: string | null
  resolved: boolean
  created_at: string
}

export interface ProposalShare {
  _id: string
  proposal_id: string
  created_by: string
  token: string
  revoked: boolean
  expires_at: string
  created_at: string
}

export interface PublicShareView {
  proposal_id: string
  title: string
  sections: Record<string, unknown>
  status: string
  version: number
  rendered_html?: string
}

export const proposalCollabApi = {
  addComment: (proposalId: string, text: string, section?: string) =>
    v2Client.post<ProposalComment>(`/proposals/${proposalId}/comments`, { text, section: section || null }),
  listComments: (proposalId: string) =>
    v2Client.get<{ proposal_id: string; comments: ProposalComment[] }>(`/proposals/${proposalId}/comments`),
  resolveComment: (proposalId: string, commentId: string) =>
    v2Client.post<ProposalComment>(`/proposals/${proposalId}/comments/${commentId}/resolve`),
  createShare: (proposalId: string, expiresInDays: number) =>
    v2Client.post<ProposalShare>(`/proposals/${proposalId}/shares`, { expires_in_days: expiresInDays }),
  listShares: (proposalId: string) =>
    v2Client.get<{ proposal_id: string; shares: ProposalShare[] }>(`/proposals/${proposalId}/shares`),
  revokeShare: (proposalId: string, shareId: string) =>
    v2Client.delete<ProposalShare>(`/proposals/${proposalId}/shares/${shareId}`),
}

export const publicShareApi = {
  view: (token: string) => v2Client.get<PublicShareView>(`/shares/${token}`),
}

export type RestoreResponse = ProposalVersion

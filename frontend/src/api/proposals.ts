import apiClient from './client'
import type { Proposal, ProposalCreateRequest, ProposalUpdateRequest, GenerationStartedResponse } from '../types/proposal'
import type { GenerateProposalInput, RequirementAnalysis } from '../types/generation'
import type { PaginatedResponse, MessageResponse } from '../types/common'

export interface ProposalListParams {
  skip?: number
  limit?: number
  status?: string
  query?: string
  outcome?: string
  client_id?: string
  project_id?: string
  sort_by?: string
  sort_order?: 'asc' | 'desc'
}

export const proposalsApi = {
  list: (skip = 0, limit = 100, status?: string, extra?: Omit<ProposalListParams, 'skip' | 'limit' | 'status'>) =>
    apiClient.get<PaginatedResponse<Proposal>>('/proposals', {
      params: { skip, limit, status, ...extra },
    }),

  listWithParams: (params: ProposalListParams) =>
    apiClient.get<PaginatedResponse<Proposal>>('/proposals', { params }),

  get: (id: string) =>
    apiClient.get<Proposal>(`/proposals/${id}`),

  create: (data: ProposalCreateRequest) =>
    apiClient.post<Proposal>('/proposals', data),

  update: (id: string, data: ProposalUpdateRequest) =>
    apiClient.put<Proposal>(`/proposals/${id}`, data),

  delete: (id: string) =>
    apiClient.delete<MessageResponse>(`/proposals/${id}`),

  updateSection: (id: string, sectionName: string, content: Record<string, unknown>) =>
    apiClient.put<Proposal>(`/proposals/${id}/sections/${sectionName}`, content),

  analyzeRequirements: (data: { client_input: string; domain?: string; project_type?: string; project_id?: string }) =>
    apiClient.post<RequirementAnalysis>('/proposals/analyze-requirements', data),

  generate: (data: GenerateProposalInput, idempotencyKey?: string) =>
    apiClient.post<GenerationStartedResponse>('/proposals/generate', data, {
      headers: idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : undefined,
    }),

  exportProposal: (id: string, fmt: string) =>
    apiClient.get(`/proposals/${id}/export/${fmt}`, { responseType: 'blob' }),
}

import { createApiClient } from './client'
import type { IntelligenceReviewResponse, SaveDecisionsRequest } from '../types/intelligence'

const v2Client = createApiClient('/api/v2')

export const intelligenceApi = {
  get: (projectId: string, rfpId?: string) =>
    v2Client.get<IntelligenceReviewResponse>(`/projects/${projectId}/intelligence`, {
      params: rfpId ? { rfp_id: rfpId } : undefined,
    }),
  saveDecisions: (projectId: string, data: SaveDecisionsRequest) =>
    v2Client.post<IntelligenceReviewResponse>(`/projects/${projectId}/intelligence/decisions`, data),
}

export interface DecisionSaveState {
  status: 'idle' | 'saving' | 'saved' | 'error'
  message?: string
}
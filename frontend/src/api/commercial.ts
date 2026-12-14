import { createApiClient } from './client'
import type {
  CommercialReviewResponse,
  CommercialUpdateRequest,
} from '../types/commercial'

const v2Client = createApiClient('/api/v2')

export const commercialApi = {
  get: (projectId: string, rfpId?: string | null, clientInput?: string | null) =>
    v2Client.get<CommercialReviewResponse>(`/projects/${projectId}/commercial`, {
      params: {
        rfp_id: rfpId || undefined,
        client_input: clientInput || undefined,
      },
    }),
  save: (projectId: string, data: CommercialUpdateRequest) =>
    v2Client.put<CommercialReviewResponse>(`/projects/${projectId}/commercial`, data),
}
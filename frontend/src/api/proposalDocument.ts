import apiClient from './client'
import type {
  DocumentResponse,
  DocumentUpdateRequest,
  SectionPatchRequest,
  ReorderRequest,
  AIEditRequest,
  AIEditResponse,
} from '../types/proposalDocument'

export const proposalDocumentApi = {
  getDocument: (id: string) =>
    apiClient.get<DocumentResponse>(`/proposals/${id}/document`),

  updateDocument: (id: string, data: DocumentUpdateRequest) =>
    apiClient.put<DocumentResponse>(`/proposals/${id}/document`, data),

  patchSection: (id: string, sectionId: string, data: SectionPatchRequest) =>
    apiClient.patch<DocumentResponse>(`/proposals/${id}/document/sections/${sectionId}`, data),

  reorderSections: (id: string, data: ReorderRequest) =>
    apiClient.put<DocumentResponse>(`/proposals/${id}/document/section-order`, data),

  getPreview: (id: string) =>
    apiClient.get<string>(`/proposals/${id}/preview`, { responseType: 'text' }),

  aiEditSection: (id: string, sectionId: string, data: AIEditRequest) =>
    apiClient.post<AIEditResponse>(`/proposals/${id}/sections/${sectionId}/ai-edit`, data),
}

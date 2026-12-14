import apiClient from './client'
import type { Organization, OrganizationUpdateRequest } from '../types/organization'

export const organizationsApi = {
  get: (orgId: string) =>
    apiClient.get<Organization>(`/orgs/${orgId}`),

  update: (orgId: string, data: OrganizationUpdateRequest) =>
    apiClient.put<Organization>(`/orgs/${orgId}`, data),
}
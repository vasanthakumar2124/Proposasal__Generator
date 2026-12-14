import apiClient from './client'
import type { CompanyProfile, CompanyProfileCreateRequest, CompanyProfileUpdateRequest } from '../types/companyProfile'

export const companyProfileApi = {
  get: () =>
    apiClient.get<CompanyProfile>('/company-profile'),

  create: (data: CompanyProfileCreateRequest) =>
    apiClient.post<CompanyProfile>('/company-profile', data),

  update: (data: CompanyProfileUpdateRequest) =>
    apiClient.put<CompanyProfile>('/company-profile', data),
}

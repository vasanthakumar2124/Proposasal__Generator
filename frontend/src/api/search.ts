import apiClient from './client'

export interface SearchResultItem {
  entity_type: 'proposal' | 'project' | 'client' | 'rfp'
  id: string
  title: string
  subtitle: string
  status: string
  created_at: string | null
  url: string
  metadata: Record<string, unknown>
}

export interface SearchResponse {
  items: SearchResultItem[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface SearchParams {
  query?: string
  page?: number
  page_size?: number
  sort_by?: string
  sort_order?: 'asc' | 'desc'
  entity_types?: string
}

export interface ProposalFilters {
  status?: string
  outcome?: string
  client_id?: string
  project_id?: string
  created_from?: string
  created_to?: string
}

export interface ProjectFilters {
  status?: string
  industry?: string
  client_id?: string
  workspace_id?: string
  created_from?: string
  created_to?: string
}

export interface ClientFilters {
  industry?: string
  status?: string
  created_from?: string
  created_to?: string
}

export interface RfpFilters {
  project_id?: string
  status?: string
  created_from?: string
  created_to?: string
}

export const searchApi = {
  global: (params: SearchParams) =>
    apiClient.get<SearchResponse>('/search', { params }),

  proposals: (params: SearchParams & ProposalFilters) =>
    apiClient.get<SearchResponse>('/search/proposals', { params }),

  projects: (params: SearchParams & ProjectFilters) =>
    apiClient.get<SearchResponse>('/search/projects', { params }),

  clients: (params: SearchParams & ClientFilters) =>
    apiClient.get<SearchResponse>('/search/clients', { params }),

  rfps: (params: SearchParams & RfpFilters) =>
    apiClient.get<SearchResponse>('/search/rfps', { params }),
}

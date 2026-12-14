import apiClient from './client'

export interface TemplateSectionConfig {
  visible: boolean
  locked: boolean
  page_break: boolean
  generated_by: string
  note: string
}

export interface TemplateBranding {
  inherit_from_org: boolean
  logo_url: string
  primary_color: string
  secondary_color: string
  accent_color: string
  font_family: string
  company_name: string
}

export interface TemplateCover {
  title: string
  subtitle: string
  prepared_for: string
  prepared_by: string
  date: string
  show_confidential: boolean
  accent_style: string
}

export interface TemplateHeaderFooter {
  left: string
  center: string
  right: string
  show: boolean
  show_page_numbers: boolean
}

export interface TemplatePageSettings {
  page_size: string
  margins_mm: Record<string, number>
}

export interface Template {
  id: string
  organization_id: string
  name: string
  description: string
  category: string
  status: string
  version: number
  is_default: boolean
  is_system: boolean
  section_order: string[]
  section_config: Record<string, TemplateSectionConfig>
  theme: string
  branding: TemplateBranding
  cover: TemplateCover
  header: TemplateHeaderFooter
  footer: TemplateHeaderFooter
  page_settings: TemplatePageSettings
  created_by: string
  updated_by: string
  created_at: string
  updated_at: string
}

export interface TemplateCreateRequest {
  name: string
  description?: string
  category?: string
  section_order?: string[]
  section_config?: Record<string, Partial<TemplateSectionConfig>>
  theme?: string
  branding?: Partial<TemplateBranding>
  cover?: Partial<TemplateCover>
  header?: Partial<TemplateHeaderFooter>
  footer?: Partial<TemplateHeaderFooter>
  page_settings?: Partial<TemplatePageSettings>
}

export interface TemplateUpdateRequest {
  name?: string
  description?: string
  category?: string
  section_order?: string[]
  section_config?: Record<string, Partial<TemplateSectionConfig>>
  theme?: string
  branding?: Partial<TemplateBranding>
  cover?: Partial<TemplateCover>
  header?: Partial<TemplateHeaderFooter>
  footer?: Partial<TemplateHeaderFooter>
  page_settings?: Partial<TemplatePageSettings>
}

export interface TemplateListResponse {
  items: Template[]
  total: number
  skip: number
  limit: number
}

export const templatesApi = {
  list: (params?: { skip?: number; limit?: number; status?: string }) =>
    apiClient.get<TemplateListResponse>('/templates', { params }),

  listSystem: () =>
    apiClient.get<Template[]>('/templates/system'),

  get: (id: string) =>
    apiClient.get<Template>(`/templates/${id}`),

  create: (data: TemplateCreateRequest) =>
    apiClient.post<Template>('/templates', data),

  update: (id: string, data: TemplateUpdateRequest) =>
    apiClient.put<Template>(`/templates/${id}`, data),

  delete: (id: string) =>
    apiClient.delete(`/templates/${id}`),

  duplicate: (id: string) =>
    apiClient.post<Template>(`/templates/${id}/duplicate`),

  setDefault: (id: string) =>
    apiClient.post<Template>(`/templates/${id}/set-default`),

  instantiate: (id: string) =>
    apiClient.get<Record<string, unknown>>(`/templates/${id}/instantiate`),
}

/** Types for the Phase 11.1 ProposalDocument editor API. */

export interface SectionConfig {
  visible: boolean
  locked: boolean
  page_break: boolean
  generated_by: string
  note: string
}

export interface BrandingOverrides {
  inherit_from_org: boolean
  logo_url: string
  primary_color: string
  secondary_color: string
  accent_color: string
  font_family: string
  company_name: string
}

export interface CoverSettings {
  title: string
  subtitle: string
  prepared_for: string
  prepared_by: string
  date: string
  show_confidential: boolean
  accent_style: string
}

export interface HeaderFooterSettings {
  left: string
  center: string
  right: string
  show: boolean
  show_page_numbers: boolean
}

export interface PageSettings {
  page_size: string
  margins_mm: Record<string, number>
}

export interface ProposalDocument {
  template_id: string
  theme: string
  section_order: string[]
  section_config: Record<string, SectionConfig>
  branding: BrandingOverrides
  cover: CoverSettings
  header: HeaderFooterSettings
  footer: HeaderFooterSettings
  page_settings: PageSettings
}

export interface ProposalSection {
  key: string
  label: string
  order: number
  visible: boolean
  section_type: string
  editable: boolean
  content: unknown
}

export interface DocumentResponse {
  _id: string
  organization_id: string
  project_id: string | null
  client_id: string | null
  title: string
  version: number
  status: string
  sections: Record<string, unknown>
  document: ProposalDocument
  sections_typed: ProposalSection[]
}

export interface DocumentUpdateRequest {
  title?: string
  theme?: string
  branding?: Partial<BrandingOverrides>
  cover?: Partial<CoverSettings>
  header?: Partial<HeaderFooterSettings>
  footer?: Partial<HeaderFooterSettings>
  page_settings?: Partial<PageSettings>
  section_config?: Record<string, Partial<SectionConfig>>
  section_order?: string[]
}

export interface SectionPatchRequest {
  content?: unknown
  visible?: boolean
  locked?: boolean
  page_break?: boolean
  note?: string
}

export interface ReorderRequest {
  order: string[]
}

export type SaveStatus = 'idle' | 'saving' | 'saved' | 'error'

// ---- Phase 11.5: AI editing types -----------------------------------------

export type AIEditOperation =
  | 'improve'
  | 'rewrite'
  | 'shorten'
  | 'expand'
  | 'professional'
  | 'grammar'
  | 'tone'

export interface AIEditRequest {
  operation: AIEditOperation
  field_key?: string | null
  selected_text?: string | null
  instruction?: string | null
}

export interface AIEditResponse {
  original_content: string
  proposed_content: string
  operation: AIEditOperation
  explanation: string
  field_key?: string | null
}

export type AIEditStatus = 'idle' | 'generating' | 'result' | 'error' | 'accepted' | 'rejected'

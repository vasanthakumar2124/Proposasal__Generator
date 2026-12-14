export interface CompanyProfile {
  _id: string
  organization_id: string
  created_by: string
  company_name: string
  tagline: string
  website: string
  industry: string
  founded_year: number | null
  company_size: string
  headquarters: string
  offices: string[]
  description: string
  services: string[]
  specializations: string[]
  technologies: string[]
  certifications: string[]
  awards: string[]
  key_clients: string[]
  case_studies: string[]
  industries_served: string[]
  project_count: number | null
  years_experience: number | null
  team_size: number | null
  key_team_members: Record<string, unknown>[]
  hiring: boolean
  payment_terms: string
  billing_model: string
  hourly_rates: Record<string, unknown>
  minimum_project_size: string
  sla_terms: string
  support_hours: string
  support_contact: string
  maintenance_included: boolean
  warranty_period: string
  legal_entity_name: string
  registration_number: string
  tax_id: string
  insurance_coverage: string
  nda_available: boolean
  terms_and_conditions_url: string
  logo_url: string
  brand_colors: Record<string, unknown>
  proposal_footer: string
  proposal_disclaimer: string
  custom_fields: Record<string, unknown>
  status: string
  created_at: string
  updated_at: string
}

export interface CompanyProfileCreateRequest {
  company_name?: string
  tagline?: string
  website?: string
  industry?: string
  founded_year?: number | null
  company_size?: string
  headquarters?: string
  offices?: string[]
  description?: string
  services?: string[]
  specializations?: string[]
  technologies?: string[]
  certifications?: string[]
  awards?: string[]
  key_clients?: string[]
  case_studies?: string[]
  industries_served?: string[]
  project_count?: number | null
  years_experience?: number | null
  team_size?: number | null
  key_team_members?: Record<string, unknown>[]
  hiring?: boolean
  payment_terms?: string
  billing_model?: string
  hourly_rates?: Record<string, unknown>
  minimum_project_size?: string
  sla_terms?: string
  support_hours?: string
  support_contact?: string
  maintenance_included?: boolean
  warranty_period?: string
  legal_entity_name?: string
  registration_number?: string
  tax_id?: string
  insurance_coverage?: string
  nda_available?: boolean
  terms_and_conditions_url?: string
  logo_url?: string
  brand_colors?: Record<string, unknown>
  proposal_footer?: string
  proposal_disclaimer?: string
  custom_fields?: Record<string, unknown>
}

export type CompanyProfileUpdateRequest = CompanyProfileCreateRequest

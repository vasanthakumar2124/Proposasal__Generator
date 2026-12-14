export interface Branding {
  logo_url: string
  primary_color: string
  secondary_color: string
  font_family: string
  accent_color: string
}

export interface Organization {
  _id: string
  name: string
  slug: string
  plan: string
  features: string[]
  branding: Branding
  settings: Record<string, unknown>
  status: string
  created_at: string
  updated_at: string
}

export interface OrganizationUpdateRequest {
  name?: string
  branding?: Partial<Branding>
  settings?: Record<string, unknown>
}
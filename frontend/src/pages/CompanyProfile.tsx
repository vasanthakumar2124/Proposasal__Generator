import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { companyProfileApi } from '../api/companyProfile'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { Save, Plus, X, Upload, Building2, Shield, CreditCard, FileText, Palette } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import type { CompanyProfileCreateRequest } from '../types/companyProfile'

const profileSchema = z.object({
  company_name: z.string().optional(),
  tagline: z.string().optional(),
  website: z.string().optional(),
  industry: z.string().optional(),
  founded_year: z.coerce.number().optional().nullable(),
  company_size: z.string().optional(),
  headquarters: z.string().optional(),
  description: z.string().optional(),
  services: z.string().optional(),
  specializations: z.string().optional(),
  technologies: z.string().optional(),
  certifications: z.string().optional(),
  key_clients: z.string().optional(),
  industries_served: z.string().optional(),
  project_count: z.coerce.number().optional().nullable(),
  years_experience: z.coerce.number().optional().nullable(),
  team_size: z.coerce.number().optional().nullable(),
  payment_terms: z.string().optional(),
  billing_model: z.string().optional(),
  minimum_project_size: z.string().optional(),
  sla_terms: z.string().optional(),
  support_hours: z.string().optional(),
  support_contact: z.string().optional(),
  warranty_period: z.string().optional(),
  legal_entity_name: z.string().optional(),
  registration_number: z.string().optional(),
  tax_id: z.string().optional(),
  insurance_coverage: z.string().optional(),
  logo_url: z.string().optional(),
  proposal_footer: z.string().optional(),
  proposal_disclaimer: z.string().optional(),
})

type ProfileForm = z.infer<typeof profileSchema>

function parseList(val: string | undefined): string[] {
  if (!val) return []
  return val.split(',').map((s) => s.trim()).filter(Boolean)
}

function listToComma(items: string[] | undefined): string {
  if (!items || items.length === 0) return ''
  return items.join(', ')
}

export default function CompanyProfilePage() {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [logoError, setLogoError] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['company-profile'],
    queryFn: () => companyProfileApi.get(),
  })

  const profile = data?.data

  const form = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    values: profile ? {
      company_name: profile.company_name,
      tagline: profile.tagline,
      website: profile.website,
      industry: profile.industry,
      founded_year: profile.founded_year,
      company_size: profile.company_size,
      headquarters: profile.headquarters,
      description: profile.description,
      services: listToComma(profile.services),
      specializations: listToComma(profile.specializations),
      technologies: listToComma(profile.technologies),
      certifications: listToComma(profile.certifications),
      key_clients: listToComma(profile.key_clients),
      industries_served: listToComma(profile.industries_served),
      project_count: profile.project_count,
      years_experience: profile.years_experience,
      team_size: profile.team_size,
      payment_terms: profile.payment_terms,
      billing_model: profile.billing_model,
      minimum_project_size: profile.minimum_project_size,
      sla_terms: profile.sla_terms,
      support_hours: profile.support_hours,
      support_contact: profile.support_contact,
      warranty_period: profile.warranty_period,
      legal_entity_name: profile.legal_entity_name,
      registration_number: profile.registration_number,
      tax_id: profile.tax_id,
      insurance_coverage: profile.insurance_coverage,
      logo_url: profile.logo_url,
      proposal_footer: profile.proposal_footer,
      proposal_disclaimer: profile.proposal_disclaimer,
    } : undefined,
  })

  const saveMutation = useMutation({
    mutationFn: (form: ProfileForm) => {
      const payload: CompanyProfileCreateRequest = {
        company_name: form.company_name || '',
        tagline: form.tagline || '',
        website: form.website || '',
        industry: form.industry || '',
        founded_year: form.founded_year ?? null,
        company_size: form.company_size || '',
        headquarters: form.headquarters || '',
        description: form.description || '',
        services: parseList(form.services),
        specializations: parseList(form.specializations),
        technologies: parseList(form.technologies),
        certifications: parseList(form.certifications),
        key_clients: parseList(form.key_clients),
        industries_served: parseList(form.industries_served),
        project_count: form.project_count ?? null,
        years_experience: form.years_experience ?? null,
        team_size: form.team_size ?? null,
        payment_terms: form.payment_terms || '',
        billing_model: form.billing_model || '',
        minimum_project_size: form.minimum_project_size || '',
        sla_terms: form.sla_terms || '',
        support_hours: form.support_hours || '',
        support_contact: form.support_contact || '',
        warranty_period: form.warranty_period || '',
        legal_entity_name: form.legal_entity_name || '',
        registration_number: form.registration_number || '',
        tax_id: form.tax_id || '',
        insurance_coverage: form.insurance_coverage || '',
        logo_url: form.logo_url || '',
        proposal_footer: form.proposal_footer || '',
        proposal_disclaimer: form.proposal_disclaimer || '',
      }
      if (profile) {
        return companyProfileApi.update(payload)
      }
      return companyProfileApi.create(payload)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['company-profile'] })
      setEditing(false)
    },
  })

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    )
  }

  if (editing || !profile) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Company Profile</h1>
            <p className="text-muted-foreground">
              {profile ? 'Edit your company information' : 'Set up your company profile to use in proposals'}
            </p>
          </div>
          {profile && (
            <Button variant="outline" onClick={() => setEditing(false)}>Cancel</Button>
          )}
        </div>
        <form noValidate onSubmit={form.handleSubmit((d) => saveMutation.mutate(d))} className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Building2 className="h-5 w-5" />Company Basics</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Company Name</label>
                  <Input placeholder="Acme Corp" {...form.register('company_name')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Industry</label>
                  <Input placeholder="e.g. Healthcare, Finance" {...form.register('industry')} />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Tagline</label>
                <Input placeholder="Innovating the future" {...form.register('tagline')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Description</label>
                <Input placeholder="Brief company description" {...form.register('description')} />
              </div>
              <div className="grid grid-cols-3 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Website</label>
                  <Input placeholder="https://acme.com" {...form.register('website')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Founded Year</label>
                  <Input type="number" placeholder="2010" {...form.register('founded_year')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Company Size</label>
                  <Input placeholder="50-200" {...form.register('company_size')} />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Headquarters</label>
                <Input placeholder="San Francisco, CA" {...form.register('headquarters')} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Capabilities & Experience</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">Services (comma-separated)</label>
                <Input placeholder="Web Development, Mobile Apps, Cloud Architecture" {...form.register('services')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Specializations (comma-separated)</label>
                <Input placeholder="React, Node.js, AWS" {...form.register('specializations')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Technologies (comma-separated)</label>
                <Input placeholder="Python, TypeScript, PostgreSQL" {...form.register('technologies')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Certifications (comma-separated)</label>
                <Input placeholder="ISO 27001, SOC 2, AWS Partner" {...form.register('certifications')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Key Clients (comma-separated)</label>
                <Input placeholder="Client A, Client B" {...form.register('key_clients')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Industries Served (comma-separated)</label>
                <Input placeholder="Healthcare, Finance, Retail" {...form.register('industries_served')} />
              </div>
              <div className="grid grid-cols-3 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Projects Delivered</label>
                  <Input type="number" placeholder="150" {...form.register('project_count')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Years Experience</label>
                  <Input type="number" placeholder="12" {...form.register('years_experience')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Team Size</label>
                  <Input type="number" placeholder="80" {...form.register('team_size')} />
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><CreditCard className="h-5 w-5" />Commercial & SLA</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Payment Terms</label>
                  <Input placeholder="Net 30" {...form.register('payment_terms')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Billing Model</label>
                  <Input placeholder="Fixed Price / Time & Materials" {...form.register('billing_model')} />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Minimum Project Size</label>
                <Input placeholder="$50,000" {...form.register('minimum_project_size')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">SLA Terms</label>
                <Input placeholder="99.9% uptime, 4h response time" {...form.register('sla_terms')} />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Support Hours</label>
                  <Input placeholder="24/7" {...form.register('support_hours')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Support Contact</label>
                  <Input placeholder="support@acme.com" {...form.register('support_contact')} />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Warranty Period</label>
                <Input placeholder="12 months" {...form.register('warranty_period')} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><Shield className="h-5 w-5" />Legal & Branding</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Legal Entity Name</label>
                  <Input placeholder="Acme Corporation Ltd." {...form.register('legal_entity_name')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Registration Number</label>
                  <Input placeholder="12345678" {...form.register('registration_number')} />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Tax ID</label>
                  <Input placeholder="US-123456789" {...form.register('tax_id')} />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Insurance Coverage</label>
                  <Input placeholder="$5M professional liability" {...form.register('insurance_coverage')} />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Company Logo (URL or Upload PNG/JPG/SVG)</label>
                <div className="flex flex-wrap items-center gap-3">
                  <Input
                    className="flex-1 min-w-[220px]"
                    placeholder="https://... or upload an image file"
                    {...form.register('logo_url')}
                  />
                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium hover:bg-accent">
                    <Upload className="h-4 w-4" />
                    <span>Upload Logo</span>
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp,image/svg+xml"
                      className="sr-only"
                      onChange={(e) => {
                        const file = e.target.files?.[0]
                        if (!file) return
                        if (file.size > 512 * 1024) {
                          setLogoError('Logo image must be under 512 KB.')
                          return
                        }
                        setLogoError('')
                        const reader = new FileReader()
                        reader.onload = () => {
                          if (typeof reader.result === 'string') {
                            form.setValue('logo_url', reader.result, { shouldDirty: true })
                          }
                        }
                        reader.readAsDataURL(file)
                      }}
                    />
                  </label>
                  {form.watch('logo_url') && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        setLogoError('')
                        form.setValue('logo_url', '', { shouldDirty: true })
                      }}
                    >
                      Clear
                    </Button>
                  )}
                </div>
                {logoError && <p className="text-xs text-destructive">{logoError}</p>}
                {form.watch('logo_url') && (
                  <div className="mt-2 inline-flex items-center gap-3 rounded-md border bg-muted/30 p-2">
                    <img
                      src={form.watch('logo_url')}
                      alt="Company logo preview"
                      className="h-10 max-w-[140px] object-contain"
                    />
                    <span className="text-xs text-muted-foreground">Cover page logo preview</span>
                  </div>
                )}
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Proposal Footer</label>
                <Input placeholder="Confidential - For authorized use only" {...form.register('proposal_footer')} />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Proposal Disclaimer</label>
                <Input placeholder="This proposal is valid for 30 days" {...form.register('proposal_disclaimer')} />
              </div>
            </CardContent>
          </Card>

          <div className="flex justify-end">
            <Button type="submit" disabled={saveMutation.isPending}>
              <Save className="mr-2 h-4 w-4" />
              {saveMutation.isPending ? 'Saving...' : 'Save Profile'}
            </Button>
          </div>
        </form>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Company Profile</h1>
          <p className="text-muted-foreground">Your company information used in proposal generation</p>
        </div>
        <Button onClick={() => setEditing(true)}>Edit Profile</Button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Building2 className="h-5 w-5" />Company Basics</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <InfoRow label="Company Name" value={profile.company_name} />
            <InfoRow label="Tagline" value={profile.tagline} />
            <InfoRow label="Industry" value={profile.industry} />
            <InfoRow label="Website" value={profile.website} />
            <InfoRow label="Headquarters" value={profile.headquarters} />
            <InfoRow label="Company Size" value={profile.company_size} />
            <InfoRow label="Founded" value={profile.founded_year?.toString()} />
            <InfoRow label="Description" value={profile.description} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Capabilities & Experience</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <InfoBadges label="Services" items={profile.services} />
            <InfoBadges label="Specializations" items={profile.specializations} />
            <InfoBadges label="Technologies" items={profile.technologies} />
            <InfoBadges label="Certifications" items={profile.certifications} />
            <InfoBadges label="Key Clients" items={profile.key_clients} />
            <InfoBadges label="Industries Served" items={profile.industries_served} />
            <InfoRow label="Projects Delivered" value={profile.project_count?.toString()} />
            <InfoRow label="Years Experience" value={profile.years_experience?.toString()} />
            <InfoRow label="Team Size" value={profile.team_size?.toString()} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><CreditCard className="h-5 w-5" />Commercial & SLA</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <InfoRow label="Payment Terms" value={profile.payment_terms} />
            <InfoRow label="Billing Model" value={profile.billing_model} />
            <InfoRow label="Minimum Project Size" value={profile.minimum_project_size} />
            <InfoRow label="SLA Terms" value={profile.sla_terms} />
            <InfoRow label="Support Hours" value={profile.support_hours} />
            <InfoRow label="Support Contact" value={profile.support_contact} />
            <InfoRow label="Warranty Period" value={profile.warranty_period} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2"><Shield className="h-5 w-5" />Legal & Branding</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <InfoRow label="Legal Entity" value={profile.legal_entity_name} />
            <InfoRow label="Registration #" value={profile.registration_number} />
            <InfoRow label="Tax ID" value={profile.tax_id} />
            <InfoRow label="Insurance" value={profile.insurance_coverage} />
            <InfoRow label="NDA Available" value={profile.nda_available ? 'Yes' : 'No'} />
            {profile.logo_url && (
              <div className="flex items-center justify-between gap-4">
                <span className="text-sm text-muted-foreground">Company Logo</span>
                <img
                  src={profile.logo_url}
                  alt="Company logo"
                  className="h-8 max-w-[120px] rounded border bg-white object-contain p-0.5"
                />
              </div>
            )}
            <InfoRow label="Footer" value={profile.proposal_footer} />
            <InfoRow label="Disclaimer" value={profile.proposal_disclaimer} />
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function InfoRow({ label, value }: { label: string; value?: string | null }) {
  if (!value) return null
  return (
    <div className="flex justify-between">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="text-sm font-medium">{value}</span>
    </div>
  )
}

function InfoBadges({ label, items }: { label: string; items: string[] }) {
  if (!items || items.length === 0) return null
  return (
    <div>
      <p className="text-sm text-muted-foreground mb-1">{label}</p>
      <div className="flex flex-wrap gap-1">
        {items.map((item) => (
          <Badge key={item} variant="secondary" className="text-xs">{item}</Badge>
        ))}
      </div>
    </div>
  )
}

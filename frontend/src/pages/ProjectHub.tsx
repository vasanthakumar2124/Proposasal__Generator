import { useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { projectHubApi, rfpApi } from '../api/v2'
import { waitForProposalGeneration } from '../lib/generationStream'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { AlertTriangle, ArrowLeft, CheckCircle2, FileText, History, LayoutDashboard, Loader2, Save, Sparkles, ShieldCheck } from 'lucide-react'
import type { ProjectHubUpdate } from '../types/project'
import ComplianceMatrix from '../components/project/ComplianceMatrix'

const DOMAINS = [
  { value: '', label: 'Auto-detect' },
  { value: 'healthcare', label: 'Healthcare' },
  { value: 'erp', label: 'ERP' },
  { value: 'fintech', label: 'Fintech' },
  { value: 'edtech', label: 'EdTech' },
  { value: 'ecommerce', label: 'E-Commerce' },
  { value: 'logistics', label: 'Logistics' },
  { value: 'realestate', label: 'Real Estate' },
  { value: 'saas', label: 'SaaS' },
  { value: 'custom', label: 'Custom / Other' },
]

const PROJECT_TYPES = [
  { value: '', label: 'Auto-detect' },
  { value: 'web_app', label: 'Web Application' },
  { value: 'mobile_app', label: 'Mobile Application' },
  { value: 'saas_platform', label: 'SaaS Platform' },
  { value: 'ecommerce', label: 'E-Commerce' },
  { value: 'custom', label: 'Custom' },
]

export default function ProjectHub() {
  const navigate = useNavigate()
  const { id } = useParams<{ id: string }>()
  const [searchParams] = useSearchParams()
  const tabParam = searchParams.get('tab')
  const queryClient = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['project-hub', id],
    queryFn: () => projectHubApi.getHub(id as string),
    enabled: !!id,
  })

  const { data: rfpData } = useQuery({
    queryKey: ['project-rfp', id],
    queryFn: async () => {
      if (typeof rfpApi?.getLatest !== 'function') return null
      try {
        return await rfpApi.getLatest(id as string)
      } catch (err: unknown) {
        if ((err as { response?: { status?: number } })?.response?.status === 404) return null
        throw err
      }
    },
    enabled: !!id,
    retry: false,
    refetchOnWindowFocus: false,
    staleTime: 30_000,
  })

  const [form, setForm] = useState<ProjectHubUpdate>({})
  const [clientInput, setClientInput] = useState('')
  const [domain, setDomain] = useState('')
  const [projectType, setProjectType] = useState('')
  const [isGenerating, setIsGenerating] = useState(false)
  const [includeGapNotes, setIncludeGapNotes] = useState(true)
  const [featuresText, setFeaturesText] = useState('')
  const [tab, setTab] = useState<'overview' | 'compliance'>(
    tabParam === 'compliance' ? 'compliance' : 'overview'
  )

  const rfpDoc = rfpData?.data
  const complianceSummary = rfpDoc?.compliance_matrix?.summary
  const complianceGaps = (rfpDoc?.compliance_matrix?.rows ?? []).filter((r) => r.coverage === 'not_covered')
  const rfpDeadlines = rfpDoc?.extraction?.deadlines ?? []

  const project = data?.data?.project
  const formKey = project?._id || ''
  const initialFormKey = `${formKey}:${project?.updated_at || ''}`
  const [loadedKey, setLoadedKey] = useState('')

  if (project && loadedKey !== initialFormKey) {
    setLoadedKey(initialFormKey)
    setFeaturesText((project.key_features ?? []).join(', '))
    setForm({
      goal: project.goal || '',
      budget: project.budget ?? null,
      currency: project.currency || 'USD',
      timeline: project.timeline || '',
      notes: project.notes || '',
      status: project.status,
    })
  }

  const saveMutation = useMutation({
    mutationFn: (payload: ProjectHubUpdate) => projectHubApi.updateFields(id as string, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project-hub', id] })
      alert('Project hub saved')
    },
  })

  const handleSave = () => {
    saveMutation.mutate({
      ...form,
      key_features: featuresText
        .split(',')
        .map((f) => f.trim())
        .filter(Boolean),
    })
  }

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!clientInput.trim() || isGenerating) return
    try {
      setIsGenerating(true)
      let effectiveInput = clientInput.trim()
      if (includeGapNotes && complianceGaps.length > 0) {
        const gapLines = complianceGaps
          .slice(0, 6)
          .map((g) => `- [${g.requirement_id}] ${g.description}${g.gap ? ` (Gap: ${g.gap})` : ''}`)
          .join('\n')
        effectiveInput = `${effectiveInput}\n\n[RFP Compliance Gaps to Address]\n${gapLines}`
      }
      const result = await projectHubApi.generate(
        id as string,
        {
          client_input: effectiveInput,
          domain: domain || undefined,
          project_type: projectType || undefined,
        },
        crypto.randomUUID()
      )
      const genId = result.data._id
      queryClient.invalidateQueries({ queryKey: ['analytics-overview'] })
      queryClient.invalidateQueries({ queryKey: ['analytics-dashboard'] })
      await waitForProposalGeneration(genId, 15 * 60 * 1000)
      queryClient.invalidateQueries({ queryKey: ['analytics-overview'] })
      queryClient.invalidateQueries({ queryKey: ['analytics-dashboard'] })
      navigate(`/proposals/${genId}`)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail || (err as Error)?.message || 'Generation failed'
      alert(msg)
    } finally {
      setIsGenerating(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <Button variant="ghost" onClick={() => navigate('/projects')} className="mb-2 -ml-3">
            <ArrowLeft className="h-4 w-4 mr-2" /> Back to Projects
          </Button>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2">
              <LayoutDashboard className="h-7 w-7 text-primary" />
              {isLoading || !project ? 'Project Hub' : project.name}
            </h1>
            {project && <Badge variant={project.status === 'active' ? 'success' : 'secondary'}>{project.status}</Badge>}
          </div>
          <p className="text-muted-foreground">Overview, proposals, and activity for this project</p>
        </div>
      </div>

      {isLoading || !project ? (
        <div className="grid gap-4 md:grid-cols-2">
          {[1, 2].map((i) => (
            <Card key={i} className="animate-pulse"><CardContent className="h-40" /></Card>
          ))}
        </div>
      ) : (
        <>
          <div className="flex gap-1 border-b">
            <button
              type="button"
              onClick={() => setTab('overview')}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === 'overview' ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-gray-900'}`}
            >
              <LayoutDashboard className="h-4 w-4 inline mr-1.5" /> Overview
            </button>
            <button
              type="button"
              onClick={() => setTab('compliance')}
              className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${tab === 'compliance' ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-gray-900'}`}
            >
              <ShieldCheck className="h-4 w-4 inline mr-1.5" /> RFP &amp; Compliance
            </button>
          </div>

          {tab === 'compliance' ? (
            <ComplianceMatrix projectId={project._id} />
          ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><LayoutDashboard className="h-5 w-5 text-primary" /> Project Overview</CardTitle>
              <CardDescription>Capture the goal, budget, and scope that AI should use when generating proposals.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">Goal</label>
                <textarea
                  className="w-full min-h-[90px] rounded-lg border border-gray-300 bg-white p-3 text-sm text-gray-900 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-y"
                  placeholder="What is the client trying to achieve?"
                  value={form.goal ?? ''}
                  onChange={(e) => setForm({ ...form, goal: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="space-y-2">
                  <label className="text-sm font-medium">Budget</label>
                  <Input
                    type="number"
                    min={0}
                    placeholder="e.g. 50000"
                    value={form.budget ?? ''}
                    onChange={(e) => setForm({ ...form, budget: e.target.value === '' ? null : Number(e.target.value) })}
                  />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Currency</label>
                  <Input
                    placeholder="USD"
                    maxLength={3}
                    value={form.currency ?? ''}
                    onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })}
                  />
                </div>
                <div className="space-y-2">
                  <label className="text-sm font-medium">Timeline</label>
                  <Input
                    placeholder="e.g. 6 months"
                    value={form.timeline ?? ''}
                    onChange={(e) => setForm({ ...form, timeline: e.target.value })}
                  />
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Key Features (comma separated)</label>
                <Input
                  placeholder="e.g. Role-based access, Analytics dashboard, API"
                  value={featuresText}
                  onChange={(e) => setFeaturesText(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Notes</label>
                <textarea
                  className="w-full min-h-[70px] rounded-lg border border-gray-300 bg-white p-3 text-sm text-gray-900 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-y"
                  placeholder="Internal notes for the team"
                  value={form.notes ?? ''}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                />
              </div>
              <Button onClick={handleSave} disabled={saveMutation.isPending}>
                {saveMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Save className="h-4 w-4 mr-2" />}
                Save Hub
              </Button>
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <CardTitle className="flex items-center gap-2"><Sparkles className="h-5 w-5 text-blue-600" /> Generate Proposal for this Project</CardTitle>
                    <CardDescription>Quick inline draft or open the 3-step guided gap-review wizard.</CardDescription>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => navigate(`/generate?project_id=${id}&source=${rfpDoc ? 'rfp' : 'manual'}`)}
                  >
                    Open 3-Step Guided Wizard
                  </Button>
                </div>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleGenerate} className="space-y-4">
                  <div className="space-y-2">
                    <label className="text-sm font-medium">Project Description *</label>
                    <textarea
                      className="w-full min-h-[120px] rounded-lg border border-gray-300 bg-white p-3 text-sm text-gray-900 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-y"
                      placeholder="Describe the engagement scope for this proposal..."
                      value={clientInput}
                      onChange={(e) => setClientInput(e.target.value)}
                      required
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <select
                      className="w-full rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
                      value={domain}
                      onChange={(e) => setDomain(e.target.value)}
                    >
                      {DOMAINS.map((d) => (
                        <option key={d.value} value={d.value} className="text-gray-900">{d.label}</option>
                      ))}
                    </select>
                    <select
                      className="w-full rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
                      value={projectType}
                      onChange={(e) => setProjectType(e.target.value)}
                    >
                      {PROJECT_TYPES.map((t) => (
                        <option key={t.value} value={t.value} className="text-gray-900">{t.label}</option>
                      ))}
                    </select>
                  </div>
                  {rfpDoc && complianceSummary ? (
                    <div
                      className={`rounded-lg border p-3 text-sm space-y-2 ${
                        complianceGaps.length > 0
                          ? 'border-amber-200 bg-amber-50 text-amber-950'
                          : 'border-green-200 bg-green-50 text-green-950'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 font-medium">
                          {complianceGaps.length > 0 ? (
                            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                          ) : (
                            <CheckCircle2 className="h-4 w-4 text-green-600 shrink-0" />
                          )}
                          <span>
                            Pre-Generation RFP Check: {complianceSummary.covered}/{complianceSummary.total} covered
                            {complianceGaps.length > 0 ? ` • ${complianceGaps.length} gap(s)` : ''}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => setTab('compliance')}
                          className="text-xs font-medium underline hover:opacity-80 shrink-0"
                        >
                          Review Matrix
                        </button>
                      </div>
                      {rfpDeadlines.length > 0 ? (
                        <p className="text-xs opacity-90">
                          RFP Deadlines:{' '}
                          {rfpDeadlines
                            .slice(0, 2)
                            .map((d) => `${d.name}${d.date ? ` (${d.date})` : ''}`)
                            .join(' • ')}
                        </p>
                      ) : null}
                      {complianceGaps.length > 0 ? (
                        <div className="space-y-1.5">
                          <ul className="list-disc pl-5 text-xs space-y-0.5">
                            {complianceGaps.slice(0, 4).map((g) => (
                              <li key={g.requirement_id}>
                                <span className="font-medium">{g.requirement_id}:</span> {g.description}
                              </li>
                            ))}
                          </ul>
                          <label className="flex items-center gap-2 text-xs font-medium cursor-pointer pt-1">
                            <input
                              type="checkbox"
                              checked={includeGapNotes}
                              onChange={(e) => setIncludeGapNotes(e.target.checked)}
                              className="rounded border-amber-400"
                            />
                            <span>Include compliance gap mitigation instructions in generation brief</span>
                          </label>
                        </div>
                      ) : null}
                    </div>
                  ) : null}
                  <Button type="submit" disabled={!clientInput.trim() || isGenerating} className="w-full">
                    {isGenerating ? (
                      <><Loader2 className="h-5 w-5 mr-2 animate-spin" /> Generating... This can take a few minutes.</>
                    ) : (
                      <><Sparkles className="h-5 w-5 mr-2" /> Generate Proposal</>
                    )}
                  </Button>
                </form>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-lg"><FileText className="h-5 w-5 text-primary" /> Proposals ({data.data.proposals.length})</CardTitle>
              </CardHeader>
              <CardContent>
                {data.data.proposals.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No proposals linked to this project yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.data.proposals.map((p) => (
                      <li key={p._id}>
                        <button
                          type="button"
                          onClick={() => navigate(`/proposals/${p._id}`)}
                          className="w-full flex items-center justify-between rounded-lg border border-gray-200 p-3 text-left hover:border-primary hover:bg-accent/50 transition-colors"
                        >
                          <div>
                            <p className="text-sm font-medium">{p.title}</p>
                            <p className="text-xs text-muted-foreground">{p.proposal_id}</p>
                          </div>
                          <Badge variant={p.status === 'draft' ? 'success' : p.status === 'error' ? 'destructive' : 'secondary'}>
                            {p.status}
                          </Badge>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-lg"><History className="h-5 w-5 text-primary" /> Recent Activity</CardTitle>
              </CardHeader>
              <CardContent>
                {data.data.activity.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No activity for this project yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.data.activity.map((ev) => (
                      <li key={ev._id} className="rounded-lg border border-gray-200 p-3">
                        <div className="flex items-center justify-between">
                          <span className="text-sm font-medium">{ev.event_type}</span>
                          <span className="text-xs text-muted-foreground">{new Date(ev.occurred_at).toLocaleString()}</span>
                        </div>
                        {ev.payload?.title ? <p className="text-xs text-muted-foreground mt-1">{String(ev.payload.title)}</p> : null}
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
          )}
        </>
      )}
    </div>
  )
}

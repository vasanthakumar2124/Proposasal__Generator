import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useAnalyzeRequirements, useGenerateProposal } from '../hooks/useProposals'
import { proposalsApi } from '../api/proposals'
import { projectsApi } from '../api/projects'
import { rfpApi } from '../api/v2'
import { templatesApi } from '../api/templates'
import { useAppSelector } from '../store/hooks'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/Card'
import { OpportunityIntelligenceReview } from '../components/intelligence/OpportunityIntelligenceReview'
import { Loader2, Sparkles, ArrowLeft, FileText, PenLine, CheckCircle2, AlertTriangle } from 'lucide-react'
import type { GenerationAnalysis, MissingInfoQuestion, RequirementConflict, RequirementAnalysis, RfpAnalysis } from '../types/generation'
import type { OpportunityIntelligence } from '../types/intelligence'
import type { RfpDocument } from '../types/project'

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

function appendClarifications(input: string, answers: Record<string, string>): string {
  const entries = Object.entries(answers).filter(([, v]) => v.trim())
  if (!entries.length) return input
  const lines = entries.map(([k, v]) => `- ${k}: ${v.trim()}`)
  return `${input}\n\nCLARIFICATIONS CONFIRMED BY CLIENT:\n${lines.join('\n')}`
}

function waitForGeneration(id: string, timeoutMs: number): Promise<{ status: string; error?: string } | null> {
  return new Promise((resolve) => {
    const token = localStorage.getItem('access_token')
    const base = import.meta.env.VITE_API_URL || '/api/v1'
    const es = new EventSource(`${base}/realtime/proposals/${id}/events?token=${encodeURIComponent(token || '')}`)
    const deadline = Date.now() + timeoutMs
    const timer = setTimeout(() => {
      es.close()
      resolve(null)
    }, Math.max(0, deadline - Date.now()))

    const done = (status: string, error?: string) => {
      clearTimeout(timer)
      es.close()
      resolve({ status, error })
    }

    es.addEventListener('connected', (ev) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data)
        if (data.status !== 'processing') done(data.status, data.error)
      } catch { /* ignore */ }
    })
    es.addEventListener('status', (ev) => {
      try {
        const data = JSON.parse((ev as MessageEvent).data)
        if (data.status !== 'processing') done(data.status, data.error)
      } catch { /* ignore */ }
    })
    es.onerror = () => {
      clearTimeout(timer)
      es.close()
      resolve(null)
    }
  })
}

export default function GenerateProposal() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const templateIdParam = searchParams.get('template_id')
  const analyzeRequirements = useAnalyzeRequirements()
  const generate = useGenerateProposal()
  const isViewer = useAppSelector((state) => state.auth.user?.role === 'viewer')

  const { data: templateData } = useQuery({
    queryKey: ['template', templateIdParam],
    queryFn: () => templatesApi.get(templateIdParam!),
    enabled: !!templateIdParam,
  })

  const activeTemplate = templateData?.data

  const [step, setStep] = useState<'select' | 'input' | 'review' | 'prepare' | 'generating'>('select')
  const [path, setPath] = useState<'manual' | 'rfp'>('manual')

  const [clientInput, setClientInput] = useState('')
  const [domain, setDomain] = useState('')
  const [projectType, setProjectType] = useState('')
  const [manualProjectId, setManualProjectId] = useState('')

  const [selectedProjectId, setSelectedProjectId] = useState('')
  const [rfpDoc, setRfpDoc] = useState<RfpDocument | null>(null)

  const [analysis, setAnalysis] = useState<GenerationAnalysis | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [isUploading, setIsUploading] = useState(false)

  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: () => projectsApi.list(0, 100),
  })

  const projects = projectsQuery.data?.data?.items ?? []

  const existingRfpsQuery = useQuery({
    queryKey: ['rfps', selectedProjectId],
    queryFn: () => rfpApi.list(selectedProjectId),
    enabled: path === 'rfp' && !!selectedProjectId,
  })

  useEffect(() => {
    if (existingRfpsQuery.data?.data?.length && !rfpDoc) {
      const sorted = [...existingRfpsQuery.data.data].sort(
        (a, b) => new Date(b.created_at ?? 0).getTime() - new Date(a.created_at ?? 0).getTime()
      )
      setRfpDoc(sorted[0])
    }
  }, [existingRfpsQuery.data, rfpDoc])

  const isManual = analysis?.source === 'manual'
  const manualAnalysis = analysis as RequirementAnalysis | null
  const rfpAnalysis = analysis as RfpAnalysis | null

  const confidence = analysis?.confidence_summary

  const answeredCount = useMemo(
    () => Object.values(answers).filter((v) => v.trim()).length,
    [answers]
  )

  const intelligence = analysis?.intelligence ?? null
  const decisionProjectId = selectedProjectId || manualProjectId || analysis?.normalized_context?.project_id || null
  const decisionRfpId = rfpAnalysis?.rfp_id || analysis?.normalized_context?.rfp_id || null
  const readinessState = analysis?.intelligence?.readiness?.state ?? analysis?.normalized_context?.readiness?.state

  const handleIntelligenceUpdate = (next: OpportunityIntelligence) => {
    setAnalysis((prev) => {
      if (!prev) return prev
      return {
        ...prev,
        intelligence: next,
        normalized_context: { ...prev.normalized_context, readiness: next.readiness },
      }
    })
  }

  const resetFlow = () => {
    setStep('select')
    setPath('manual')
    setAnalysis(null)
    setAnswers({})
    setError('')
    setClientInput('')
    setDomain('')
    setProjectType('')
    setManualProjectId('')
    setSelectedProjectId('')
    setRfpDoc(null)
  }

  const handleManualAnalyze = async () => {
    if (!clientInput.trim()) return
    setError('')
    try {
      const res = await analyzeRequirements.mutateAsync({
        client_input: clientInput,
        domain: domain || undefined,
        project_type: projectType || undefined,
      })
      setAnalysis(res.data)
      setStep('review')
    } catch (err: unknown) {
      setError(errorMessage(err))
    }
  }

  const handleRfpUploadAndAnalyze = async (file?: File) => {
    if (!selectedProjectId) {
      setError('Select a project first')
      return
    }
    setError('')
    if (file) {
      setIsUploading(true)
      try {
        const upload = await rfpApi.upload(selectedProjectId, file)
        const uploadKeys = Object.keys(upload.data as unknown as Record<string, unknown>)
        const uploadData = upload.data as unknown as Record<string, unknown>
        setRfpDoc(upload.data)
        await analyzeRfp(selectedProjectId, upload.data._id)
      } catch (err: unknown) {
        setError(errorMessage(err))
      } finally {
        setIsUploading(false)
      }
      return
    }
    if (!rfpDoc) {
      setError('Upload an RFP first')
      return
    }
    await analyzeRfp(selectedProjectId, rfpDoc._id)
  }

  const analyzeRfp = async (projectId: string, rfpId?: string) => {
    try {
      const res = await rfpApi.analyze(projectId, rfpId)
      setAnalysis(res.data)
      setStep('review')
    } catch (err: unknown) {
      setError(errorMessage(err))
    }
  }

  const handleGenerate = async () => {
    if (!analysis) return
    setError('')
    if (readinessState === 'blocked') {
      setError('Generation is blocked. Return to review and resolve the blocking issues first.')
      return
    }
    setStep('generating')
    try {
      const nc = analysis.normalized_context
      const answered = Object.fromEntries(
        Object.entries(answers).filter(([, v]) => v.trim())
      )
      const requirements = { ...nc.requirements, ...answered }
      const context = {
        ...nc,
        requirements,
        client_input: appendClarifications(nc.client_input, answered),
      }
      const result = await generate.mutateAsync({
        data: {
          client_input: context.client_input,
          domain: nc.domain ?? undefined,
          project_type: nc.project_type ?? undefined,
          project_id: nc.project_id ?? undefined,
          template_id: templateIdParam ?? undefined,
          normalized_context: context,
        },
        idempotencyKey: crypto.randomUUID(),
      })
      const id = result.data._id
      const deadline = Date.now() + 15 * 60 * 1000

      let outcome = await waitForGeneration(id, 15 * 60 * 1000)
      if (!outcome) {
        while (Date.now() < deadline) {
          const p = await proposalsApi.get(id)
          const status = p.data.status
          if (status !== 'processing') {
            outcome = {
              status,
              error: p.data.error ?? undefined,
            }
            break
          }
          await new Promise((r) => setTimeout(r, 3000))
        }
      }
      if (!outcome || outcome.status === 'processing') {
        throw new Error('Generation timed out after 15 minutes')
      }
      if (outcome.status === 'error') {
        throw new Error(outcome.error || 'Generation failed')
      }
      navigate(`/proposals/${id}`)
    } catch (err: unknown) {
      setError(errorMessage(err))
      setStep('prepare')
    }
  }

  const renderConfidenceBadges = () => (
    <div className="flex flex-wrap gap-2">
      {confidence ? (
        <>
          <Badge variant="success">Stated: {confidence.explicit}</Badge>
          <Badge variant="warning">Inferred: {confidence.inferred}</Badge>
          <Badge variant="destructive">Missing: {confidence.missing}</Badge>
        </>
      ) : null}
    </div>
  )

  const renderMissingQuestions = () => {
    const questions = analysis?.missing_information ?? []
    if (!questions.length) {
      return <p className="text-sm text-gray-600">No missing information detected.</p>
    }
    return (
      <div className="space-y-4">
        {questions.map((q: MissingInfoQuestion) => (
          <div key={q.id} className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="text-sm font-medium">{q.question}</span>
              <Badge variant={q.priority === 'high' ? 'destructive' : 'warning'}>{q.priority}</Badge>
            </div>
            <p className="text-xs text-gray-500">{q.reason}</p>
            <textarea
              className="w-full min-h-[64px] rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-y"
              placeholder="Type your answer..."
              value={answers[q.field] ?? ''}
              onChange={(e) => setAnswers((prev) => ({ ...prev, [q.field]: e.target.value }))}
            />
          </div>
        ))}
      </div>
    )
  }

  const renderConflicts = () => {
    const conflicts = analysis?.conflicts ?? []
    if (!conflicts.length) {
      return <p className="text-sm text-emerald-700">No conflicts detected.</p>
    }
    return (
      <ul className="space-y-2">
        {conflicts.map((c: RequirementConflict, i: number) => (
          <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
            <AlertTriangle className={`h-4 w-4 mt-0.5 shrink-0 ${c.severity === 'high' ? 'text-red-500' : 'text-amber-500'}`} />
            <span>{c.description}</span>
          </li>
        ))}
      </ul>
    )
  }

  const renderRecommendations = () => {
    const recs = analysis?.recommendations ?? []
    if (!recs.length) return null
    return (
      <div className="rounded-lg border border-blue-100 bg-blue-50 p-4">
        <p className="text-sm font-semibold text-blue-800 mb-1">Recommendations</p>
        <ul className="space-y-1">
          {recs.map((r, i) => (
            <li key={i} className="text-sm text-blue-700 flex items-start gap-1.5">
              <CheckCircle2 className="h-4 w-4 mt-0.5 shrink-0" />
              <span>{r}</span>
            </li>
          ))}
        </ul>
      </div>
    )
  }

  const renderReview = () => {
    if (!analysis) return null
    if (!analysis.requirements || !analysis.normalized_context) {
      return (
        <Card>
          <CardContent className="py-8 text-center text-sm text-red-600">
            Analysis response is missing required fields. Check the browser console for details.
          </CardContent>
        </Card>
      )
    }
    const reqs = analysis.requirements
    const coreFeatures = Array.isArray(reqs.core_features) ? reqs.core_features : []
    return (
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-xl">
              <Badge variant={isManual ? 'secondary' : 'success'}>
                {isManual ? 'Manual requirements' : 'RFP document'}
              </Badge>
              {rfpAnalysis?.filename || String(manualAnalysis?.requirements.project_name || '') || 'Requirement analysis'}
            </CardTitle>
            <CardDescription>
              AI-extracted requirements reviewed before generation. Anything marked
              <span className="font-medium"> Missing</span> will be assumed unless you answer below.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {renderConfidenceBadges()}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Field label="Domain" value={(reqs.domain as string) || 'custom'} />
              <Field label="Project type" value={(reqs.project_type as string) || 'web_app'} />
              <Field label="Timeline" value={(reqs.timeline_constraint as string) || 'not stated'} />
              <Field label="Budget" value={(reqs.budget_range as string) || 'not stated'} />
              <Field label="Target audience" value={(reqs.target_audience as string) || 'not stated'} />
            </div>
            <div className="space-y-1">
              <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">Description</p>
              <p className="text-sm text-gray-800">{(reqs.description as string) || 'Not provided'}</p>
            </div>
            {coreFeatures.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">Core features</p>
                <div className="flex flex-wrap gap-2">
                  {coreFeatures.slice(0, 12).map((f, i) => (
                    <Badge key={i} variant="outline">{String(f)}</Badge>
                  ))}
                </div>
              </div>
            )}
            {rfpAnalysis?.compliance_matrix?.summary ? (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">Compliance coverage</p>
                <div className="flex flex-wrap gap-2">
                  <Badge variant="success">Covered: {rfpAnalysis.compliance_matrix.summary.covered}</Badge>
                  <Badge variant="warning">Partial: {rfpAnalysis.compliance_matrix.summary.partial}</Badge>
                  <Badge variant="destructive">Not covered: {rfpAnalysis.compliance_matrix.summary.not_covered}</Badge>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Conflicts & risks</CardTitle>
          </CardHeader>
          <CardContent>{renderConflicts()}</CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Missing information</CardTitle>
            <CardDescription>
              Optional but improves grounding. {answeredCount} answered.
            </CardDescription>
          </CardHeader>
          <CardContent>{renderMissingQuestions()}</CardContent>
        </Card>

        {renderRecommendations()}

        {intelligence && (
          <OpportunityIntelligenceReview
            intelligence={intelligence}
            projectId={decisionProjectId}
            rfpId={decisionRfpId}
            source={analysis.source}
            clientInput={analysis.normalized_context.client_input}
            readOnly={isViewer}
            onIntelligenceUpdate={handleIntelligenceUpdate}
            onContinue={() => setStep('prepare')}
          />
        )}

        <div className="flex items-center justify-between">
          <Button variant="ghost" onClick={() => setStep('input')}>
            <ArrowLeft className="h-4 w-4 mr-2" /> Back
          </Button>
          {!intelligence && (
            <Button onClick={() => setStep('prepare')} size="lg">
              Continue to Proposal Preparation <Sparkles className="h-4 w-4 ml-2" />
            </Button>
          )}
        </div>
      </div>
    )
  }

  const renderPrepare = () => {
    if (!analysis) return null
    const nc = analysis.normalized_context
    const readiness = intelligence?.readiness ?? nc.readiness ?? null
    const blocked = readiness?.state === 'blocked'
    const warningState = readiness?.state === 'ready_with_warnings'
    return (
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle className="text-xl flex items-center gap-2">
              <CheckCircle2 className="h-6 w-6 text-emerald-600" /> Proposal Preparation
            </CardTitle>
            <CardDescription>
              Your review-approved context will drive generation. The same pipeline
              (requirement grounding → business engines → RAG → writer → reviewer) is used
              regardless of whether you started from manual input or an RFP.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {activeTemplate && (
              <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm text-blue-800">
                Using template: <strong>{activeTemplate.name}</strong> ({activeTemplate.section_order.length} sections, v{activeTemplate.version})
              </div>
            )}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
              <div>
                <p className="text-xs font-semibold uppercase text-gray-500">Source</p>
                <p className="capitalize">{nc.source === 'rfp' ? 'RFP document' : 'Manual requirements'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase text-gray-500">Domain</p>
                <p>{nc.domain || 'custom'}</p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase text-gray-500">Project type</p>
                <p>{nc.project_type || 'web_app'}</p>
              </div>
            </div>
            {renderConfidenceBadges()}
            {analysis.conflicts.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
                {analysis.conflicts.length} risk{analysis.conflicts.length > 1 ? 's' : ''} flagged above — review them
                before generating.
              </div>
            )}
            {answeredCount > 0 && (
              <p className="text-sm text-emerald-700">
                {answeredCount} clarification{answeredCount > 1 ? 's' : ''} answered and will be merged into the context.
              </p>
            )}
            {readiness?.state === 'ready' && (
              <p className="text-sm text-emerald-700">
                Readiness: ready — all critical requirements are addressed.
              </p>
            )}
            {warningState && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">
                <p className="font-medium mb-1">Some areas need attention — you can still generate the proposal.</p>
                <p className="mb-1">The AI will use reasonable assumptions where company knowledge does not explicitly confirm a requirement. Review flagged items before final submission.</p>
                {(readiness?.warnings ?? []).length > 0 && (
                  <ul className="mt-1 list-disc ml-4">
                    {readiness.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            {blocked && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                Readiness: blocked. Return to review and resolve the issues to generate.
                {(readiness?.blocking ?? []).length > 0 && (
                  <ul className="mt-1 list-disc ml-4">
                    {readiness.blocking.map((b, i) => (
                      <li key={i}>{b}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <div className="flex items-center justify-between">
          <Button variant="ghost" onClick={() => setStep('review')}>
            <ArrowLeft className="h-4 w-4 mr-2" /> Back to review
          </Button>
          <Button onClick={handleGenerate} size="lg" disabled={blocked}>
            <Sparkles className="h-5 w-5 mr-2" /> Generate Proposal
          </Button>
        </div>
      </div>
    )
  }

  const renderSelect = () => (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
      <button
        type="button"
        onClick={() => { setPath('manual'); setStep('input') }}
        className="group rounded-xl border-2 border-gray-200 p-6 text-left hover:border-blue-500 hover:shadow-md transition"
      >
        <div className="flex items-center gap-3 mb-3">
          <div className="rounded-lg bg-blue-50 p-2.5">
            <PenLine className="h-6 w-6 text-blue-600" />
          </div>
          <h3 className="text-lg font-semibold">Describe requirements manually</h3>
        </div>
        <p className="text-sm text-gray-600">
          Type a project description. We analyze it, surface missing info and risks,
          and turn it into a grounded proposal.
        </p>
      </button>

      <button
        type="button"
        onClick={() => { setPath('rfp'); setStep('input') }}
        className="group rounded-xl border-2 border-gray-200 p-6 text-left hover:border-blue-500 hover:shadow-md transition"
      >
        <div className="flex items-center gap-3 mb-3">
          <div className="rounded-lg bg-emerald-50 p-2.5">
            <FileText className="h-6 w-6 text-emerald-600" />
          </div>
          <h3 className="text-lg font-semibold">Generate from an RFP document</h3>
        </div>
        <p className="text-sm text-gray-600">
          Upload an RFP against a project. We extract requirements, build a compliance
          matrix, and generate a compliant proposal.
        </p>
      </button>
    </div>
  )

  const renderManualInput = () => (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-xl">
          <PenLine className="h-5 w-5 text-blue-600" /> Describe your project
        </CardTitle>
        <CardDescription>
          Our AI analyzes your requirements first — you review the analysis and fill gaps
          before anything is generated.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <div className="space-y-5">
          <div className="space-y-2">
            <label className="text-sm font-medium">Project Description *</label>
            <textarea
              className="w-full min-h-[200px] rounded-lg border border-gray-300 bg-white p-3 text-sm text-gray-900 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none resize-y"
              placeholder="Describe your project, goals, target audience, key features, timeline, and any other relevant details..."
              value={clientInput}
              onChange={(e) => setClientInput(e.target.value)}
            />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="space-y-2">
              <label className="text-sm font-medium">Industry / Domain</label>
              <select
                className="w-full rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
              >
                {DOMAINS.map((d) => (
                  <option key={d.value} value={d.value} className="text-gray-900">{d.label}</option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Project Type</label>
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
            <div className="space-y-2">
              <label className="text-sm font-medium">
                Project <span className="text-muted-foreground">(optional — needed to save intelligence decisions)</span>
              </label>
              {projectsQuery.isLoading ? (
                <p className="text-sm text-gray-500">Loading projects...</p>
              ) : (
                <select
                  className="w-full rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
                  value={manualProjectId}
                  onChange={(e) => setManualProjectId(e.target.value)}
                >
                  <option value="">No project</option>
                  {projects.map((p) => (
                    <option key={p._id} value={p._id} className="text-gray-900">{p.name}</option>
                  ))}
                </select>
              )}
            </div>
          </div>
          <div className="flex items-center justify-between">
            <Button variant="ghost" onClick={resetFlow}>
              <ArrowLeft className="h-4 w-4 mr-2" /> Choose another path
            </Button>
            <Button onClick={handleManualAnalyze} disabled={!clientInput.trim() || analyzeRequirements.isPending} size="lg">
              {analyzeRequirements.isPending ? (
                <><Loader2 className="h-5 w-5 mr-2 animate-spin" /> Analyzing...</>
              ) : (
                <>Analyze requirements <Sparkles className="h-4 w-4 ml-2" /></>
              )}
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  )

  const renderRfpInput = () => (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2 text-xl">
          <FileText className="h-5 w-5 text-emerald-600" /> Upload an RFP
        </CardTitle>
        <CardDescription>
          RFP files are stored against a project, extracted into requirements + a compliance
          matrix, then analyzed for risks and gaps before generation.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="space-y-2">
          <label className="text-sm font-medium">Project *</label>
          {projectsQuery.isLoading ? (
            <p className="text-sm text-gray-500">Loading projects...</p>
          ) : (
            <select
              className="w-full rounded-lg border border-gray-300 bg-white p-2.5 text-sm text-gray-900 outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500"
              value={selectedProjectId}
              onChange={(e) => { setSelectedProjectId(e.target.value); setRfpDoc(null) }}
            >
              <option value="">Select a project</option>
              {projects.map((p) => (
                <option key={p._id} value={p._id} className="text-gray-900">{p.name}</option>
              ))}
            </select>
          )}
        </div>

        <div className="space-y-2">
          <label className="text-sm font-medium">RFP file (.pdf, .docx, .txt, .md)</label>
          <input
            type="file"
            accept=".pdf,.docx,.txt,.md"
            className="block w-full text-sm text-gray-700 file:mr-3 file:rounded-lg file:border-0 file:bg-emerald-50 file:px-4 file:py-2 file:text-sm file:font-medium file:text-emerald-700 hover:file:bg-emerald-100"
            onChange={async (e) => {
              const file = e.target.files?.[0]
              if (file) await handleRfpUploadAndAnalyze(file)
            }}
          />
          {rfpDoc?.filename && (
            <p className="text-sm text-emerald-700">Uploaded: {rfpDoc.filename} — ready to analyze.</p>
          )}
        </div>

        <div className="flex items-center justify-between">
          <Button variant="ghost" onClick={resetFlow}>
            <ArrowLeft className="h-4 w-4 mr-2" /> Choose another path
          </Button>
          <Button
            onClick={() => handleRfpUploadAndAnalyze()}
            disabled={!selectedProjectId || !rfpDoc || isUploading || projectsQuery.isLoading}
            size="lg"
          >
            {isUploading ? (
              <><Loader2 className="h-5 w-5 mr-2 animate-spin" /> Uploading...</>
            ) : (
              <>Analyze RFP <Sparkles className="h-4 w-4 ml-2" /></>
            )}
          </Button>
        </div>
      </CardContent>
    </Card>
  )

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <Button variant="ghost" onClick={() => navigate('/dashboard')} className="mb-2">
        <ArrowLeft className="h-4 w-4 mr-2" /> Back to Dashboard
      </Button>

      <div className="flex items-center gap-2 mb-2">
        <Sparkles className="h-6 w-6 text-blue-600" />
        <h1 className="text-2xl font-bold">Generate Proposal</h1>
      </div>

      {step === 'generating' ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-16 text-center">
            <Loader2 className="h-10 w-10 animate-spin text-blue-600 mb-4" />
            <p className="text-lg font-semibold">Generating proposal...</p>
            <p className="text-sm text-gray-500 mt-1">This can take a few minutes. We will take you to the result when ready.</p>
          </CardContent>
        </Card>
      ) : (
        <>
          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>
          )}
          {step === 'select' && renderSelect()}
          {step === 'input' && path === 'manual' && renderManualInput()}
          {step === 'input' && path === 'rfp' && renderRfpInput()}
          {step === 'review' && renderReview()}
          {step === 'prepare' && renderPrepare()}
        </>
      )}
    </div>
  )
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-gray-200 p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-gray-500">{label}</p>
      <p className="text-sm text-gray-900 capitalize">{value}</p>
    </div>
  )
}

function errorMessage(err: unknown): string {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (detail && typeof detail === 'object') {
    const blocking = (detail as { blocking?: unknown }).blocking
    if (Array.isArray(blocking) && blocking.length) {
      return `Generation is blocked: ${blocking.join('; ')}`
    }
    if ((detail as { code?: string }).code === 'generation_blocked') {
      return 'Generation is blocked by unresolved intelligence requirements.'
    }
    return JSON.stringify(detail)
  }
  return (typeof detail === 'string' ? detail : undefined) || (err as Error)?.message || 'Something went wrong'
}
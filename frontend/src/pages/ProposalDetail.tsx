import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useParams, useNavigate, useSearchParams } from 'react-router-dom'
import DOMPurify from 'dompurify'
import { useQueryClient } from '@tanstack/react-query'
import { useProposal } from '../hooks/useProposals'
import { useExportProposal } from '../hooks/useExportProposal'
import { useToast } from '../hooks/useToast'
import { proposalsApi } from '../api/proposals'
import { waitForProposalGeneration } from '../lib/generationStream'
import { Toast } from '../components/ui/Toast'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { ArrowLeft, FileText, Download, FileDown, AlertTriangle, PenSquare, Loader2, Columns2, BookOpenCheck, Eye, ChevronDown } from 'lucide-react'
import { ProposalPreview } from '../components/proposal-editor/ProposalPreview'
import VersionHistory from '../components/proposal/VersionHistory'
import StatusControl from '../components/proposal/StatusControl'
import OutcomeControl from '../components/proposal/OutcomeControl'
import ProposalSectionBody from '../components/proposal/ProposalSectionBody'
import CommentsPanel from '../components/proposal/CommentsPanel'
import SharePanel from '../components/proposal/SharePanel'

const ProposalEditor = lazy(() => import('./ProposalEditor'))

const STATUS_COLORS: Record<string, string> = {
  draft: 'border-border bg-muted text-muted-foreground',
  generating: 'border-amber-500/25 bg-amber-500/15 text-amber-800 dark:text-amber-300',
  processing: 'border-amber-500/25 bg-amber-500/15 text-amber-800 dark:text-amber-300',
  review: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300',
  approved: 'border-emerald-500/25 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  rejected: 'border-destructive/25 bg-destructive/15 text-destructive',
  sent: 'border-purple-500/25 bg-purple-500/15 text-purple-700 dark:text-purple-300',
  error: 'border-destructive/25 bg-destructive/15 text-destructive',
}

const CANONICAL_SECTION_ORDER: Record<string, number> = {
  about_company: 1,
  executive_summary: 2,
  client_understanding: 3,
  proposed_solution: 4,
  requirement_analysis: 5,
  module_breakdown: 6,
  technology_stack: 7,
  methodology: 8,
  timeline: 9,
  deliverables: 10,
  pricing: 11,
  custom_development_charges: 12,
  sla: 13,
  support: 14,
  security: 15,
  terms: 16,
  case_studies: 17,
  team: 18,
  conclusion: 19,
}

const SECTION_LABELS: Record<string, string> = {
  about_company: 'About Us',
  executive_summary: 'Executive Summary',
  client_understanding: 'Client Understanding',
  proposed_solution: 'Proposed Solution',
  requirement_analysis: 'Requirement Analysis',
  module_breakdown: 'Module Breakdown',
  technology_stack: 'Technology Stack',
  methodology: 'Methodology',
  timeline: 'Timeline',
  deliverables: 'Deliverables',
  pricing: 'Investment',
  custom_development_charges: 'Custom Development Charges',
  sla: 'Service Level Agreement & AMC Framework',
  support: 'Support Plan',
  security: 'Security',
  terms: 'Terms, Governance & Declaration',
  case_studies: 'Case Studies',
  team: 'Team',
  conclusion: 'Conclusion',
}

function SVGInline({ svg }: { svg: string }) {
  if (!svg) return null
  const cleanSvg = DOMPurify.sanitize(svg, { USE_PROFILES: { svg: true, svgFilters: true } })
  return <div className="my-4 flex justify-center" dangerouslySetInnerHTML={{ __html: cleanSvg }} />
}

export default function ProposalDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const queryClient = useQueryClient()
  const isSplitEdit = searchParams.get('mode') === 'edit'
  const sectionParam = searchParams.get('section') || undefined
  const { data, isLoading, error } = useProposal(id!)
  const { exportProposal, exporting, exportError, setExportError } = useExportProposal()
  const { toasts, addToast, removeToast } = useToast()
  const [retrying, setRetrying] = useState(false)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [exportMenuOpen, setExportMenuOpen] = useState(false)
  const exportMenuRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!exportMenuOpen) return
    const handleMouseDown = (e: MouseEvent) => {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target as Node)) {
        setExportMenuOpen(false)
      }
    }
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setExportMenuOpen(false)
    }
    document.addEventListener('mousedown', handleMouseDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleMouseDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [exportMenuOpen])

  const switchMode = (mode: 'view' | 'edit', sectionKey?: string) => {
    const next = new URLSearchParams(searchParams)
    if (mode === 'view') {
      next.delete('mode')
      next.delete('section')
      queryClient.invalidateQueries({ queryKey: ['proposal', id] })
    } else {
      next.set('mode', 'edit')
      if (sectionKey) next.set('section', sectionKey)
      else next.delete('section')
    }
    setSearchParams(next, { replace: true })
  }

  const proposal = data?.data
  const sections = proposal?.sections || {}
  const isErrorProposal = proposal?.status === 'error'

  const handleExport = async (fmt: 'html' | 'pdf' | 'docx' | 'pptx') => {
    try {
      await exportProposal(id!, fmt, proposal?.title)
    } catch (err) {
      addToast((err as Error)?.message || 'Export failed')
    }
  }

  const handleRetry = async () => {
    if (retrying) return
    if (!proposal?.client_input) {
      addToast('Cannot retry: original input not available')
      return
    }
    setRetrying(true)
    try {
      const result = await proposalsApi.generate(
        {
          client_input: proposal.client_input,
          project_id: proposal.project_id ?? undefined,
          client_id: proposal.client_id ?? undefined,
          domain: proposal.domain ?? undefined,
          project_type: proposal.project_type ?? undefined,
        },
        crypto.randomUUID(),
      )
      const newId = result.data._id
      await waitForProposalGeneration(newId, 15 * 60 * 1000)
      navigate(`/proposals/${newId}`)
    } catch (err) {
      addToast((err as Error)?.message || 'Retry failed')
      setRetrying(false)
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-64" />
      </div>
    )
  }

  if (!proposal || error) {
    return (
      <div className="text-center py-20">
        <p className="text-gray-500 text-lg">Proposal not found</p>
        <Button variant="outline" onClick={() => navigate('/history')} className="mt-4">
          View All Proposals
        </Button>
      </div>
    )
  }

  if (isErrorProposal) {
    return (
      <div className="max-w-4xl mx-auto space-y-6">
        {toasts.map((t) => (
          <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
        ))}
        <div className="flex items-center gap-3">
          <Button variant="ghost" onClick={() => navigate('/history')}>
            <ArrowLeft className="h-4 w-4 mr-2" /> Back
          </Button>
          <h1 className="text-2xl font-bold">{proposal.title}</h1>
        </div>
        <div className="bg-red-50 border border-red-300 rounded-lg p-6 text-center">
          <AlertTriangle className="h-12 w-12 text-red-500 mx-auto mb-3" />
          <h2 className="text-xl font-bold text-red-700 mb-2">Generation Failed</h2>
          <p className="text-red-600 mb-4">
            {proposal.error || 'The proposal could not be generated. Please try again.'}
          </p>
          <Button variant="outline" onClick={handleRetry} disabled={retrying}>
            {retrying ? (
              <><Loader2 className="h-4 w-4 mr-1 animate-spin" /> Generating...</>
            ) : (
              'Try Again'
            )}
          </Button>
        </div>
      </div>
    )
  }

  if (isSplitEdit) {
    return (
      <div className="flex flex-col h-[calc(100vh-5rem)] space-y-3">
        {toasts.map((t) => (
          <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
        ))}
        <div className="flex flex-wrap items-center justify-between gap-2 px-1">
          <div className="flex items-center gap-2">
            <Button variant="ghost" size="sm" onClick={() => navigate('/history')}>
              <ArrowLeft className="h-4 w-4 mr-1.5" /> Back
            </Button>
            <Button variant="outline" size="sm" onClick={() => switchMode('view')}>
              <BookOpenCheck className="h-4 w-4 mr-1.5" /> Reader &amp; Collaboration
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusControl proposalId={id!} status={proposal.status} />
            <Button variant="outline" size="sm" onClick={() => handleExport('pdf')} disabled={exporting === 'pdf'}>
              <Download className="h-4 w-4 mr-1" /> PDF
            </Button>
            <Button variant="outline" size="sm" onClick={() => handleExport('docx')} disabled={exporting === 'docx'}>
              <FileDown className="h-4 w-4 mr-1" /> DOCX
            </Button>
          </div>
        </div>
        <div className="flex-1 min-h-0 rounded-lg border bg-background overflow-hidden">
          <Suspense fallback={<Skeleton className="h-full w-full" />}>
            <ProposalEditor
              proposalId={id}
              defaultSplitPane
              initialSectionKey={sectionParam}
              onExportPdf={() => handleExport('pdf')}
              exportingPdf={exporting === 'pdf'}
            />
          </Suspense>
        </div>
      </div>
    )
  }

  const diagramData = (sections as Record<string, unknown>)['diagram_data'] as Record<string, string> | undefined
  const pricingSection = (sections as Record<string, unknown>)['pricing'] as Record<string, unknown> | undefined
  const currency = typeof pricingSection?.currency === 'string' ? pricingSection.currency : 'INR'

  const displaySections = Object.entries(sections)
    .filter(([key]) => !['metadata', 'cover_page', 'table_of_contents', 'diagram_data', 'system_architecture'].includes(key))
    .sort(([a], [b]) => (CANONICAL_SECTION_ORDER[a] ?? 99) - (CANONICAL_SECTION_ORDER[b] ?? 99))

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}

      <div className="flex items-center justify-between flex-wrap gap-4">
        <div className="flex items-center gap-3">
          <Button variant="ghost" onClick={() => navigate('/history')}>
            <ArrowLeft className="h-4 w-4 mr-2" /> Back
          </Button>
          <div>
            <h1 className="text-2xl font-bold">{proposal.title}</h1>
            <p className="text-sm text-gray-500">
              v{proposal.version} &middot; {new Date(proposal.created_at).toLocaleDateString()}
            </p>
          </div>
        </div>
        <Badge className={STATUS_COLORS[proposal.status] || ''}>
          {proposal.status}
        </Badge>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border/75 bg-card/85 px-3.5 py-2 text-card-foreground backdrop-blur-xl">
        <div className="flex flex-wrap items-center gap-3">
          <StatusControl proposalId={id!} status={proposal.status} />
          <span className="hidden sm:inline-block h-4 w-px bg-border" aria-hidden="true" />
          <OutcomeControl proposalId={id!} outcome={proposal.outcome || 'pending'} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => setPreviewOpen(true)}>
            <Eye className="h-4 w-4 mr-1" /> A4 Preview
          </Button>
          <Button variant="default" size="sm" onClick={() => switchMode('edit')}>
            <Columns2 className="h-4 w-4 mr-1" /> Split-Pane Editor
          </Button>
          <div className="relative" ref={exportMenuRef}>
            <Button
              variant="outline"
              size="sm"
              aria-haspopup="menu"
              aria-expanded={exportMenuOpen}
              onClick={() => setExportMenuOpen((prev) => !prev)}
              disabled={Boolean(exporting)}
            >
              <Download className="h-4 w-4 mr-1" />
              {exporting ? `Exporting ${exporting.toUpperCase()}...` : 'Export'}
              <ChevronDown className="h-3.5 w-3.5 ml-1" />
            </Button>
            {exportMenuOpen && (
              <div
                role="menu"
                aria-label="Export options"
                className="absolute right-0 mt-1.5 w-48 rounded-xl border border-border bg-popover text-popover-foreground py-1 shadow-lg z-30"
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportMenuOpen(false)
                    handleExport('pdf')
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-popover-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <Download className="h-3.5 w-3.5" /> PDF Document
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportMenuOpen(false)
                    handleExport('docx')
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-popover-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <FileDown className="h-3.5 w-3.5" /> Word (.docx)
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportMenuOpen(false)
                    handleExport('html')
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-popover-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <FileText className="h-3.5 w-3.5" /> HTML Document
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportMenuOpen(false)
                    handleExport('pptx')
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-popover-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <FileDown className="h-3.5 w-3.5" /> PowerPoint (.pptx)
                </button>
                <div className="my-1 border-t border-border/75" />
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setExportMenuOpen(false)
                    navigate(`/proposals/${id}/edit`)
                  }}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs font-medium text-popover-foreground hover:bg-accent hover:text-accent-foreground"
                >
                  <PenSquare className="h-3.5 w-3.5" /> Fullscreen Edit
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {exportError && (
        <div className="bg-destructive/10 border border-destructive/40 rounded-lg p-4 text-destructive text-sm">
          {exportError}
          <button onClick={() => setExportError(null)} className="ml-2 underline">Dismiss</button>
        </div>
      )}

      {diagramData && (
        <div className="space-y-8">
          {diagramData.workflow_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">Solution Workflow</h2>
              <SVGInline svg={diagramData.workflow_svg} />
            </div>
          )}
          {diagramData.architecture_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">System Architecture</h2>
              <SVGInline svg={diagramData.architecture_svg} />
            </div>
          )}
          {diagramData.timeline_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">Project Timeline</h2>
              <SVGInline svg={diagramData.timeline_svg} />
            </div>
          )}
        </div>
      )}

      <div className="space-y-8">
        {displaySections.length === 0 ? (
          <p className="text-gray-400 italic text-center py-10">No proposal content yet.</p>
        ) : (
          displaySections.map(([key, value]) => (
            <div key={key} className="bg-white rounded-lg border p-6">
              <div className="flex items-center justify-between border-b pb-2 mb-4">
                <h2 className="text-xl font-bold text-blue-700">
                  {SECTION_LABELS[key] || key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                </h2>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => switchMode('edit', key)}
                  aria-label={`Edit ${key.replace(/_/g, ' ')}`}
                >
                  <PenSquare className="h-3.5 w-3.5 mr-1" /> Edit
                </Button>
              </div>
              <ProposalSectionBody sectionKey={key} data={value} currency={currency} />
            </div>
          ))
        )}
      </div>

      <VersionHistory proposalId={id!} />
      <CommentsPanel proposalId={id!} />
      <SharePanel proposalId={id!} />

      <ProposalPreview
        proposalId={id!}
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        onEdit={() => {
          setPreviewOpen(false)
          switchMode('edit')
        }}
        onExportPdf={() => handleExport('pdf')}
        onExportDocx={() => handleExport('docx')}
        exporting={exporting}
      />
    </div>
  )
}

import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams, useNavigate, useSearchParams } from 'react-router-dom'
import { useAppSelector } from '../store/hooks'
import { proposalDocumentApi } from '../api/proposalDocument'
import { useExportProposal } from '../hooks/useExportProposal'
import type {
  DocumentResponse,
  ProposalSection,
  SaveStatus,
  DocumentUpdateRequest,
  AIEditOperation,
  AIEditResponse,
  AIEditStatus,
} from '../types/proposalDocument'
import { ProposalEditorToolbar } from '../components/proposal-editor/ProposalEditorToolbar'
import { ProposalSectionList } from '../components/proposal-editor/ProposalSectionList'
import { ProposalSectionEditor } from '../components/proposal-editor/ProposalSectionEditor'
import { ProposalPreview } from '../components/proposal-editor/ProposalPreview'
import { DesignPanel } from '../components/proposal-editor/customization/DesignPanel'
import { AIEditMenu, AIEditDialog, ToneInstructionInput } from '../components/proposal-editor/ai'
import { Toast } from '../components/ui/Toast'
import { useToast } from '../hooks/useToast'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import { ArrowLeft, RefreshCw } from 'lucide-react'

interface ProposalEditorProps {
  proposalId?: string
  defaultSplitPane?: boolean
  initialSectionKey?: string
  onExportPdf?: () => void
  exportingPdf?: boolean
}

export default function ProposalEditor({
  proposalId,
  defaultSplitPane = false,
  initialSectionKey,
  onExportPdf,
  exportingPdf,
}: ProposalEditorProps = {}) {
  const { id: routeId } = useParams<{ id: string }>()
  const [searchParams] = useSearchParams()
  const id = proposalId || routeId
  const sectionFromUrl = initialSectionKey || searchParams.get('section') || undefined
  const navigate = useNavigate()
  const user = useAppSelector((s) => s.auth.user)
  const isReadOnly = user?.role === 'viewer'
  const { exportProposal, exporting } = useExportProposal()

  const [document, setDocument] = useState<DocumentResponse | null>(null)
  const [sections, setSections] = useState<ProposalSection[]>([])
  const [selectedKey, setSelectedKey] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle')
  const [previewOpen, setPreviewOpen] = useState(false)
  const [splitPaneOpen, setSplitPaneOpen] = useState(defaultSplitPane)
  const [liveHtml, setLiveHtml] = useState('')
  const [liveLoading, setLiveLoading] = useState(false)
  const [previewRefreshTick, setPreviewRefreshTick] = useState(0)
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [designPanelOpen, setDesignPanelOpen] = useState(false)
  const { toasts, addToast, removeToast } = useToast()
  const documentRef = useRef<DocumentResponse | null>(null)
  const designDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Phase 11.5: AI editing state
  const [aiEditStatus, setAiEditStatus] = useState<AIEditStatus>('idle')
  const [aiEditResult, setAiEditResult] = useState<AIEditResponse | null>(null)
  const [aiEditError, setAiEditError] = useState<string | null>(null)
  const [aiToneInput, setAiToneInput] = useState(false)

  // Auto-close sidebar on small screens
  useEffect(() => {
    const mql = window.matchMedia('(max-width: 767px)')
    if (mql.matches) setSidebarOpen(false)
    const handler = (e: MediaQueryListEvent) => { if (e.matches) setSidebarOpen(false) }
    mql.addEventListener('change', handler)
    return () => mql.removeEventListener('change', handler)
  }, [])

  // Load document on mount
  useEffect(() => {
    if (!id) return
    setLoading(true)
    setError(null)

    proposalDocumentApi
      .getDocument(id)
      .then((res) => {
        const doc = res.data
        setDocument(doc)
        documentRef.current = doc
        setSections(doc.sections_typed)
        if (doc.sections_typed.length > 0) {
          const matched = sectionFromUrl
            ? doc.sections_typed.find((s) => s.key === sectionFromUrl)
            : undefined
          setSelectedKey(matched ? matched.key : doc.sections_typed[0].key)
        }
      })
      .catch((err) => {
        if (err.response?.status === 404) {
          setError('Proposal not found')
        } else if (err.response?.status === 403) {
          setError('Access denied')
        } else {
          setError(err.response?.data?.detail || 'Failed to load proposal')
        }
      })
      .finally(() => setLoading(false))
  }, [id])

  // Unsaved changes — warn on browser navigation
  useEffect(() => {
    if (!hasUnsavedChanges) return
    const handler = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [hasUnsavedChanges])

  // Load live split-pane HTML preview whenever opened or saved
  useEffect(() => {
    if (!splitPaneOpen || !id) return
    let active = true
    setLiveLoading(true)
    Promise.resolve(proposalDocumentApi.getPreview?.(id))
      .then((res) => {
        if (active && res && typeof res.data === 'string') {
          setLiveHtml(res.data)
        }
      })
      .catch(() => {
        /* Keep previous HTML if refresh fails temporarily */
      })
      .finally(() => {
        if (active) setLiveLoading(false)
      })
    return () => {
      active = false
    }
  }, [splitPaneOpen, id, previewRefreshTick])

  const handleExportPdf = useCallback(async () => {
    if (onExportPdf) {
      onExportPdf()
      return
    }
    if (!id) return
    try {
      await exportProposal(id, 'pdf', document?.title)
    } catch (err) {
      addToast((err as Error)?.message || 'PDF export failed', 'error')
    }
  }, [onExportPdf, id, exportProposal, document?.title, addToast])

  // Design customization update with debounce
  const handleDesignUpdate = useCallback(
    (patch: Record<string, unknown>) => {
      if (!id || isReadOnly) return
      setSaveStatus('saving')
      setHasUnsavedChanges(true)

      if (designDebounceRef.current) clearTimeout(designDebounceRef.current)
      designDebounceRef.current = setTimeout(() => {
        proposalDocumentApi
          .updateDocument(id, patch as DocumentUpdateRequest)
          .then((res) => {
            setDocument(res.data)
            documentRef.current = res.data
            setSections(res.data.sections_typed)
            setSaveStatus('saved')
            setHasUnsavedChanges(false)
            setPreviewRefreshTick((n) => n + 1)
            setTimeout(() => setSaveStatus('idle'), 2000)
          })
          .catch((err) => {
            setSaveStatus('error')
            addToast(err.response?.data?.detail || 'Failed to save design changes', 'error')
            setTimeout(() => setSaveStatus('idle'), 3000)
          })
      }, 800)
    },
    [id, isReadOnly, addToast],
  )

  // Cleanup debounce on unmount
  useEffect(() => {
    return () => {
      if (designDebounceRef.current) clearTimeout(designDebounceRef.current)
    }
  }, [])

  // Section content save (PATCH)
  const handleSectionSave = useCallback(
    (key: string, content: unknown) => {
      if (!id || isReadOnly) return
      setSaveStatus('saving')
      setHasUnsavedChanges(true)

      proposalDocumentApi
        .patchSection(id, key, { content })
        .then((res) => {
          setDocument(res.data)
          documentRef.current = res.data
          setSections(res.data.sections_typed)
          setSaveStatus('saved')
          setHasUnsavedChanges(false)
          setPreviewRefreshTick((n) => n + 1)
          setTimeout(() => setSaveStatus('idle'), 2000)
        })
        .catch((err) => {
          setSaveStatus('error')
          addToast(err.response?.data?.detail || 'Failed to save section', 'error')
          setTimeout(() => setSaveStatus('idle'), 3000)
        })
    },
    [id, isReadOnly, addToast],
  )

  // Document settings save (PUT)
  const handleDocumentUpdate = useCallback(
    (patch: DocumentUpdateRequest) => {
      if (!id || isReadOnly) return
      setSaveStatus('saving')
      setHasUnsavedChanges(true)

      proposalDocumentApi
        .updateDocument(id, patch)
        .then((res) => {
          setDocument(res.data)
          documentRef.current = res.data
          setSections(res.data.sections_typed)
          setSaveStatus('saved')
          setHasUnsavedChanges(false)
          setPreviewRefreshTick((n) => n + 1)
          setTimeout(() => setSaveStatus('idle'), 2000)
        })
        .catch((err) => {
          setSaveStatus('error')
          addToast(err.response?.data?.detail || 'Failed to save', 'error')
          setTimeout(() => setSaveStatus('idle'), 3000)
        })
    },
    [id, isReadOnly, addToast],
  )

  // Title change
  const handleTitleChange = useCallback(
    (title: string) => {
      handleDocumentUpdate({ title })
    },
    [handleDocumentUpdate],
  )

  // Visibility toggle
  const handleToggleVisibility = useCallback(
    (key: string, visible: boolean) => {
      if (!id || isReadOnly) return
      const currentSection = sections.find((s) => s.key === key)
      if (!currentSection) return

      handleDocumentUpdate({
        section_config: {
          [key]: { visible },
        },
      })

      setSections((prev) =>
        prev.map((s) => (s.key === key ? { ...s, visible } : s)),
      )
    },
    [id, isReadOnly, sections, handleDocumentUpdate],
  )

  // Page break toggle
  const handleTogglePageBreak = useCallback(
    (key: string, pageBreak: boolean) => {
      if (!id || isReadOnly) return
      handleDocumentUpdate({
        section_config: {
          [key]: { page_break: pageBreak },
        },
      })
    },
    [id, isReadOnly, handleDocumentUpdate],
  )

  // Reorder sections
  const handleReorder = useCallback(
    (newOrder: string[]) => {
      if (!id || isReadOnly) return
      setSaveStatus('saving')

      proposalDocumentApi
        .reorderSections(id, { order: newOrder })
        .then((res) => {
          setDocument(res.data)
          documentRef.current = res.data
          setSections(res.data.sections_typed)
          setSaveStatus('saved')
          setPreviewRefreshTick((n) => n + 1)
          setTimeout(() => setSaveStatus('idle'), 2000)
        })
        .catch((err) => {
          setSaveStatus('error')
          addToast(err.response?.data?.detail || 'Failed to reorder', 'error')
          setTimeout(() => setSaveStatus('idle'), 3000)
        })
    },
    [id, isReadOnly, addToast],
  )

  // Move section up/down (accessible reorder)
  const handleMoveSection = useCallback(
    (key: string, direction: 'up' | 'down') => {
      const currentOrder = sections.map((s) => s.key)
      const idx = currentOrder.indexOf(key)
      if (idx === -1) return
      const newIdx = direction === 'up' ? idx - 1 : idx + 1
      if (newIdx < 0 || newIdx >= currentOrder.length) return
      const newOrder = [...currentOrder]
      ;[newOrder[idx], newOrder[newIdx]] = [newOrder[newIdx], newOrder[idx]]
      handleReorder(newOrder)
    },
    [sections, handleReorder],
  )

  const selectedSection = sections.find((s) => s.key === selectedKey) || null

  // ---- Phase 11.5: AI editing handlers ------------------------------------

  const handleAIEdit = useCallback(
    (operation: AIEditOperation, instruction?: string) => {
      if (!id || !selectedKey || isReadOnly) return
      setAiEditStatus('generating')
      setAiEditResult(null)
      setAiEditError(null)
      setAiToneInput(false)

      proposalDocumentApi
        .aiEditSection(id, selectedKey, {
          operation,
          instruction: instruction || null,
        })
        .then((res) => {
          setAiEditResult(res.data)
          setAiEditStatus('result')
        })
        .catch((err) => {
          const msg = err.response?.data?.detail || 'AI editing failed. Please try again.'
          setAiEditError(msg)
          setAiEditStatus('error')
          addToast(msg, 'error')
        })
    },
    [id, selectedKey, isReadOnly, addToast],
  )

  const handleAIToneRequest = useCallback(() => {
    setAiToneInput(true)
  }, [])

  const handleAIToneSubmit = useCallback(
    (instruction: string) => {
      setAiToneInput(false)
      handleAIEdit('tone', instruction)
    },
    [handleAIEdit],
  )

  const handleAIToneCancel = useCallback(() => {
    setAiToneInput(false)
  }, [])

  const handleAIAccept = useCallback(
    (proposedContent: string) => {
      if (!id || !selectedKey) return
      setAiEditStatus('accepted')

      // Parse proposed content back to the appropriate structure
      let contentToSave: unknown = proposedContent
      const currentSection = sections.find((s) => s.key === selectedKey)
      if (currentSection && typeof currentSection.content === 'object' && currentSection.content !== null) {
        try {
          const parsed = JSON.parse(proposedContent)
          if (typeof parsed === 'object' && parsed !== null) {
            contentToSave = parsed
          }
        } catch {
          // Keep as string if not valid JSON
        }
      }

      proposalDocumentApi
        .patchSection(id, selectedKey, { content: contentToSave })
        .then((res) => {
          setDocument(res.data)
          documentRef.current = res.data
          setSections(res.data.sections_typed)
          setSaveStatus('saved')
          setHasUnsavedChanges(false)
          setAiEditResult(null)
          setAiEditStatus('idle')
          setPreviewRefreshTick((n) => n + 1)
          setTimeout(() => setSaveStatus('idle'), 2000)
          addToast('AI edit applied and saved', 'success')
        })
        .catch((err) => {
          setSaveStatus('error')
          setAiEditStatus('result')
          addToast(err.response?.data?.detail || 'Failed to save AI edit', 'error')
          setTimeout(() => setSaveStatus('idle'), 3000)
        })
    },
    [id, selectedKey, sections, addToast],
  )

  const handleAIReject = useCallback(() => {
    setAiEditResult(null)
    setAiEditStatus('idle')
    setAiEditError(null)
  }, [])

  // Clear AI state when switching sections
  useEffect(() => {
    setAiEditResult(null)
    setAiEditStatus('idle')
    setAiEditError(null)
    setAiToneInput(false)
  }, [selectedKey])

  if (loading) {
    return (
      <div className="h-full flex flex-col">
        <ProposalEditorToolbar
          title="Loading..."
          saveStatus="idle"
          version={0}
          isReadOnly
          onPreview={() => {}}
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
          designPanelOpen={designPanelOpen}
          onToggleDesignPanel={() => setDesignPanelOpen(!designPanelOpen)}
        />
        <div className="flex-1 flex">
          <div className="w-60 border-r bg-gray-50 p-3 space-y-2 hidden md:block">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-8 w-full" />
            ))}
          </div>
          <div className="flex-1 p-6 space-y-4">
            <Skeleton className="h-8 w-48" />
            <Skeleton className="h-64" />
          </div>
        </div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="h-full flex flex-col items-center justify-center gap-4">
        <p className="text-gray-500 text-lg">{error}</p>
        <Button variant="outline" onClick={() => navigate('/history')}>
          <ArrowLeft className="h-4 w-4 mr-2" /> Back to Proposals
        </Button>
      </div>
    )
  }

  if (!document) return null

  return (
    <div className="h-full flex flex-col">
      <a href="#editor-main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-white focus:px-4 focus:py-2 focus:shadow-md">
        Skip to editor
      </a>

      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}

      <ProposalEditorToolbar
        title={document.title}
        saveStatus={saveStatus}
        version={document.version}
        isReadOnly={isReadOnly}
        onPreview={() => setPreviewOpen(true)}
        onTitleChange={handleTitleChange}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        designPanelOpen={designPanelOpen}
        onToggleDesignPanel={() => setDesignPanelOpen(!designPanelOpen)}
        splitPaneOpen={splitPaneOpen}
        onToggleSplitPane={() => setSplitPaneOpen((prev) => !prev)}
        onExportPdf={handleExportPdf}
        exportingPdf={exportingPdf ?? exporting === 'pdf'}
      />

      <div className="flex-1 flex overflow-hidden">
        <div
          className={`
            ${sidebarOpen ? 'translate-x-0' : '-translate-x-full md:translate-x-0'}
            ${sidebarOpen ? 'w-60' : 'w-0 md:w-0'}
            transition-all duration-200 ease-in-out
            absolute md:relative z-40 h-full md:z-auto
          `}
          aria-hidden={!sidebarOpen}
        >
          <ProposalSectionList
            sections={sections}
            selectedKey={selectedKey}
            onSelect={(key) => {
              setSelectedKey(key)
              if (window.innerWidth < 768) setSidebarOpen(false)
            }}
            isReadOnly={isReadOnly}
          />
        </div>

        {sidebarOpen && (
          <div
            className="fixed inset-0 bg-black/20 z-30 md:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-hidden="true"
          />
        )}

        <main id="editor-main" className="flex-1 overflow-y-auto p-4 md:p-6" role="main">
          {selectedSection ? (
            <ProposalSectionEditor
              section={selectedSection}
              isReadOnly={isReadOnly}
              onSave={handleSectionSave}
              onToggleVisibility={!isReadOnly ? handleToggleVisibility : undefined}
              onTogglePageBreak={!isReadOnly ? handleTogglePageBreak : undefined}
            />
          ) : (
            <div className="text-center py-20 text-gray-400 italic">
              Select a section to begin editing
            </div>
          )}

          {/* AI Edit Menu + Actions */}
          {!isReadOnly && selectedSection && selectedSection.section_type !== 'diagram' && selectedSection.section_type !== 'system' && (
            <div className="flex items-center gap-2 mt-4">
              <AIEditMenu
                onAction={(op) => {
                  if (op === 'tone') {
                    handleAIToneRequest()
                  } else {
                    handleAIEdit(op)
                  }
                }}
                disabled={aiEditStatus === 'generating'}
              />
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleMoveSection(selectedSection.key, 'up')}
                disabled={sections[0]?.key === selectedSection.key}
                aria-label="Move section up"
              >
                ↑ Up
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleMoveSection(selectedSection.key, 'down')}
                disabled={sections[sections.length - 1]?.key === selectedSection.key}
                aria-label="Move section down"
              >
                ↓ Down
              </Button>
            </div>
          )}

          {/* Tone instruction input */}
          {aiToneInput && (
            <div className="mt-3">
              <ToneInstructionInput
                onSubmit={handleAIToneSubmit}
                onCancel={handleAIToneCancel}
              />
            </div>
          )}

          {/* AI Edit Loading State */}
          {aiEditStatus === 'generating' && (
            <div className="mt-4 flex items-center gap-2 text-sm text-blue-600" role="status" aria-label="AI generating">
              <Skeleton className="h-4 w-4 rounded-full" />
              <span>AI is generating a proposed change...</span>
            </div>
          )}

          {/* AI Edit Error */}
          {aiEditStatus === 'error' && aiEditError && (
            <div className="mt-4 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert">
              {aiEditError}
            </div>
          )}

          {/* AI Edit Result */}
          {aiEditStatus === 'result' && aiEditResult && (
            <div className="mt-4">
              <AIEditDialog
                result={aiEditResult}
                isApplying={false}
                onAccept={handleAIAccept}
                onReject={handleAIReject}
              />
            </div>
          )}
        </main>

        {designPanelOpen && (
          <div
            className={`
              ${designPanelOpen ? 'translate-x-0' : 'translate-x-full md:translate-x-0'}
              ${designPanelOpen ? 'w-80' : 'w-0 md:w-0'}
              transition-all duration-200 ease-in-out
              absolute right-0 md:relative z-40 h-full md:z-auto
            `}
            aria-hidden={!designPanelOpen}
          >
            <DesignPanel
              document={document.document}
              sections={sections}
              isReadOnly={isReadOnly}
              onUpdate={handleDesignUpdate}
            />
          </div>
        )}

        {designPanelOpen && (
          <div
            className="fixed inset-0 bg-black/20 z-30 md:hidden"
            onClick={() => setDesignPanelOpen(false)}
            aria-hidden="true"
          />
        )}

        {splitPaneOpen && (
          <aside
            aria-label="Live rendered preview pane"
            className="hidden lg:flex w-1/2 min-w-[380px] flex-col border-l bg-muted/20"
          >
            <div className="flex items-center justify-between border-b bg-background px-4 py-2 text-xs font-medium text-muted-foreground">
              <span>Live Rendered Preview (Synced on Save)</span>
              <button
                type="button"
                onClick={() => setPreviewRefreshTick((n) => n + 1)}
                className="inline-flex items-center gap-1 text-primary hover:underline"
              >
                <RefreshCw className={`h-3 w-3 ${liveLoading ? 'animate-spin' : ''}`} />
                Refresh
              </button>
            </div>
            <div className="flex-1 overflow-hidden bg-white p-2">
              {liveLoading && !liveHtml ? (
                <div className="p-4 space-y-3">
                  <Skeleton className="h-8 w-48" />
                  <Skeleton className="h-80 w-full" />
                </div>
              ) : (
                <iframe
                  title="Live Proposal Pane"
                  srcDoc={liveHtml}
                  className="w-full h-full border-0 rounded"
                  sandbox="allow-same-origin"
                />
              )}
            </div>
          </aside>
        )}
      </div>

      <ProposalPreview
        proposalId={id!}
        open={previewOpen}
        onClose={() => setPreviewOpen(false)}
        onEdit={() => setPreviewOpen(false)}
        onExportPdf={handleExportPdf}
        exporting={exportingPdf ? 'pdf' : exporting}
      />
    </div>
  )
}

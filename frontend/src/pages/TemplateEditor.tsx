import { useState, useEffect, useCallback, useRef } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { templatesApi, type Template, type TemplateUpdateRequest } from '../api/templates'
import {
  type ProposalDocument,
  type ProposalSection,
  type SaveStatus,
  type BrandingOverrides,
  type CoverSettings,
  type HeaderFooterSettings,
  type PageSettings,
  type SectionConfig,
} from '../types/proposalDocument'
import { TemplateEditorToolbar } from '../components/proposal-editor/TemplateEditorToolbar'
import { ProposalSectionList } from '../components/proposal-editor/ProposalSectionList'
import { TemplateSectionConfig } from '../components/proposal-editor/TemplateSectionConfig'
import { DesignPanel } from '../components/proposal-editor/customization/DesignPanel'
import { TemplatePreviewDialog } from '../components/proposal-editor/TemplatePreviewDialog'
import { Toast } from '../components/ui/Toast'
import { useToast } from '../hooks/useToast'
import { useAppSelector } from '../store/hooks'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import { ArrowLeft, PanelLeftOpen, PanelLeftClose } from 'lucide-react'

function templateToSections(template: Template): ProposalSection[] {
  const labels: Record<string, string> = {}
  return template.section_order.map((key, i) => ({
    key,
    label: labels[key] || key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
    order: i,
    visible: template.section_config[key]?.visible ?? true,
    section_type: 'structured',
    editable: true,
    content: null,
  }))
}

function templateToDocument(template: Template): ProposalDocument {
  const sectionConfig: Record<string, SectionConfig> = {}
  for (const [key, val] of Object.entries(template.section_config || {})) {
    sectionConfig[key] = {
      visible: val?.visible ?? true,
      locked: false,
      page_break: val?.page_break ?? false,
      generated_by: val?.generated_by ?? '',
      note: val?.note ?? '',
    }
  }
  return {
    template_id: template.id,
    theme: template.theme,
    section_order: template.section_order,
    section_config: sectionConfig,
    branding: template.branding as BrandingOverrides,
    cover: template.cover as CoverSettings,
    header: template.header as HeaderFooterSettings,
    footer: template.footer as HeaderFooterSettings,
    page_settings: template.page_settings as PageSettings,
  }
}

export default function TemplateEditor() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const user = useAppSelector((s) => s.auth.user)
  const isViewer = user?.role === 'viewer'
  const canEdit = user?.role === 'admin' || user?.role === 'editor'

  const [saveStatus, setSaveStatus] = useState<SaveStatus>('idle')
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false)
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [designPanelOpen, setDesignPanelOpen] = useState(false)
  const [selectedKey, setSelectedKey] = useState<string | null>(null)
  const [previewOpen, setPreviewOpen] = useState(false)
  const { toasts, addToast, removeToast } = useToast()
  const designDebounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const [localName, setLocalName] = useState('')
  const [localDescription, setLocalDescription] = useState('')
  const [localSectionOrder, setLocalSectionOrder] = useState<string[]>([])
  const [localSectionConfig, setLocalSectionConfig] = useState<Record<string, Partial<SectionConfig>>>({})
  const [localDocument, setLocalDocument] = useState<ProposalDocument | null>(null)
  const localRef = useRef<{
    name: string
    description: string
    sectionOrder: string[]
    sectionConfig: Record<string, Partial<SectionConfig>>
    document: ProposalDocument | null
  }>({ name: '', description: '', sectionOrder: [], sectionConfig: {}, document: null })

  const { data: templateData, isLoading, error } = useQuery({
    queryKey: ['template', id],
    queryFn: () => templatesApi.get(id!),
    enabled: !!id,
  })

  const template = templateData?.data

  useEffect(() => {
    if (template) {
      setLocalName(template.name)
      setLocalDescription(template.description)
      setLocalSectionOrder([...template.section_order])
      setLocalSectionConfig({ ...template.section_config })
      const doc = templateToDocument(template)
      setLocalDocument(doc)
      localRef.current = {
        name: template.name,
        description: template.description,
        sectionOrder: [...template.section_order],
        sectionConfig: { ...template.section_config },
        document: doc,
      }
      if (template.section_order.length > 0) {
        setSelectedKey(template.section_order[0])
      }
    }
  }, [template])

  useEffect(() => {
    const mql = window.matchMedia('(max-width: 767px)')
    if (mql.matches) setSidebarOpen(false)
    const handler = (e: MediaQueryListEvent) => { if (e.matches) setSidebarOpen(false) }
    mql.addEventListener('change', handler)
    return () => mql.removeEventListener('change', handler)
  }, [])

  useEffect(() => {
    if (!hasUnsavedChanges) return
    const handler = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handler)
    return () => window.removeEventListener('beforeunload', handler)
  }, [hasUnsavedChanges])

  useEffect(() => {
    return () => {
      if (designDebounceRef.current) clearTimeout(designDebounceRef.current)
    }
  }, [])

  const sections: ProposalSection[] = template ? templateToSections({
    ...template,
    section_order: localSectionOrder,
    section_config: localSectionConfig as Template['section_config'],
  }) : []

  const buildPatch = useCallback((): TemplateUpdateRequest => {
    const patch: TemplateUpdateRequest = {}
    if (localName !== localRef.current.name) patch.name = localName
    if (localDescription !== localRef.current.description) patch.description = localDescription
    if (JSON.stringify(localSectionOrder) !== JSON.stringify(localRef.current.sectionOrder)) {
      patch.section_order = localSectionOrder
    }
    if (JSON.stringify(localSectionConfig) !== JSON.stringify(localRef.current.sectionConfig)) {
      patch.section_config = localSectionConfig
    }
    if (localDocument) {
      const refDoc = localRef.current.document
      if (refDoc) {
        if (localDocument.theme !== refDoc.theme) patch.theme = localDocument.theme
        if (JSON.stringify(localDocument.branding) !== JSON.stringify(refDoc.branding)) {
          patch.branding = localDocument.branding
        }
        if (JSON.stringify(localDocument.cover) !== JSON.stringify(refDoc.cover)) {
          patch.cover = localDocument.cover
        }
        if (JSON.stringify(localDocument.header) !== JSON.stringify(refDoc.header)) {
          patch.header = localDocument.header
        }
        if (JSON.stringify(localDocument.footer) !== JSON.stringify(refDoc.footer)) {
          patch.footer = localDocument.footer
        }
        if (JSON.stringify(localDocument.page_settings) !== JSON.stringify(refDoc.page_settings)) {
          patch.page_settings = localDocument.page_settings
        }
      }
    }
    return patch
  }, [localName, localDescription, localSectionOrder, localSectionConfig, localDocument])

  const saveMutation = useMutation({
    mutationFn: (patch: TemplateUpdateRequest) => templatesApi.update(id!, patch),
    onSuccess: (res) => {
      const updated = res.data
      setLocalName(updated.name)
      setLocalDescription(updated.description)
      setLocalSectionOrder([...updated.section_order])
      setLocalSectionConfig({ ...updated.section_config })
      const doc = templateToDocument(updated)
      setLocalDocument(doc)
      localRef.current = {
        name: updated.name,
        description: updated.description,
        sectionOrder: [...updated.section_order],
        sectionConfig: { ...updated.section_config },
        document: doc,
      }
      setSaveStatus('saved')
      setHasUnsavedChanges(false)
      queryClient.invalidateQueries({ queryKey: ['template', id] })
      queryClient.invalidateQueries({ queryKey: ['templates'] })
      setTimeout(() => setSaveStatus('idle'), 2000)
    },
    onError: (err: Error & { response?: { data?: { detail?: string } } }) => {
      setSaveStatus('error')
      addToast(err.response?.data?.detail || 'Failed to save template')
      setTimeout(() => setSaveStatus('idle'), 3000)
    },
  })

  const handleSave = useCallback(() => {
    const patch = buildPatch()
    if (Object.keys(patch).length === 0) {
      setSaveStatus('idle')
      return
    }
    setSaveStatus('saving')
    saveMutation.mutate(patch)
  }, [buildPatch, saveMutation])

  const handleNameChange = useCallback((name: string) => {
    setLocalName(name)
    setHasUnsavedChanges(true)
  }, [])

  const handleDescriptionChange = useCallback((description: string) => {
    setLocalDescription(description)
    setHasUnsavedChanges(true)
  }, [])

  const handleDesignUpdate = useCallback(
    (patch: Record<string, unknown>) => {
      if (!localDocument || isViewer || !canEdit) return
      setHasUnsavedChanges(true)
      setSaveStatus('saving')

      const merged = { ...localDocument }
      if (patch.theme) merged.theme = patch.theme as string
      if (patch.branding) merged.branding = { ...merged.branding, ...(patch.branding as Partial<BrandingOverrides>) }
      if (patch.cover) merged.cover = { ...merged.cover, ...(patch.cover as Partial<CoverSettings>) }
      if (patch.header) merged.header = { ...merged.header, ...(patch.header as Partial<HeaderFooterSettings>) }
      if (patch.footer) merged.footer = { ...merged.footer, ...(patch.footer as Partial<HeaderFooterSettings>) }
      if (patch.page_settings) merged.page_settings = { ...merged.page_settings, ...(patch.page_settings as Partial<PageSettings>) }
      setLocalDocument(merged)

      if (designDebounceRef.current) clearTimeout(designDebounceRef.current)
      designDebounceRef.current = setTimeout(() => {
        handleSave()
      }, 800)
    },
    [localDocument, isViewer, canEdit, handleSave],
  )

  const handleSectionVisibility = useCallback((key: string, visible: boolean) => {
    setLocalSectionConfig((prev) => ({
      ...prev,
      [key]: { ...prev[key], visible },
    }))
    setHasUnsavedChanges(true)
  }, [])

  const handleSectionPageBreak = useCallback((key: string, page_break: boolean) => {
    setLocalSectionConfig((prev) => ({
      ...prev,
      [key]: { ...prev[key], page_break },
    }))
    setHasUnsavedChanges(true)
  }, [])

  const handleMoveSection = useCallback((key: string, direction: 'up' | 'down') => {
    setLocalSectionOrder((prev) => {
      const idx = prev.indexOf(key)
      if (idx === -1) return prev
      const newIdx = direction === 'up' ? idx - 1 : idx + 1
      if (newIdx < 0 || newIdx >= prev.length) return prev
      const next = [...prev]
      ;[next[idx], next[newIdx]] = [next[newIdx], next[idx]]
      return next
    })
    setHasUnsavedChanges(true)
  }, [])

  if (isLoading) {
    return (
      <div className="flex flex-col h-full">
        <div className="border-b bg-white px-4 py-3">
          <Skeleton className="h-8 w-64" />
        </div>
        <div className="flex flex-1">
          <div className="w-60 border-r p-4 space-y-2">
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-full" />
            <Skeleton className="h-6 w-full" />
          </div>
          <div className="flex-1 p-6">
            <Skeleton className="h-64 w-full" />
          </div>
        </div>
      </div>
    )
  }

  if (error || !template) {
    const errStatus = (error as unknown as { response?: { status?: number } })?.response?.status
    return (
      <div className="flex flex-col items-center justify-center h-full gap-4">
        <p className="text-muted-foreground">
          {errStatus === 404 ? 'Template not found' : 'Failed to load template'}
        </p>
        <Button variant="outline" onClick={() => navigate('/templates')}>
          <ArrowLeft className="mr-2 h-4 w-4" /> Back to Templates
        </Button>
      </div>
    )
  }

  if (!canEdit || template.is_system) {
    return (
      <div className="flex flex-col h-full">
        <TemplateEditorToolbar
          title={template.name}
          version={template.version}
          saveStatus="idle"
          isReadOnly={true}
          onPreview={() => setPreviewOpen(true)}
          onBack={() => navigate('/templates')}
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
          designPanelOpen={designPanelOpen}
          onToggleDesignPanel={() => setDesignPanelOpen(!designPanelOpen)}
          isSystem={template.is_system}
          isDefault={template.is_default}
        />
        <div className="flex flex-1 overflow-hidden">
          {sidebarOpen && (
            <ProposalSectionList
              sections={sections}
              selectedKey={selectedKey}
              onSelect={setSelectedKey}
              isReadOnly={true}
            />
          )}
          <div className="flex-1 p-6 overflow-y-auto">
            <div className="max-w-3xl mx-auto space-y-6">
              {template.is_system && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                  This is a built-in system template. Duplicate it to create an editable organization copy.
                </div>
              )}
              <TemplateSectionConfig
                sections={sections}
                selectedKey={selectedKey}
                onSelect={setSelectedKey}
                onMove={handleMoveSection}
                isReadOnly={true}
                sectionConfig={localSectionConfig}
                onVisibilityChange={handleSectionVisibility}
                onPageBreakChange={handleSectionPageBreak}
              />
            </div>
          </div>
          {designPanelOpen && localDocument && (
            <div className="w-80 border-l overflow-y-auto shrink-0">
              <DesignPanel
                document={localDocument}
                sections={sections}
                isReadOnly={true}
                onUpdate={() => {}}
              />
            </div>
          )}
        </div>
        <TemplatePreviewDialog
          open={previewOpen}
          onOpenChange={setPreviewOpen}
          template={template}
          sections={sections}
          document={localDocument}
        />
        {toasts.map((t) => (
          <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
        ))}
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full">
      <TemplateEditorToolbar
        title={localName}
        version={template.version}
        saveStatus={saveStatus}
        isReadOnly={false}
        onPreview={() => setPreviewOpen(true)}
        onSave={handleSave}
        onBack={() => navigate('/templates')}
        onTitleChange={handleNameChange}
        sidebarOpen={sidebarOpen}
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        designPanelOpen={designPanelOpen}
        onToggleDesignPanel={() => setDesignPanelOpen(!designPanelOpen)}
        isSystem={template.is_system}
        isDefault={template.is_default}
        hasUnsavedChanges={hasUnsavedChanges}
      />
      <div className="flex flex-1 overflow-hidden">
        {sidebarOpen && (
          <ProposalSectionList
            sections={sections}
            selectedKey={selectedKey}
            onSelect={setSelectedKey}
            isReadOnly={false}
          />
        )}
        <div className="flex-1 p-6 overflow-y-auto">
          <div className="max-w-3xl mx-auto space-y-6">
            <div className="space-y-2">
              <label className="text-sm font-medium">Template Description</label>
              <input
                type="text"
                value={localDescription}
                onChange={(e) => handleDescriptionChange(e.target.value)}
                placeholder="Brief description of this template..."
                className="w-full rounded-md border bg-background px-3 py-2 text-sm"
              />
            </div>
            <TemplateSectionConfig
              sections={sections}
              selectedKey={selectedKey}
              onSelect={setSelectedKey}
              onMove={handleMoveSection}
              isReadOnly={false}
              sectionConfig={localSectionConfig}
              onVisibilityChange={handleSectionVisibility}
              onPageBreakChange={handleSectionPageBreak}
            />
          </div>
        </div>
        {designPanelOpen && localDocument && (
          <div className="w-80 border-l overflow-y-auto shrink-0">
            <DesignPanel
              document={localDocument}
              sections={sections}
              isReadOnly={false}
              onUpdate={handleDesignUpdate}
            />
          </div>
        )}
      </div>
      <TemplatePreviewDialog
        open={previewOpen}
        onOpenChange={setPreviewOpen}
        template={template}
        sections={sections}
        document={localDocument}
      />
      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}
    </div>
  )
}

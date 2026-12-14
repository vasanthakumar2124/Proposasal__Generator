import { useState, useEffect } from 'react'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import type { SaveStatus } from '../../types/proposalDocument'
import { ArrowLeft, Eye, PanelLeft, Palette, Save } from 'lucide-react'

interface TemplateEditorToolbarProps {
  title: string
  version: number
  saveStatus: SaveStatus
  isReadOnly: boolean
  onPreview: () => void
  onSave?: () => void
  onBack: () => void
  onTitleChange?: (title: string) => void
  sidebarOpen: boolean
  onToggleSidebar: () => void
  designPanelOpen: boolean
  onToggleDesignPanel: () => void
  isSystem?: boolean
  isDefault?: boolean
  hasUnsavedChanges?: boolean
}

export function TemplateEditorToolbar({
  title,
  version,
  saveStatus,
  isReadOnly,
  onPreview,
  onSave,
  onBack,
  onTitleChange,
  onToggleSidebar,
  designPanelOpen,
  onToggleDesignPanel,
  isSystem = false,
  isDefault = false,
  hasUnsavedChanges = false,
}: TemplateEditorToolbarProps) {
  const [editingTitle, setEditingTitle] = useState(false)
  const [draftTitle, setDraftTitle] = useState(title)

  useEffect(() => {
    setDraftTitle(title)
  }, [title])

  const commitTitle = () => {
    setEditingTitle(false)
    const trimmed = draftTitle.trim()
    if (trimmed && trimmed !== title && onTitleChange) {
      onTitleChange(trimmed)
    } else {
      setDraftTitle(title)
    }
  }

  return (
    <div
      role="toolbar"
      aria-label="Template editor toolbar"
      className="flex items-center justify-between gap-3 border-b bg-background px-4 py-2.5 shrink-0"
    >
      <div className="flex items-center gap-2 min-w-0">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={onBack}
          aria-label="Go back to templates"
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>

        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={onToggleSidebar}
          aria-label="Toggle sections sidebar"
        >
          <PanelLeft className="h-4 w-4" />
        </Button>

        {editingTitle && !isReadOnly ? (
          <input
            type="text"
            value={draftTitle}
            onChange={(e) => setDraftTitle(e.target.value)}
            onBlur={commitTitle}
            onKeyDown={(e) => {
              if (e.key === 'Enter') commitTitle()
              if (e.key === 'Escape') {
                setDraftTitle(title)
                setEditingTitle(false)
              }
            }}
            autoFocus
            className="rounded border px-2 py-0.5 text-sm font-semibold min-w-[200px]"
            aria-label="Template name"
          />
        ) : (
          <h1
            className={`text-base font-semibold truncate ${!isReadOnly ? 'cursor-pointer hover:underline' : ''}`}
            onClick={() => {
              if (!isReadOnly && onTitleChange) setEditingTitle(true)
            }}
          >
            {title}
          </h1>
        )}

        <Badge variant="outline">v{version}</Badge>
        {isDefault && <Badge variant="secondary">Default</Badge>}
        {isSystem && <Badge variant="outline">System</Badge>}
        {saveStatus === 'saving' && <span className="text-xs text-muted-foreground">Saving...</span>}
        {saveStatus === 'saved' && <span className="text-xs text-emerald-600">Saved</span>}
        {saveStatus === 'error' && <span className="text-xs text-red-600">Save failed</span>}
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onPreview}
          aria-label="Preview template"
        >
          <Eye className="h-4 w-4 mr-1.5" />
          Preview
        </Button>

        {!isReadOnly && (
          <>
            <Button
              type="button"
              variant={designPanelOpen ? 'default' : 'outline'}
              size="sm"
              onClick={onToggleDesignPanel}
              aria-label="Open design panel - Customize"
            >
              <Palette className="h-4 w-4 mr-1.5" />
              Customize
            </Button>
            {onSave && (
              <Button
                type="button"
                size="sm"
                onClick={onSave}
                disabled={!hasUnsavedChanges || saveStatus === 'saving'}
                aria-label="Save"
              >
                <Save className="h-4 w-4 mr-1.5" />
                Save
              </Button>
            )}
          </>
        )}
      </div>
    </div>
  )
}

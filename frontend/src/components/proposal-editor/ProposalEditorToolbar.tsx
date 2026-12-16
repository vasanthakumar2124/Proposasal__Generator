import { useState, useEffect } from 'react'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import type { SaveStatus } from '../../types/proposalDocument'
import { Eye, PanelLeft, Palette, Columns2, Download, RefreshCw } from 'lucide-react'

interface ProposalEditorToolbarProps {
  title: string
  saveStatus: SaveStatus
  version: number
  isReadOnly?: boolean
  onPreview: () => void
  onTitleChange?: (title: string) => void
  sidebarOpen: boolean
  onToggleSidebar: () => void
  designPanelOpen: boolean
  onToggleDesignPanel: () => void
  splitPaneOpen?: boolean
  onToggleSplitPane?: () => void
  onExportPdf?: () => void
  exportingPdf?: boolean
}

export function ProposalEditorToolbar({
  title,
  saveStatus,
  version,
  isReadOnly = false,
  onPreview,
  onTitleChange,
  sidebarOpen,
  onToggleSidebar,
  designPanelOpen,
  onToggleDesignPanel,
  splitPaneOpen = false,
  onToggleSplitPane,
  onExportPdf,
  exportingPdf = false,
}: ProposalEditorToolbarProps) {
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
      aria-label="Proposal editor toolbar"
      className="flex items-center justify-between gap-3 border-b bg-background px-4 py-2.5 shrink-0"
    >
      <div className="flex items-center gap-2 min-w-0">
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggleSidebar}
          aria-label={sidebarOpen ? 'Hide sections sidebar' : 'Show sections sidebar'}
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
            aria-label="Proposal title"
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
        {saveStatus === 'saving' && <span className="text-xs text-muted-foreground">Saving...</span>}
        {saveStatus === 'saved' && <span className="text-xs text-emerald-600">Saved</span>}
        {saveStatus === 'error' && <span className="text-xs text-red-600">Save failed</span>}
      </div>

      <div className="flex items-center gap-2 shrink-0">
        {onToggleSplitPane && (
          <Button
            variant={splitPaneOpen ? 'default' : 'outline'}
            size="sm"
            onClick={onToggleSplitPane}
            aria-label={splitPaneOpen ? 'Hide live split pane' : 'Show live split pane'}
          >
            <Columns2 className="h-4 w-4 mr-1.5" />
            Split View
          </Button>
        )}
        <Button variant="outline" size="sm" onClick={onPreview}>
          <Eye className="h-4 w-4 mr-1.5" />
          Preview
        </Button>
        {onExportPdf && (
          <Button variant="outline" size="sm" onClick={onExportPdf} disabled={exportingPdf}>
            {exportingPdf ? (
              <RefreshCw className="h-4 w-4 mr-1.5 animate-spin" />
            ) : (
              <Download className="h-4 w-4 mr-1.5" />
            )}
            Export PDF
          </Button>
        )}
        {!isReadOnly && (
          <Button
            variant={designPanelOpen ? 'default' : 'outline'}
            size="sm"
            onClick={onToggleDesignPanel}
            aria-label={designPanelOpen ? 'Close design panel' : 'Open design panel'}
          >
            <Palette className="h-4 w-4 mr-1.5" />
            Design
          </Button>
        )}
      </div>
    </div>
  )
}

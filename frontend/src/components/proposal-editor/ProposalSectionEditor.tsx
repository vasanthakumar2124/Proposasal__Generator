import { useState, useEffect } from 'react'
import type { ProposalSection } from '../../types/proposalDocument'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Save, Eye, EyeOff } from 'lucide-react'

interface ProposalSectionEditorProps {
  section: ProposalSection
  isReadOnly?: boolean
  onSave: (key: string, content: unknown) => void
  onToggleVisibility?: (key: string, visible: boolean) => void
  onTogglePageBreak?: (key: string, pageBreak: boolean) => void
}

function formatFieldLabel(key: string): string {
  return key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function ProposalSectionEditor({
  section,
  isReadOnly = false,
  onSave,
  onToggleVisibility,
}: ProposalSectionEditorProps) {
  const [draft, setDraft] = useState<unknown>(section.content)

  useEffect(() => {
    setDraft(section.content)
  }, [section.key, section.content])

  const handleSave = () => {
    onSave(section.key, draft)
  }

  const renderContentEditor = () => {
    if (draft === null || draft === undefined) {
      return (
        <textarea
          aria-label={section.label}
          disabled={isReadOnly}
          value=""
          onChange={(e) => setDraft(e.target.value)}
          className="w-full min-h-[200px] rounded-md border bg-background p-3 text-sm"
          placeholder="Enter section content..."
        />
      )
    }

    if (typeof draft === 'string') {
      return (
        <textarea
          aria-label={section.label}
          disabled={isReadOnly}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          className="w-full min-h-[220px] rounded-md border bg-background p-3 text-sm"
        />
      )
    }

    if (Array.isArray(draft)) {
      return (
        <textarea
          aria-label={section.label}
          disabled={isReadOnly}
          value={JSON.stringify(draft, null, 2)}
          onChange={(e) => {
            try {
              setDraft(JSON.parse(e.target.value))
            } catch {
              // keep raw edits until valid JSON or store as string on blur
            }
          }}
          className="w-full min-h-[220px] rounded-md border bg-background p-3 font-mono text-xs"
        />
      )
    }

    if (typeof draft === 'object') {
      const obj = draft as Record<string, unknown>
      const entries = Object.entries(obj)
      return (
        <div className="space-y-4">
          {entries.map(([fieldKey, val]) => {
            const label = formatFieldLabel(fieldKey)
            const strVal =
              typeof val === 'string'
                ? val
                : typeof val === 'number' || typeof val === 'boolean'
                  ? String(val)
                  : JSON.stringify(val, null, 2)

            return (
              <div key={fieldKey} className="space-y-1.5">
                <label className="block text-sm font-medium text-foreground">
                  {label}
                </label>
                <textarea
                  aria-label={label}
                  disabled={isReadOnly}
                  value={strVal}
                  onChange={(e) => {
                    const raw = e.target.value
                    let nextVal: unknown = raw
                    if (typeof val === 'number' && raw !== '' && !Number.isNaN(Number(raw))) {
                      nextVal = Number(raw)
                    } else if (typeof val === 'object' && val !== null) {
                      try {
                        nextVal = JSON.parse(raw)
                      } catch {
                        nextVal = raw
                      }
                    }
                    setDraft({ ...obj, [fieldKey]: nextVal })
                  }}
                  rows={typeof val === 'string' && val.length < 120 ? 3 : 4}
                  className="w-full rounded-md border bg-background p-2.5 text-sm"
                />
              </div>
            )
          })}
        </div>
      )
    }

    return null
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b pb-3">
        <div className="flex items-center gap-2">
          <h2 className="text-xl font-semibold">{section.label}</h2>
          <Badge variant="outline">{section.section_type}</Badge>
          {!section.visible && <Badge variant="secondary">Hidden</Badge>}
        </div>
        <div className="flex items-center gap-2">
          {onToggleVisibility && !isReadOnly && (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => onToggleVisibility(section.key, !section.visible)}
            >
              {section.visible ? (
                <>
                  <EyeOff className="h-4 w-4 mr-1" /> Hide
                </>
              ) : (
                <>
                  <Eye className="h-4 w-4 mr-1" /> Show
                </>
              )}
            </Button>
          )}
          {!isReadOnly && (
            <Button type="button" size="sm" onClick={handleSave}>
              <Save className="h-4 w-4 mr-1.5" />
              Save Section
            </Button>
          )}
        </div>
      </div>

      {renderContentEditor()}
    </div>
  )
}

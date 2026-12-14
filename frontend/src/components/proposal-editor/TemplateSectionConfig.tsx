import type { ProposalSection, SectionConfig } from '../../types/proposalDocument'
import { Button } from '../ui/Button'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { ArrowUp, ArrowDown, Eye, EyeOff } from 'lucide-react'

interface TemplateSectionConfigProps {
  sections: ProposalSection[]
  selectedKey: string | null
  onSelect: (key: string) => void
  onMove: (key: string, direction: 'up' | 'down') => void
  isReadOnly: boolean
  sectionConfig: Record<string, Partial<SectionConfig>>
  onVisibilityChange: (key: string, visible: boolean) => void
  onPageBreakChange: (key: string, pageBreak: boolean) => void
}

export function TemplateSectionConfig({
  sections,
  selectedKey,
  onSelect,
  onMove,
  isReadOnly,
  sectionConfig,
  onVisibilityChange,
  onPageBreakChange,
}: TemplateSectionConfigProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Template Sections</CardTitle>
        <CardDescription>
          Configure which sections appear in this template and their order.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        {sections.map((section, idx) => {
          const cfg = sectionConfig[section.key] || {}
          const visible = cfg.visible ?? section.visible ?? true
          const pageBreak = cfg.page_break ?? false
          const isSelected = selectedKey === section.key

          return (
            <div
              key={section.key}
              onClick={() => onSelect(section.key)}
              className={`flex items-center justify-between gap-3 rounded-md border p-3 transition-colors cursor-pointer ${
                isSelected ? 'border-primary bg-primary/5' : 'hover:bg-muted/40'
              }`}
            >
              <div className="min-w-0">
                <p className="text-sm font-medium truncate">{section.label}</p>
                <p className="text-xs text-muted-foreground">{section.key}</p>
              </div>

              <div className="flex items-center gap-2 shrink-0" onClick={(e) => e.stopPropagation()}>
                <label className="flex items-center gap-1 text-xs text-muted-foreground">
                  <input
                    type="checkbox"
                    disabled={isReadOnly}
                    checked={pageBreak}
                    onChange={(e) => onPageBreakChange(section.key, e.target.checked)}
                  />
                  Page break
                </label>

                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={isReadOnly}
                  onClick={() => onVisibilityChange(section.key, !visible)}
                  aria-label={visible ? `Hide ${section.label}` : `Show ${section.label}`}
                >
                  {visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4 text-muted-foreground" />}
                </Button>

                {!isReadOnly && (
                  <>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={idx === 0}
                      onClick={() => onMove(section.key, 'up')}
                      aria-label={`Move ${section.label} up`}
                    >
                      <ArrowUp className="h-4 w-4" />
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={idx === sections.length - 1}
                      onClick={() => onMove(section.key, 'down')}
                      aria-label={`Move ${section.label} down`}
                    >
                      <ArrowDown className="h-4 w-4" />
                    </Button>
                  </>
                )}
              </div>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}

import type { ProposalSection } from '../../types/proposalDocument'
import { EyeOff } from 'lucide-react'

interface ProposalSectionListProps {
  sections: ProposalSection[]
  selectedKey: string | null
  onSelect: (key: string) => void
  isReadOnly?: boolean
}

export function ProposalSectionList({
  sections,
  selectedKey,
  onSelect,
}: ProposalSectionListProps) {
  return (
    <aside className="w-60 h-full border-r bg-muted/20 flex flex-col overflow-hidden">
      <div className="px-4 py-3 border-b">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Sections
        </h2>
      </div>
      <nav aria-label="Proposal sections" className="flex-1 overflow-y-auto p-2">
        <div role="listbox" aria-label="Section list" className="space-y-1">
          {sections.map((section) => {
            const isSelected = section.key === selectedKey
            return (
              <button
                key={section.key}
                type="button"
                role="option"
                aria-selected={isSelected}
                onClick={() => onSelect(section.key)}
                className={`w-full flex items-center justify-between gap-2 rounded-md px-3 py-2 text-left text-sm transition-colors ${
                  isSelected
                    ? 'bg-primary text-primary-foreground font-medium'
                    : 'text-foreground hover:bg-muted'
                } ${!section.visible ? 'opacity-60' : ''}`}
              >
                <span className="truncate">{section.label}</span>
                {!section.visible && (
                  <EyeOff className="h-3.5 w-3.5 shrink-0 opacity-70" aria-label="Hidden section" />
                )}
              </button>
            )
          })}
        </div>
      </nav>
    </aside>
  )
}

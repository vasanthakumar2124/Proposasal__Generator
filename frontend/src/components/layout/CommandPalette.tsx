import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  BarChart3,
  BookOpen,
  FilePlus2,
  FolderOpen,
  FolderPlus,
  LayoutDashboard,
  ScrollText,
  Search,
  Settings,
  Sparkles,
  Upload,
} from 'lucide-react'
import { Dialog, DialogContent, DialogTitle } from '../ui/Dialog'
import { cn } from '../../lib/utils'

interface CommandItem {
  id: string
  label: string
  subtitle: string
  group: 'Quick Actions' | 'Navigation' | 'Search'
  to: string
  icon: React.ComponentType<{ className?: string }>
  keywords?: string
}

const STATIC_COMMANDS: CommandItem[] = [
  {
    id: 'new-proposal',
    label: 'Generate AI Proposal',
    subtitle: 'Launch the guided 3-step proposal builder',
    group: 'Quick Actions',
    to: '/generate',
    icon: Sparkles,
    keywords: 'create draft rfp wizard ai',
  },
  {
    id: 'new-project',
    label: 'Open Projects & RFPs',
    subtitle: 'Create a project or manage client workspaces',
    group: 'Quick Actions',
    to: '/projects',
    icon: FolderPlus,
    keywords: 'client opportunity hub',
  },
  {
    id: 'upload-rfp',
    label: 'RFP Library & Compliance',
    subtitle: 'Upload and analyze RFP documents',
    group: 'Quick Actions',
    to: '/projects?tab=rfps',
    icon: Upload,
    keywords: 'pdf docx compliance matrix',
  },
  {
    id: 'analytics',
    label: 'Detailed Win Analytics',
    subtitle: 'Review win rates, pipeline value, and cost metrics',
    group: 'Quick Actions',
    to: '/dashboard?tab=analytics',
    icon: BarChart3,
    keywords: 'metrics roi charts',
  },
  {
    id: 'nav-dashboard',
    label: 'Dashboard',
    subtitle: 'Executive overview & recent proposals',
    group: 'Navigation',
    to: '/dashboard',
    icon: LayoutDashboard,
  },
  {
    id: 'nav-projects',
    label: 'Projects & RFPs',
    subtitle: 'Projects, clients, and RFP requirements',
    group: 'Navigation',
    to: '/projects',
    icon: FolderOpen,
  },
  {
    id: 'nav-proposals',
    label: 'Proposals',
    subtitle: 'Browse, edit, and export generated proposals',
    group: 'Navigation',
    to: '/history',
    icon: ScrollText,
  },
  {
    id: 'nav-knowledge',
    label: 'Company & Knowledge',
    subtitle: 'Company profile, templates, and RAG library',
    group: 'Navigation',
    to: '/knowledge',
    icon: BookOpen,
  },
  {
    id: 'nav-settings',
    label: 'Settings',
    subtitle: 'Profile, team, billing, workspaces, and activity',
    group: 'Navigation',
    to: '/settings',
    icon: Settings,
  },
]

interface CommandPaletteProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  initialQuery?: string
}

export function CommandPalette({ open, onOpenChange, initialQuery = '' }: CommandPaletteProps) {
  const navigate = useNavigate()
  const [query, setQuery] = useState(initialQuery)
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    if (open) {
      setQuery(initialQuery)
      setActiveIndex(0)
    }
  }, [open, initialQuery])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    const matches = STATIC_COMMANDS.filter((item) => {
      if (!q) return true
      return (
        item.label.toLowerCase().includes(q) ||
        item.subtitle.toLowerCase().includes(q) ||
        (item.keywords && item.keywords.toLowerCase().includes(q))
      )
    })

    if (q) {
      matches.unshift({
        id: 'search-proposals-query',
        label: `Search proposals for "${query.trim()}"`,
        subtitle: 'Open Proposals filtered by this query',
        group: 'Search',
        to: `/history?q=${encodeURIComponent(query.trim())}`,
        icon: FilePlus2,
      })
    }

    return matches
  }, [query])

  useEffect(() => {
    setActiveIndex(0)
  }, [filtered.length, query])

  const runItem = (item: CommandItem) => {
    onOpenChange(false)
    navigate(item.to)
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setActiveIndex((prev) => (filtered.length > 0 ? (prev + 1) % filtered.length : 0))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActiveIndex((prev) =>
        filtered.length > 0 ? (prev - 1 + filtered.length) % filtered.length : 0
      )
    } else if (e.key === 'Enter' && filtered[activeIndex]) {
      e.preventDefault()
      runItem(filtered[activeIndex])
    }
  }

  const grouped = useMemo(() => {
    const map = new Map<string, CommandItem[]>()
    for (const item of filtered) {
      const list = map.get(item.group) || []
      list.push(item)
      map.set(item.group, list)
    }
    return Array.from(map.entries())
  }, [filtered])

  let flatCursor = 0

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="overflow-hidden border-[#F4D9A0]/20 bg-card/90 p-0 backdrop-blur-2xl sm:max-w-xl">
        <DialogTitle className="sr-only">Command Bar</DialogTitle>
        <div className="flex items-center gap-3 border-b border-border/70 px-4 py-3">
          <Search className="h-4 w-4 shrink-0 text-[#C8792C]" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Type a command or search proposals..."
            className="w-full bg-transparent text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
          />
          <kbd className="hidden rounded border border-border bg-muted/60 px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground sm:inline-block">
            ESC
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {filtered.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              No matching commands found.
            </p>
          ) : (
            grouped.map(([group, items]) => (
              <div key={group} className="mb-2 last:mb-0">
                <p className="px-2.5 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                  {group}
                </p>
                <div className="space-y-0.5">
                  {items.map((item) => {
                    const idx = flatCursor++
                    const isActive = idx === activeIndex
                    const Icon = item.icon
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onClick={() => runItem(item)}
                        onMouseEnter={() => setActiveIndex(idx)}
                        className={cn(
                          'flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors',
                          isActive
                            ? 'bg-gradient-to-r from-[#C8792C]/20 to-[#5B4632]/20 text-foreground ring-1 ring-[#F4D9A0]/25'
                            : 'text-foreground/85 hover:bg-accent/50'
                        )}
                      >
                        <div
                          className={cn(
                            'flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border',
                            isActive
                              ? 'border-[#F4D9A0]/30 bg-[#C8792C]/20 text-[#C8792C] dark:text-[#F4D9A0]'
                              : 'border-border/70 bg-background/50 text-muted-foreground'
                          )}
                        >
                          <Icon className="h-4 w-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-medium">{item.label}</p>
                          <p className="truncate text-xs text-muted-foreground">{item.subtitle}</p>
                        </div>
                      </button>
                    )
                  })}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="flex items-center justify-between border-t border-border/60 bg-muted/30 px-4 py-2 text-[11px] text-muted-foreground">
          <span>Navigate with ↑↓ · Select with Enter</span>
          <span className="font-medium text-[#C8792C] dark:text-[#F4D9A0]">ProposIQ Command</span>
        </div>
      </DialogContent>
    </Dialog>
  )
}

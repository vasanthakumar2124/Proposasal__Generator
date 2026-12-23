import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  Bell,
  Search,
  Moon,
  Sun,
  Activity as ActivityIcon,
  UserPlus,
  Building2,
  FolderPlus,
  Boxes,
  FilePlus2,
  CheckCircle2,
  XCircle,
  ChevronRight,
  Command,
  Sparkles,
  LogOut,
} from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { useTheme } from '../../providers/ThemeProvider'
import { useAppDispatch, useAppSelector } from '../../store/hooks'
import { logout } from '../../store/slices/authSlice'
import { activityApi } from '../../api/activity'
import { CommandPalette } from './CommandPalette'

const EVENT_ICONS: Record<string, typeof UserPlus> = {
  'user.registered': UserPlus,
  'client.created': Building2,
  'project.created': FolderPlus,
  'workspace.created': Boxes,
  'proposal.created': FilePlus2,
  'proposal.generated': CheckCircle2,
  'proposal.failed': XCircle,
}

function parseUtcTimestamp(iso: string): number {
  const s = (iso || '').trim()
  const hasTz = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(s)
  return new Date(hasTz ? s : `${s}Z`).getTime()
}

function timeAgo(iso: string): string {
  const seconds = Math.max(0, Math.floor((Date.now() - parseUtcTimestamp(iso)) / 1000))
  if (seconds < 60) return 'just now'
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  return `${days}d ago`
}

export function Topbar() {
  const { theme, setTheme } = useTheme()
  const dispatch = useAppDispatch()
  const { user } = useAppSelector((state) => state.auth)
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [bellOpen, setBellOpen] = useState(false)
  const [commandOpen, setCommandOpen] = useState(false)
  const bellRef = useRef<HTMLDivElement>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['topbar-notifications'],
    queryFn: () => activityApi.list({ limit: 5 }),
    enabled: bellOpen,
  })

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (bellRef.current && !bellRef.current.contains(e.target as Node)) {
        setBellOpen(false)
      }
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCommandOpen((prev) => !prev)
      }
    }
    document.addEventListener('mousedown', onClick)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onClick)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [])

  const items = data?.data?.items || []

  const isMac = typeof navigator !== 'undefined' && /Mac|iPod|iPhone|iPad/i.test(navigator.platform || navigator.userAgent)
  const runSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = search.trim()
    setBellOpen(false)
    if (q) navigate(`/history?q=${encodeURIComponent(q)}`)
    else navigate('/history')
  }

  return (
    <>
      <header className="glass-header sticky top-0 z-30 flex h-16 items-center justify-between gap-4 px-4 sm:px-6">
        {/* Command Bar Search */}
        <form onSubmit={runSearch} className="relative flex-1 max-w-lg">
          <Search className="pointer-events-none absolute left-3 top-1/2 z-10 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search proposals..."
            className="h-10 rounded-xl border-border/70 bg-card/60 pl-9 pr-20 backdrop-blur-md transition-all focus-visible:border-[#C8792C]/60 focus-visible:bg-card/90"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button
            type="button"
            onClick={() => setCommandOpen(true)}
            aria-label="Open command bar"
            title="Open Command Bar (Ctrl+K)"
            className="absolute right-2 top-1/2 inline-flex -translate-y-1/2 items-center gap-1 rounded-lg border border-border/80 bg-background/70 px-2 py-0.5 text-[11px] font-medium text-muted-foreground transition-colors hover:border-[#C8792C]/50 hover:text-foreground"
          >
            {isMac ? <Command className="h-3 w-3 text-[#C8792C]" /> : <span className="text-[10px] font-semibold text-[#C8792C]">Ctrl+</span>}
            <span>K</span>
          </button>
        </form>

        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => navigate('/generate')}
            className="hidden h-9 rounded-xl border-[#C8792C]/35 bg-[#C8792C]/10 text-xs font-semibold text-[#9A581B] hover:bg-[#C8792C]/20 dark:border-[#F4D9A0]/25 dark:text-[#F4D9A0] md:inline-flex"
          >
            <Sparkles className="mr-1.5 h-3.5 w-3.5 text-[#C8792C] dark:text-[#F4D9A0]" />
            Quick Draft
          </Button>

          <Button
            variant="ghost"
            size="icon"
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            title="Toggle theme"
            className="h-9 w-9 rounded-xl border border-transparent hover:border-border/70 hover:bg-card/70"
          >
            {theme === 'dark' ? (
              <Sun className="h-4 w-4 text-[#F4D9A0]" />
            ) : (
              <Moon className="h-4 w-4 text-[#5B4632]" />
            )}
          </Button>

          <div className="relative" ref={bellRef}>
            <Button
              variant="ghost"
              size="icon"
              className="relative h-9 w-9 rounded-xl border border-transparent hover:border-border/70 hover:bg-card/70"
              onClick={() => setBellOpen(!bellOpen)}
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {items.length > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 w-4 items-center justify-center rounded-full bg-[#C8792C] text-[10px] font-semibold text-[#FFF9F0] ring-2 ring-background">
                  {items.length > 9 ? '9+' : items.length}
                </span>
              )}
            </Button>
            {bellOpen && (
              <div className="absolute right-0 top-12 z-50 w-80 overflow-hidden rounded-2xl border border-border/80 bg-card/95 shadow-xl backdrop-blur-2xl">
                <div className="flex items-center justify-between border-b border-border/70 px-4 py-3">
                  <p className="text-sm font-semibold">Notifications</p>
                  <span className="rounded-full bg-[#C8792C]/15 px-2 py-0.5 text-[11px] font-medium text-[#C8792C] dark:text-[#F4D9A0]">
                    {items.length} recent
                  </span>
                </div>
                <div className="max-h-80 overflow-y-auto">
                  {isLoading ? (
                    <p className="px-4 py-6 text-center text-sm text-muted-foreground">Loading...</p>
                  ) : items.length === 0 ? (
                    <p className="px-4 py-6 text-center text-sm text-muted-foreground">No recent activity</p>
                  ) : (
                    <ul className="divide-y divide-border/40">
                      {items.map((item: { _id: string; event_type: string; payload?: Record<string, unknown>; occurred_at: string }) => {
                        const Icon = EVENT_ICONS[item.event_type] || ActivityIcon
                        const title = item.payload?.title || item.payload?.name || item.event_type
                        return (
                          <li key={item._id} className="flex items-start gap-3 px-4 py-3 transition-colors hover:bg-accent/40">
                            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#5B4632]/15 text-[#C8792C] dark:bg-[#5B4632]/40 dark:text-[#F4D9A0]">
                              <Icon className="h-4 w-4" />
                            </div>
                            <div className="min-w-0 flex-1">
                              <p className="truncate text-sm font-medium">{String(title)}</p>
                              <p className="text-xs text-muted-foreground">
                                {item.event_type} &middot; {timeAgo(item.occurred_at)}
                              </p>
                            </div>
                          </li>
                        )
                      })}
                    </ul>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setBellOpen(false)
                    navigate('/settings?tab=activity')
                  }}
                  className="flex w-full items-center justify-center gap-1 border-t border-border/70 px-4 py-2.5 text-sm font-medium text-[#C8792C] transition-colors hover:bg-accent/40 dark:text-[#F4D9A0]"
                >
                  View all activity <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </div>

          {user && (
            <>
              <button
                type="button"
                onClick={() => navigate('/settings?tab=profile')}
                className="flex items-center gap-2.5 rounded-xl border border-border/70 bg-card/60 py-1 pl-1.5 pr-2.5 transition-colors hover:border-[#C8792C]/40 hover:bg-card"
              >
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[#C8792C] to-[#5B4632] text-xs font-bold text-[#F4D9A0]">
                  {user.name.charAt(0).toUpperCase()}
                </div>
                <span className="hidden text-sm font-medium md:block">{user.name}</span>
              </button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => {
                  dispatch(logout())
                  navigate('/login')
                }}
                title="Sign out"
                aria-label="Sign out"
                className="h-9 w-9 rounded-xl border border-transparent text-muted-foreground hover:border-destructive/30 hover:bg-destructive/10 hover:text-destructive"
              >
                <LogOut className="h-4 w-4" />
              </Button>
            </>
          )}
        </div>
      </header>

      <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} initialQuery={search} />
    </>
  )
}

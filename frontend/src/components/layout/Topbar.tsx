import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Bell, Search, Moon, Sun, Activity as ActivityIcon, UserPlus, Building2, FolderPlus, Boxes, FilePlus2, CheckCircle2, XCircle, ChevronRight } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { useTheme } from '../../providers/ThemeProvider'
import { useAppSelector } from '../../store/hooks'
import { activityApi } from '../../api/activity'

const EVENT_ICONS: Record<string, typeof UserPlus> = {
  'user.registered': UserPlus,
  'client.created': Building2,
  'project.created': FolderPlus,
  'workspace.created': Boxes,
  'proposal.created': FilePlus2,
  'proposal.generated': CheckCircle2,
  'proposal.failed': XCircle,
}

function timeAgo(iso: string): string {
  const seconds = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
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
  const { user } = useAppSelector((state) => state.auth)
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [bellOpen, setBellOpen] = useState(false)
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
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const items = data?.data?.items || []

  const runSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const q = search.trim()
    setBellOpen(false)
    if (q) navigate(`/history?q=${encodeURIComponent(q)}`)
    else navigate('/history')
  }

  return (
    <header className="flex h-14 items-center gap-4 border-b bg-background px-6">
      <form onSubmit={runSearch} className="relative flex-1 max-w-md">
        <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
        <Input
          placeholder="Search proposals..."
          className="pl-8"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </form>

      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          title="Toggle theme"
        >
          {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </Button>

        <div className="relative" ref={bellRef}>
          <Button
            variant="ghost"
            size="icon"
            className="relative"
            onClick={() => setBellOpen(!bellOpen)}
            title="Notifications"
          >
            <Bell className="h-4 w-4" />
            {items.length > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-destructive text-[10px] text-destructive-foreground">
                {items.length > 9 ? '9+' : items.length}
              </span>
            )}
          </Button>
          {bellOpen && (
            <div className="absolute right-0 top-11 z-50 w-80 rounded-lg border bg-background shadow-lg">
              <div className="flex items-center justify-between border-b px-4 py-2.5">
                <p className="text-sm font-semibold">Notifications</p>
                <span className="text-xs text-muted-foreground">{items.length} recent</span>
              </div>
              <div className="max-h-80 overflow-y-auto">
                {isLoading ? (
                  <p className="px-4 py-6 text-center text-sm text-muted-foreground">Loading...</p>
                ) : items.length === 0 ? (
                  <p className="px-4 py-6 text-center text-sm text-muted-foreground">No recent activity</p>
                ) : (
                  <ul>
                    {items.map((item: { _id: string; event_type: string; payload?: Record<string, unknown>; occurred_at: string }) => {
                      const Icon = EVENT_ICONS[item.event_type] || ActivityIcon
                      const title = item.payload?.title || item.payload?.name || item.event_type
                      return (
                        <li key={item._id} className="flex items-start gap-3 px-4 py-3 hover:bg-accent/50">
                          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent">
                            <Icon className="h-4 w-4 text-muted-foreground" />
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
                className="flex w-full items-center justify-center gap-1 border-t px-4 py-2.5 text-sm font-medium text-primary hover:bg-accent/50"
              >
                View all activity <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>

        {user && (
          <div className="flex items-center gap-2 border-l pl-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
              {user.name.charAt(0).toUpperCase()}
            </div>
            <span className="hidden text-sm font-medium md:block">{user.name}</span>
          </div>
        )}
      </div>
    </header>
  )
}

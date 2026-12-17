import { NavLink, useNavigate } from 'react-router-dom'
import { cn } from '../../lib/utils'
import { useAppSelector } from '../../store/hooks'
import { useLogout } from '../../hooks/useLogout'
import {
  LayoutDashboard,
  FolderOpen,
  ChevronLeft,
  ChevronRight,
  ScrollText,
  BookOpen,
  Settings,
  Sparkles,
  LogOut,
} from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { BrandLogo } from '../brand/BrandLogo'

const navItems = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/projects', icon: FolderOpen, label: 'Projects & RFPs' },
  { to: '/history', icon: ScrollText, label: 'Proposals' },
  { to: '/knowledge', icon: BookOpen, label: 'Company & Knowledge' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const navigate = useNavigate()
  const { user } = useAppSelector((state) => state.auth)
  const handleLogout = useLogout()

  return (
    <aside
      className={cn(
        'glass-sidebar relative z-20 flex flex-col text-sidebar-foreground transition-all duration-300',
        collapsed ? 'w-[72px]' : 'w-64'
      )}
    >
      {/* Top Champagne Gold hairline accent */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#F4D9A0]/40 to-transparent" />

      <div
        className={cn(
          'flex h-16 items-center border-b border-sidebar-border/80 px-3.5',
          collapsed ? 'justify-center' : 'justify-between'
        )}
      >
        <BrandLogo
          collapsed={collapsed}
          size="md"
          surface="sidebar"
          showTagline={!collapsed}
        />
        {!collapsed && (
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggle}
            aria-label="Collapse sidebar"
            className="h-8 w-8 rounded-lg text-sidebar-foreground/70 hover:bg-sidebar-accent hover:text-[#F4D9A0]"
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
        )}
      </div>

      {collapsed && (
        <div className="flex justify-center pt-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggle}
            aria-label="Expand sidebar"
            className="h-8 w-8 rounded-lg text-sidebar-foreground/70 hover:bg-sidebar-accent hover:text-[#F4D9A0]"
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
        </div>
      )}

      {/* Quick Create CTA (button rather than link to preserve 5 top-level nav links) */}
      <div className="px-3 pt-4 pb-2">
        <button
          type="button"
          onClick={() => navigate('/generate')}
          className={cn(
            'flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#C8792C] via-[#B86B22] to-[#5B4632] px-3 py-2.5 text-sm font-semibold text-[#FFF9F0] shadow-md shadow-[#C8792C]/20 ring-1 ring-[#F4D9A0]/30 transition-all hover:brightness-110 active:scale-[0.99]',
            collapsed && 'px-0'
          )}
          title="New Proposal"
        >
          <Sparkles className="h-4 w-4 shrink-0 text-[#F4D9A0]" />
          {!collapsed && <span>New Proposal</span>}
        </button>
      </div>

      <nav className="flex-1 space-y-1 px-3 py-2">
        {!collapsed && (
          <p className="px-2.5 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-sidebar-foreground/45">
            Workspace
          </p>
        )}
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            title={collapsed ? item.label : undefined}
            className={({ isActive }) =>
              cn(
                'group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-150',
                isActive
                  ? 'bg-gradient-to-r from-[#C8792C]/25 to-[#5B4632]/45 text-[#F4D9A0] ring-1 ring-[#F4D9A0]/25 shadow-sm'
                  : 'text-sidebar-foreground/75 hover:bg-sidebar-accent/80 hover:text-[#F4D9A0]',
                collapsed && 'justify-center px-2'
              )
            }
          >
            <item.icon className="h-[18px] w-[18px] shrink-0 transition-transform duration-150 group-hover:scale-105" />
            {!collapsed && <span className="truncate">{item.label}</span>}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-sidebar-border/80 p-3 space-y-2">
        {user && (
          <button
            type="button"
            onClick={() => navigate('/settings?tab=profile')}
            title="My Profile"
            className={cn(
              'flex w-full items-center gap-3 rounded-xl border border-sidebar-border/60 bg-sidebar-accent/40 p-2 text-left transition-colors hover:border-[#F4D9A0]/25 hover:bg-sidebar-accent',
              collapsed && 'justify-center p-1.5'
            )}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#C8792C] to-[#5B4632] text-xs font-bold text-[#F4D9A0] ring-1 ring-[#F4D9A0]/30">
              {(user.name || 'U').charAt(0).toUpperCase()}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-semibold text-sidebar-foreground">{user.name}</p>
                <p className="truncate text-xs text-sidebar-foreground/60">{user.email}</p>
              </div>
            )}
          </button>
        )}
        <button
          type="button"
          onClick={handleLogout}
          title="Log Out"
          aria-label="Log Out"
          className={cn(
            'flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-sidebar-foreground/75 transition-colors hover:bg-rose-500/15 hover:text-rose-300',
            collapsed && 'justify-center px-2'
          )}
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Log Out</span>}
        </button>
      </div>
    </aside>
  )
}

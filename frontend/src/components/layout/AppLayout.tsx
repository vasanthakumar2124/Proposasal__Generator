import { useEffect, useState } from 'react'
import { Outlet } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'
import { clientsApi } from '../../api/clients'
import { workspacesApi } from '../../api/workspaces'
import { proposalsApi } from '../../api/proposals'
import { activityApi } from '../../api/activity'
import { analyticsApi } from '../../api/analytics'

const LAZY_PAGES = [
  () => import('../../pages/Dashboard'),
  () => import('../../pages/Projects'),
  () => import('../../pages/ProposalHistory'),
  () => import('../../pages/KnowledgeBase'),
  () => import('../../pages/Settings'),
]

export function AppLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)
  const queryClient = useQueryClient()

  useEffect(() => {
    queryClient.prefetchQuery({
      queryKey: ['clients'],
      queryFn: () => clientsApi.list(),
    })
    queryClient.prefetchQuery({
      queryKey: ['workspaces'],
      queryFn: () => workspacesApi.list(),
    })
    queryClient.prefetchQuery({
      queryKey: ['proposals', undefined],
      queryFn: () => proposalsApi.list(0, 100),
    })
    queryClient.prefetchQuery({
      queryKey: ['activity', '', 0],
      queryFn: () => activityApi.list({ skip: 0, limit: 50 }),
    })
    queryClient.prefetchQuery({
      queryKey: ['analytics-dashboard'],
      queryFn: () => analyticsApi.getDashboard(),
    })

    const timer = window.setTimeout(() => {
      LAZY_PAGES.forEach((page) => page().catch(() => undefined))
    }, 2000)

    return () => window.clearTimeout(timer)
  }, [queryClient])

  return (
    <div className="relative flex h-screen overflow-hidden bg-background">
      {/* Subtle warm ambient backdrop so glassmorphic surfaces carry depth */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-[#5B4632]/15 blur-3xl dark:bg-[#5B4632]/25" />
        <div className="absolute right-0 top-1/4 h-80 w-80 rounded-full bg-[#C8792C]/10 blur-3xl dark:bg-[#C8792C]/15" />
        <div className="absolute bottom-0 left-1/3 h-72 w-72 rounded-full bg-[#F4D9A0]/15 blur-3xl dark:bg-[#F4D9A0]/5" />
      </div>

      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
      />

      <div className="relative z-10 flex flex-1 flex-col overflow-hidden">
        <Topbar />
        <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-[1440px]">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}

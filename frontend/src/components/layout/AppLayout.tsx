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
  () => import('../../pages/Workspace'),
  () => import('../../pages/Clients'),
  () => import('../../pages/Projects'),
  () => import('../../pages/ProjectHub'),
  () => import('../../pages/GenerateProposal'),
  () => import('../../pages/ProposalDetail'),
  () => import('../../pages/ProposalHistory'),
  () => import('../../pages/Billing'),
  () => import('../../pages/Analytics'),
  () => import('../../pages/Activity'),
  () => import('../../pages/KnowledgeBase'),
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
    <div className="flex h-screen overflow-hidden bg-background">
      <Sidebar
        collapsed={sidebarCollapsed}
        onToggle={() => setSidebarCollapsed(!sidebarCollapsed)}
      />
      <div className="flex flex-1 flex-col overflow-hidden">
        <Topbar />
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

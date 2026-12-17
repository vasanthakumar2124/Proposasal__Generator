import { lazy, Suspense, useState, useMemo } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useAppSelector } from '../store/hooks'
import { analyticsApi, type AnalyticsOverview } from '../api/analytics'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import {
  FileText, Users, FolderOpen, Plus, Sparkles,
  Trophy, Target, DollarSign, Activity, BarChart3, Zap, Clock, AlertCircle, RefreshCw,
} from 'lucide-react'

const AnalyticsPage = lazy(() => import('./Analytics'))

const STATUS_VARIANTS: Record<string, 'success' | 'warning' | 'default' | 'secondary' | 'outline'> = {
  completed: 'success',
  approved: 'success',
  sent: 'secondary',
  draft: 'outline',
  review: 'default',
  generating: 'warning',
  processing: 'warning',
  error: 'warning',
  won: 'success',
  lost: 'warning',
  no_decision: 'secondary',
  pending: 'outline',
}

const DATE_PRESETS = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'This year', days: 365 },
  { label: 'All time', days: null },
] as const

function StatCard({
  label, value, icon: Icon, description, variant = 'default',
}: {
  label: string
  value: string | number
  icon: React.ComponentType<{ className?: string }>
  description?: string
  variant?: 'default' | 'success' | 'warning' | 'destructive' | 'outline' | 'secondary'
}) {
  const valueColor = variant === 'success' ? 'text-emerald-600 dark:text-emerald-400'
    : variant === 'warning' ? 'text-[#C8792C] dark:text-[#F4D9A0]'
    : variant === 'destructive' ? 'text-rose-600 dark:text-rose-400'
    : ''
  return (
    <Card className="group hover:border-[#C8792C]/40 transition-all">
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#5B4632]/15 text-[#C8792C] dark:bg-[#5B4632]/40 dark:text-[#F4D9A0]">
          <Icon className="h-4 w-4" />
        </div>
      </CardHeader>
      <CardContent>
        <div className={`text-2xl font-bold tracking-tight ${valueColor}`}>{value}</div>
        {description && <p className="text-xs text-muted-foreground mt-1">{description}</p>}
      </CardContent>
    </Card>
  )
}

function MiniBarChart({ data, max }: { data: Array<{ date: string; count: number }>; max: number }) {
  if (data.length === 0) return <p className="text-sm text-muted-foreground">No activity in this period</p>
  const barMax = max || Math.max(...data.map(d => d.count), 1)
  return (
    <div className="flex items-end gap-1 h-24">
      {data.map((d) => (
        <div key={d.date} className="flex-1 flex flex-col items-center gap-1" title={`${d.date}: ${d.count}`}>
          <div
            className="w-full rounded-t bg-gradient-to-t from-[#5B4632] via-[#C8792C] to-[#F4D9A0]"
            style={{ height: `${Math.max(2, (d.count / barMax) * 100)}%`, minHeight: 2 }}
          />
          <span className="text-[10px] text-muted-foreground leading-none">
            {d.date.slice(5)}
          </span>
        </div>
      ))}
    </div>
  )
}

function UsageBar({ used, limit }: { used: number; limit: number }) {
  const pct = limit > 0 ? Math.min(100, (used / limit) * 100) : 0
  const color = pct > 90 ? 'bg-rose-500' : pct > 70 ? 'bg-[#C8792C]' : 'bg-gradient-to-r from-[#5B4632] via-[#C8792C] to-[#F4D9A0]'
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-sm">
        <span>{used} / {limit === 999999 ? '∞' : limit} proposals</span>
        <span className="text-muted-foreground">{Math.round(pct)}%</span>
      </div>
      <div className="w-full h-2 bg-muted rounded-full overflow-hidden">
        <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export default function Dashboard() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const activeTab = searchParams.get('tab') === 'analytics' ? 'analytics' : 'overview'
  const { user } = useAppSelector((state) => state.auth)
  const [datePreset, setDatePreset] = useState<number | null>(30)

  const switchTab = (next: 'overview' | 'analytics') => {
    const nextParams = new URLSearchParams(searchParams)
    if (next === 'overview') nextParams.delete('tab')
    else nextParams.set('tab', next)
    setSearchParams(nextParams, { replace: true })
  }

  const dateParams = useMemo(() => {
    if (datePreset === null) return undefined
    const to = new Date().toISOString()
    const from = new Date(Date.now() - datePreset * 86400000).toISOString()
    return { from, to }
  }, [datePreset])

  const { data: analytics, isLoading, isFetching, error, refetch } = useQuery({
    queryKey: ['analytics-overview', datePreset],
    queryFn: () => analyticsApi.getOverview(dateParams),
    enabled: activeTab === 'overview',
    staleTime: 0,
    refetchOnMount: 'always',
    refetchOnWindowFocus: true,
    refetchInterval: (query) => {
      const recent = query.state.data?.data?.recent_proposals || []
      const hasInFlight = recent.some(
        (p: { status?: string }) => p.status === 'processing' || p.status === 'generating'
      )
      return hasInFlight ? 4000 : false
    },
  })

  if (activeTab === 'analytics') {
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-2 border-b pb-3">
          <button
            type="button"
            onClick={() => switchTab('overview')}
            className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-accent"
          >
            Overview
          </button>
          <button
            type="button"
            onClick={() => switchTab('analytics')}
            className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium bg-primary text-primary-foreground"
          >
            <BarChart3 className="h-4 w-4" /> Detailed Analytics
          </button>
        </div>
        <Suspense fallback={<Skeleton className="h-64" />}>
          <AnalyticsPage />
        </Suspense>
      </div>
    )
  }

  const d: AnalyticsOverview = analytics?.data || ({} as AnalyticsOverview)
  const stats = d.stats || {} as AnalyticsOverview['stats']
  const proposalsByStatus = d.proposals_by_status || []
  const outcome = d.outcome || {} as AnalyticsOverview['outcome']
  const proposalsOverTime = d.proposals_over_time || []
  const bidNoBid = d.bid_no_bid || {} as AnalyticsOverview['bid_no_bid']
  const generation = d.generation || {} as AnalyticsOverview['generation']
  const usage = d.usage || {} as AnalyticsOverview['usage']
  const recentProposals = d.recent_proposals || []

  const maxTimeCount = proposalsOverTime.length > 0
    ? Math.max(...proposalsOverTime.map(p => p.count))
    : 0

  if (error) {
    return (
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <h1 className="text-3xl font-bold tracking-tight">Welcome, {user?.name?.split(' ')[0]}</h1>
        </div>
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="mx-auto h-12 w-12 text-red-400 mb-4" />
            <p className="text-muted-foreground">Failed to load analytics. Connect to the backend to see data.</p>
          </CardContent>
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">
            Welcome, {user?.name?.split(' ')[0]}
          </h1>
          <p className="text-muted-foreground">Here&apos;s your proposal overview</p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => refetch()} disabled={isFetching} title="Refresh analytics">
            <RefreshCw className={`mr-2 h-4 w-4 ${isFetching ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Button variant="outline" onClick={() => switchTab('analytics')}>
            <BarChart3 className="mr-2 h-4 w-4" />
            Analytics
          </Button>
          <Button onClick={() => navigate('/generate')}>
            <Sparkles className="mr-2 h-4 w-4" />
            New Proposal
          </Button>
          <Button variant="outline" onClick={() => navigate('/projects')}>
            <Plus className="mr-2 h-4 w-4" />
            New Project
          </Button>
        </div>
      </div>

      {/* Date Filter */}
      <div className="flex items-center gap-2">
        <Clock className="h-4 w-4 text-muted-foreground" />
        {DATE_PRESETS.map((preset) => (
          <Button
            key={preset.label}
            variant={datePreset === preset.days ? 'default' : 'outline'}
            size="sm"
            onClick={() => setDatePreset(preset.days)}
          >
            {preset.label}
          </Button>
        ))}
      </div>

      {/* KPI Cards */}
      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-28" />)}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <StatCard
            label="Total Proposals"
            value={stats.total_proposals ?? 0}
            icon={FileText}
            description={`${stats.won_proposals ?? 0} won / ${stats.lost_proposals ?? 0} lost`}
          />
          <StatCard
            label="Win Rate"
            value={`${Math.round((stats.win_rate ?? 0) * 100)}%`}
            icon={Trophy}
            description={`${stats.won_proposals ?? 0} of ${(stats.won_proposals ?? 0) + (stats.lost_proposals ?? 0)} decided`}
            variant={stats.win_rate > 0.5 ? 'success' : stats.win_rate > 0.3 ? 'warning' : 'default'}
          />
          <StatCard
            label="Proposal Value"
            value={stats.total_value != null ? `$${(stats.total_value / 1000).toFixed(0)}k` : 'N/A'}
            icon={DollarSign}
            description={stats.average_value != null ? `Avg $${(stats.average_value / 1000).toFixed(0)}k` : 'No budget data'}
          />
          <StatCard
            label="Active Proposals"
            value={(stats.pending_proposals ?? 0) + (stats.no_decision_proposals ?? 0)}
            icon={Activity}
            description="Pending + no decision"
          />
        </div>
      )}

      {/* Activity Over Time + Status Breakdown */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <BarChart3 className="h-5 w-5" /> Proposal Activity
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-24" /> : (
              <MiniBarChart data={proposalsOverTime} max={maxTimeCount} />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Target className="h-5 w-5" /> Proposals by Status
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-24" /> : proposalsByStatus.length === 0 ? (
              <p className="text-sm text-muted-foreground">No proposals yet</p>
            ) : (
              <div className="space-y-3">
                {proposalsByStatus.map((s) => (
                  <div key={s.status} className="flex items-center justify-between">
                    <span className="capitalize text-sm">{s.status}</span>
                    <div className="flex items-center gap-3">
                      <div className="w-32 h-2 bg-muted rounded-full overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-[#5B4632] to-[#C8792C] rounded-full"
                          style={{ width: `${s.percentage}%` }}
                        />
                      </div>
                      <span className="text-sm font-medium w-8 text-right">{s.count}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Won vs Lost + Bid/No-Bid */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Trophy className="h-5 w-5" /> Won vs Lost
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-20" /> : (
              <div className="grid grid-cols-3 gap-4 text-center">
                <div className="p-3 rounded-xl border border-emerald-500/20 bg-emerald-500/10">
                  <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">{outcome.won ?? 0}</div>
                  <div className="text-sm text-emerald-700 dark:text-emerald-300">Won</div>
                </div>
                <div className="p-3 rounded-xl border border-rose-500/20 bg-rose-500/10">
                  <div className="text-2xl font-bold text-rose-600 dark:text-rose-400">{outcome.lost ?? 0}</div>
                  <div className="text-sm text-rose-700 dark:text-rose-300">Lost</div>
                </div>
                <div className="p-3 rounded-xl border border-border/70 bg-muted/50">
                  <div className="text-2xl font-bold text-foreground/80">{outcome.no_decision ?? 0}</div>
                  <div className="text-sm text-muted-foreground">No Decision</div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Zap className="h-5 w-5" /> Bid / No-Bid
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-20" /> : (
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-4 text-center">
                  <div className="p-3 rounded-xl border border-emerald-500/20 bg-emerald-500/10">
                    <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">{bidNoBid.bid ?? 0}</div>
                    <div className="text-sm text-emerald-700 dark:text-emerald-300">Bid</div>
                  </div>
                  <div className="p-3 rounded-xl border border-[#C8792C]/25 bg-[#C8792C]/10">
                    <div className="text-2xl font-bold text-[#C8792C] dark:text-[#F4D9A0]">{bidNoBid.conditional ?? 0}</div>
                    <div className="text-sm text-[#9A581B] dark:text-[#F4D9A0]/80">Conditional</div>
                  </div>
                  <div className="p-3 rounded-xl border border-rose-500/20 bg-rose-500/10">
                    <div className="text-2xl font-bold text-rose-600 dark:text-rose-400">{bidNoBid.no_bid ?? 0}</div>
                    <div className="text-sm text-rose-700 dark:text-rose-300">No Bid</div>
                  </div>
                </div>
                {bidNoBid.average_score > 0 && (
                  <div className="flex justify-between text-sm text-muted-foreground pt-2 border-t">
                    <span>Avg Score: {bidNoBid.average_score.toFixed(1)}</span>
                    {bidNoBid.average_margin_pct != null && (
                      <span>Avg Margin: {bidNoBid.average_margin_pct.toFixed(1)}%</span>
                    )}
                  </div>
                )}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Generation Stats + Usage */}
      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Sparkles className="h-5 w-5" /> Generation Stats
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-20" /> : generation.total_generated > 0 ? (
              <div className="space-y-3">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <div className="text-sm text-muted-foreground">Total Generated</div>
                    <div className="text-lg font-semibold">{generation.total_generated}</div>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground">Success Rate</div>
                    <div className="text-lg font-semibold">{Math.round(generation.success_rate * 100)}%</div>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground">Failed</div>
                    <div className="text-lg font-semibold text-red-600">{generation.failed}</div>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground">LLM Calls</div>
                    <div className="text-lg font-semibold">{generation.total_llm_calls}</div>
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">No generations yet</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Users className="h-5 w-5" /> Usage & Billing
            </CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? <Skeleton className="h-20" /> : (
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium capitalize">{usage.plan || 'free'} Plan</span>
                  <Badge variant="outline">{usage.period}</Badge>
                </div>
                <UsageBar used={usage.proposals_used} limit={usage.proposals_limit} />
                <div className="grid grid-cols-2 gap-4 text-sm">
                  <div>
                    <span className="text-muted-foreground">Remaining:</span>{' '}
                    <span className="font-medium">{usage.proposals_limit === 999999 ? '∞' : usage.proposals_remaining}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">LLM Calls:</span>{' '}
                    <span className="font-medium">{usage.llm_calls}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Tokens:</span>{' '}
                    <span className="font-medium">{usage.total_tokens > 0 ? `${(usage.total_tokens / 1000).toFixed(0)}k` : '0'}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">Cost:</span>{' '}
                    <span className="font-medium">{usage.total_cost > 0 ? `$${usage.total_cost.toFixed(2)}` : '$0.00'}</span>
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Recent Proposals */}
      <Card>
        <CardHeader>
          <CardTitle>Recent Proposals</CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map(i => <Skeleton key={i} className="h-14" />)}
            </div>
          ) : recentProposals.length === 0 ? (
            <div className="py-8 text-center">
              <p className="text-muted-foreground">No proposals yet. Generate your first one!</p>
              <Button onClick={() => navigate('/generate')} className="mt-4">
                <Sparkles className="mr-2 h-4 w-4" />
                Generate Proposal
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
              {recentProposals.map((proposal) => (
                <div
                  key={proposal.id}
                  className="flex items-center justify-between rounded-lg border p-3 transition-colors hover:bg-muted/50 cursor-pointer"
                  onClick={() => navigate(`/proposals/${proposal.id}`)}
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-medium truncate">{proposal.title}</p>
                    <p className="text-sm text-muted-foreground">
                      {proposal.created_at ? new Date(proposal.created_at).toLocaleDateString() : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {proposal.outcome && proposal.outcome !== 'pending' && (
                      <Badge variant={STATUS_VARIANTS[proposal.outcome] || 'outline'}>
                        {proposal.outcome}
                      </Badge>
                    )}
                    <Badge variant={STATUS_VARIANTS[proposal.status] || 'outline'}>
                      {proposal.status}
                    </Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}

import { useState, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { analyticsApi, type AnalyticsOverview } from '../api/analytics'
import { formatCompactINR } from '../lib/currency'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import {
  FileText, Users, FolderOpen, TrendingUp, BarChart3, Trophy, Clock,
  Zap, IndianRupee, Activity, AlertCircle,
} from 'lucide-react'

const DATE_PRESETS = [
  { label: 'Last 7 days', days: 7 },
  { label: 'Last 30 days', days: 30 },
  { label: 'Last 90 days', days: 90 },
  { label: 'This year', days: 365 },
  { label: 'All time', days: null },
] as const

function StatCard({
  title, value, icon: Icon, description,
}: {
  title: string; value: string | number; icon: React.ComponentType<{ className?: string }>; description?: string
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
        <Icon className="h-4 w-4 text-muted-foreground" />
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold">{value}</div>
        {description && <p className="text-xs text-muted-foreground mt-1">{description}</p>}
      </CardContent>
    </Card>
  )
}

export default function AnalyticsPage() {
  const [datePreset, setDatePreset] = useState<number | null>(30)

  const dateParams = useMemo(() => {
    if (datePreset === null) return undefined
    const to = new Date().toISOString()
    const from = new Date(Date.now() - datePreset * 86400000).toISOString()
    return { from, to }
  }, [datePreset])

  const { data, isLoading, error } = useQuery({
    queryKey: ['analytics-overview', datePreset],
    queryFn: () => analyticsApi.getOverview(dateParams),
  })

  if (isLoading) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Analytics</h1>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-28" />)}
        </div>
        <Skeleton className="h-64" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Analytics</h1>
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="mx-auto h-12 w-12 text-red-400 mb-4" />
            <p className="text-muted-foreground">Failed to load analytics. Connect to the backend to see data.</p>
          </CardContent>
        </Card>
      </div>
    )
  }

  const d: AnalyticsOverview = data?.data || ({} as AnalyticsOverview)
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

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Analytics</h1>
        <div className="flex items-center gap-2">
          <Badge variant="outline" className="capitalize">{usage.plan || 'free'}</Badge>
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

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard title="Total Proposals" value={stats.total_proposals ?? 0} icon={FileText} description="All time" />
        <StatCard title="Win Rate" value={`${Math.round((stats.win_rate ?? 0) * 100)}%`} icon={Trophy} description={`${stats.won_proposals ?? 0} won / ${(stats.won_proposals ?? 0) + (stats.lost_proposals ?? 0)} decided`} />
        <StatCard title="Proposal Value" value={stats.total_value != null ? formatCompactINR(stats.total_value) : 'N/A'} icon={IndianRupee} description={stats.average_value != null ? `Avg ${formatCompactINR(stats.average_value)}` : 'No budget data'} />
        <StatCard title="Clients" value={outcome.won ?? 0} icon={Users} description="Won proposals" />
      </div>

      <Card>
        <CardHeader><CardTitle className="text-lg flex items-center gap-2"><TrendingUp className="h-5 w-5" /> Outcomes</CardTitle></CardHeader>
        <CardContent>
          {outcome.won === 0 && outcome.lost === 0 ? (
            <p className="text-gray-400 text-sm">No outcomes recorded yet. Mark proposals as won or lost to see win rates.</p>
          ) : (
            <div className="grid gap-6 md:grid-cols-2">
              <div>
                <div className="grid grid-cols-3 gap-4 text-center mb-4">
                  <div className="p-3 rounded-lg bg-emerald-500/15">
                    <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">{outcome.won ?? 0}</div>
                    <div className="text-sm text-emerald-700 dark:text-emerald-300">Won</div>
                  </div>
                  <div className="p-3 rounded-lg bg-destructive/15">
                    <div className="text-2xl font-bold text-destructive">{outcome.lost ?? 0}</div>
                    <div className="text-sm text-destructive/90">Lost</div>
                  </div>
                  <div className="p-3 rounded-lg bg-muted">
                    <div className="text-2xl font-bold text-foreground">{outcome.no_decision ?? 0}</div>
                    <div className="text-sm text-muted-foreground">No Decision</div>
                  </div>
                </div>
              </div>
              <div>
                <h4 className="text-sm font-medium text-muted-foreground mb-2">Bid/No-Bid Analysis</h4>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between"><span>Bid</span><span className="font-medium">{bidNoBid.bid ?? 0}</span></div>
                  <div className="flex justify-between"><span>Conditional</span><span className="font-medium">{bidNoBid.conditional ?? 0}</span></div>
                  <div className="flex justify-between"><span>No Bid</span><span className="font-medium">{bidNoBid.no_bid ?? 0}</span></div>
                  {bidNoBid.average_score > 0 && <div className="flex justify-between"><span>Avg Score</span><span className="font-medium">{bidNoBid.average_score.toFixed(1)}</span></div>}
                </div>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-lg flex items-center gap-2"><BarChart3 className="h-5 w-5" /> Proposals by Status</CardTitle></CardHeader>
          <CardContent>
            {proposalsByStatus.length === 0 ? (
              <p className="text-gray-400 text-sm">No proposals yet</p>
            ) : (
              <div className="space-y-3">
                {proposalsByStatus.map((s) => (
                  <div key={s.status} className="flex items-center justify-between">
                    <span className="capitalize text-sm">{s.status}</span>
                    <div className="flex items-center gap-3">
                      <div className="w-32 h-2 bg-muted rounded-full overflow-hidden">
                        <div className="h-full bg-primary rounded-full" style={{ width: `${s.percentage}%` }} />
                      </div>
                      <span className="text-sm font-medium w-8 text-right">{s.count}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-lg flex items-center gap-2"><Activity className="h-5 w-5" /> Activity Over Time</CardTitle></CardHeader>
          <CardContent>
            {proposalsOverTime.length === 0 ? (
              <p className="text-gray-400 text-sm">No activity in this period</p>
            ) : (
              <div className="flex items-end gap-1 h-24">
                {proposalsOverTime.map((pt) => (
                  <div key={pt.date} className="flex-1 flex flex-col items-center gap-1" title={`${pt.date}: ${pt.count}`}>
                    <div className="w-full bg-blue-500 rounded-t" style={{ height: `${Math.max(2, (pt.count / (maxTimeCount || 1)) * 100)}%`, minHeight: 2 }} />
                    <span className="text-[10px] text-muted-foreground leading-none">{pt.date.slice(5)}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader><CardTitle className="text-sm">Generation Stats</CardTitle></CardHeader>
          <CardContent>
            {generation.total_generated > 0 ? (
              <div className="space-y-2 text-sm">
                <div className="flex justify-between"><span>Total Generated</span><span className="font-medium">{generation.total_generated}</span></div>
                <div className="flex justify-between"><span>Success Rate</span><span className="font-medium">{Math.round(generation.success_rate * 100)}%</span></div>
                <div className="flex justify-between"><span>Failed</span><span className="font-medium text-red-600">{generation.failed}</span></div>
              </div>
            ) : <p className="text-gray-400 text-sm">No generations yet</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="text-sm">Usage</CardTitle></CardHeader>
          <CardContent>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between"><span>Plan</span><Badge variant="outline" className="capitalize">{usage.plan || 'free'}</Badge></div>
              <div className="flex justify-between"><span>Proposals Used</span><span className="font-medium">{usage.proposals_used} / {usage.proposals_limit === 999999 ? '∞' : usage.proposals_limit}</span></div>
              <div className="flex justify-between"><span>LLM Calls</span><span className="font-medium">{usage.llm_calls}</span></div>
              <div className="flex justify-between"><span>Cost</span><span className="font-medium">{usage.total_cost > 0 ? `$${usage.total_cost.toFixed(2)}` : '$0.00'}</span></div>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle className="text-sm">Recent Proposals</CardTitle></CardHeader>
          <CardContent>
            {recentProposals.length === 0 ? (
              <p className="text-gray-400 text-sm">No proposals</p>
            ) : (
              <ul className="space-y-2">
                {recentProposals.slice(0, 5).map((p) => (
                  <li key={p.id} className="text-sm truncate flex items-center justify-between">
                    <span className="truncate">{p.title}</span>
                    <Badge variant="outline" className="text-xs ml-2 capitalize">{p.status}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

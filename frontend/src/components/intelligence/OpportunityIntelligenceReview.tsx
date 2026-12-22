import { useState } from 'react'
import { intelligenceApi } from '../../api/intelligence'
import { conflictIdentity } from '../../types/intelligence'
import type {
  IntelligenceDecisionCreate,
  OpportunityIntelligence,
} from '../../types/intelligence'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../ui/Card'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { AlertTriangle, CheckCircle2, ShieldAlert, Sparkles } from 'lucide-react'

interface OpportunityIntelligenceReviewProps {
  intelligence: OpportunityIntelligence
  projectId?: string | null
  rfpId?: string | null
  source: 'manual' | 'rfp'
  clientInput?: string
  readOnly?: boolean
  onIntelligenceUpdate?: (updated: OpportunityIntelligence) => void
  onContinue?: () => void
}

type TabKey = 'overview' | 'requirements' | 'gaps' | 'conflicts' | 'risks' | 'strategy'

const TABS: Array<{ key: TabKey; label: string }> = [
  { key: 'overview', label: 'Overview' },
  { key: 'requirements', label: 'Requirements' },
  { key: 'gaps', label: 'Gaps' },
  { key: 'conflicts', label: 'Conflicts' },
  { key: 'risks', label: 'Risks' },
  { key: 'strategy', label: 'Strategy' },
]

export function OpportunityIntelligenceReview({
  intelligence,
  projectId,
  rfpId,
  source,
  clientInput,
  readOnly = false,
  onIntelligenceUpdate,
  onContinue,
}: OpportunityIntelligenceReviewProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('overview')
  const [saving, setSaving] = useState(false)
  const [decisionError, setDecisionError] = useState<string | null>(null)
  const [gapAnswers, setGapAnswers] = useState<Record<string, string>>({})

  const readiness = intelligence?.readiness ?? {
    state: 'ready' as const,
    score: 0,
    reasons: [],
    warnings: [],
    blocking: [],
  }
  const isBlocked = readiness.state === 'blocked'
  const readinessLabel =
    readiness.state === 'blocked'
      ? 'BLOCKED'
      : readiness.state === 'ready_with_warnings'
        ? 'READY WITH WARNINGS'
        : 'READY'

  const readinessVariant =
    readiness.state === 'blocked'
      ? 'destructive'
      : readiness.state === 'ready_with_warnings'
        ? 'warning'
        : 'success'

  const submitDecisions = async (decisions: IntelligenceDecisionCreate[]) => {
    if (readOnly || !projectId) return
    setSaving(true)
    setDecisionError(null)
    try {
      const res = await intelligenceApi.saveDecisions(projectId, {
        source,
        rfp_id: rfpId ?? null,
        client_input: source === 'manual' ? (clientInput ?? '') : null,
        decisions,
      })
      if (res?.data?.intelligence && onIntelligenceUpdate) {
        onIntelligenceUpdate(res.data.intelligence)
      }
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Failed to save review decision'
      setDecisionError(msg)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section
      aria-label="Opportunity Intelligence Review"
      className="space-y-4"
    >
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-lg">
                Opportunity Intelligence Review
                <Badge variant={readinessVariant}>{readinessLabel}</Badge>
              </CardTitle>
              <CardDescription>
                Review extracted requirements, gaps, conflicts, and risks before generating.
              </CardDescription>
            </div>
            <div className="text-right">
              <p className="text-xs uppercase tracking-wide text-muted-foreground">
                Intelligence Score
              </p>
              <p className="text-2xl font-bold">{readiness.score ?? intelligence.score?.overall ?? 0}</p>
            </div>
          </div>

          <div role="tablist" aria-label="Intelligence sections" className="flex flex-wrap gap-1 pt-2 border-t">
            {TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={activeTab === t.key}
                onClick={() => setActiveTab(t.key)}
                className={`px-3 py-1.5 text-sm rounded-md font-medium transition-colors ${
                  activeTab === t.key
                    ? 'bg-primary text-primary-foreground'
                    : 'text-muted-foreground hover:bg-muted'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {decisionError && (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive" role="alert">
              {decisionError}
            </div>
          )}

          {activeTab === 'overview' && (
            <div className="space-y-4">
              {readiness.blocking.length > 0 && (
                <div className="rounded-md border border-destructive/40 bg-destructive/10 p-3 space-y-1">
                  <p className="text-sm font-semibold text-destructive flex items-center gap-1.5">
                    <ShieldAlert className="h-4 w-4" /> Blocking Issues
                  </p>
                  <ul className="list-disc pl-5 text-sm text-destructive/90 space-y-0.5">
                    {readiness.blocking.map((b, i) => (
                      <li key={i}>{b}</li>
                    ))}
                  </ul>
                </div>
              )}

              {readiness.warnings.length > 0 && (
                <div className="rounded-md border border-amber-500/35 bg-amber-500/10 p-3 space-y-1">
                  <p className="text-sm font-semibold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4" /> Warnings
                  </p>
                  <ul className="list-disc pl-5 text-sm text-amber-800/90 dark:text-amber-200/90 space-y-0.5">
                    {readiness.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}

              {readiness.reasons.length > 0 && (
                <div className="rounded-md border border-emerald-500/35 bg-emerald-500/10 p-3 space-y-1">
                  <p className="text-sm font-semibold text-emerald-800 dark:text-emerald-300 flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4" /> Readiness Summary
                  </p>
                  <ul className="list-disc pl-5 text-sm text-emerald-800/90 dark:text-emerald-200/90 space-y-0.5">
                    {readiness.reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Requirements</p>
                  <p className="text-lg font-semibold">{intelligence.requirements_detail.length}</p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Open Gaps</p>
                  <p className="text-lg font-semibold">
                    {intelligence.gaps.filter((g) => g.status === 'open').length}
                  </p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Conflicts</p>
                  <p className="text-lg font-semibold">{intelligence.conflicts.length}</p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Risks</p>
                  <p className="text-lg font-semibold">{intelligence.risks.length}</p>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'requirements' && (
            <div className="space-y-2">
              {intelligence.requirements_detail.length === 0 ? (
                <p className="text-sm text-muted-foreground">No structured requirements extracted.</p>
              ) : (
                intelligence.requirements_detail.map((req) => (
                  <div key={req.id} className="rounded-md border p-3 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-sm">{req.title || req.id}</span>
                      <div className="flex items-center gap-1.5">
                        <Badge variant="outline">{req.category}</Badge>
                        <Badge variant={req.mandatory ? 'destructive' : 'secondary'}>
                          {req.priority}
                        </Badge>
                      </div>
                    </div>
                    <p className="text-sm text-muted-foreground">{req.description}</p>
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === 'gaps' && (
            <div className="space-y-3">
              {intelligence.gaps.length === 0 ? (
                <p className="text-sm text-muted-foreground">No information gaps detected.</p>
              ) : (
                intelligence.gaps.map((gap) => (
                  <div key={gap.id} className="rounded-md border p-3 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-sm">{gap.field}</span>
                      <div className="flex items-center gap-1.5">
                        <Badge variant={gap.priority === 'high' ? 'destructive' : 'warning'}>
                          {gap.priority}
                        </Badge>
                        <Badge variant="outline">{gap.status}</Badge>
                      </div>
                    </div>
                    <p className="text-sm text-muted-foreground">{gap.description}</p>
                    {!readOnly && projectId && gap.status === 'open' && (
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <input
                          type="text"
                          value={gapAnswers[gap.id] || ''}
                          onChange={(e) =>
                            setGapAnswers((prev) => ({ ...prev, [gap.id]: e.target.value }))
                          }
                          placeholder="Provide answer..."
                          className="flex-1 min-w-[180px] rounded-md border px-2.5 py-1 text-xs"
                        />
                        {gapAnswers[gap.id]?.trim() && (
                          <Button
                            size="sm"
                            variant="default"
                            disabled={saving}
                            onClick={() =>
                              submitDecisions([
                                {
                                  decision_type: 'GAP_ANSWERED',
                                  target_id: gap.id,
                                  value: { answer: gapAnswers[gap.id].trim() },
                                  reason: '',
                                },
                              ])
                            }
                          >
                            Save Answer
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={saving}
                          onClick={() =>
                            submitDecisions([
                              {
                                decision_type: 'GAP_MARKED_KNOWN',
                                target_id: gap.id,
                                value: {},
                                reason: '',
                              },
                            ])
                          }
                        >
                          Mark as Known
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={saving}
                          onClick={() =>
                            submitDecisions([
                              {
                                decision_type: 'GAP_DISMISSED',
                                target_id: gap.id,
                                value: {},
                                reason: '',
                              },
                            ])
                          }
                        >
                          Dismiss
                        </Button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === 'conflicts' && (
            <div className="space-y-3">
              {intelligence.conflicts.length === 0 ? (
                <p className="text-sm text-muted-foreground">No conflicts detected.</p>
              ) : (
                intelligence.conflicts.map((conflict, idx) => {
                  const targetId = conflictIdentity(conflict)
                  return (
                    <div key={`${targetId}-${idx}`} className="rounded-md border p-3 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-sm">{conflict.conflict_type}</span>
                        <div className="flex items-center gap-1.5">
                          <Badge variant={conflict.severity === 'high' ? 'destructive' : 'warning'}>
                            {conflict.severity}
                          </Badge>
                          <Badge variant="outline">{conflict.resolution_status}</Badge>
                        </div>
                      </div>
                      <p className="text-sm text-muted-foreground">{conflict.description}</p>
                      {!readOnly && projectId && (conflict.resolution_status === 'open' || conflict.resolution_status === 'unresolved') && (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={saving}
                            onClick={() =>
                              submitDecisions([
                                {
                                  decision_type: 'CONFLICT_RESOLVED',
                                  target_id: targetId,
                                  value: {},
                                  reason: '',
                                },
                              ])
                            }
                          >
                            Resolve
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={saving}
                            onClick={() =>
                              submitDecisions([
                                {
                                  decision_type: 'CONFLICT_ACCEPTED',
                                  target_id: targetId,
                                  value: {},
                                  reason: '',
                                },
                              ])
                            }
                          >
                            Accept Risk
                          </Button>
                        </div>
                      )}
                    </div>
                  )
                })
              )}
            </div>
          )}

          {activeTab === 'risks' && (
            <div className="space-y-2">
              {intelligence.risks.length === 0 ? (
                <p className="text-sm text-muted-foreground">No risks flagged.</p>
              ) : (
                intelligence.risks.map((risk) => (
                  <div key={risk.id} className="rounded-md border p-3 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-sm">{risk.title}</span>
                      <Badge variant={risk.severity === 'high' ? 'destructive' : 'warning'}>
                        {risk.severity}
                      </Badge>
                    </div>
                    <p className="text-sm text-muted-foreground">{risk.description}</p>
                    {risk.mitigation && (
                      <p className="text-xs text-muted-foreground">
                        Mitigation: {risk.mitigation}
                      </p>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {activeTab === 'strategy' && (
            <div className="space-y-3 text-sm">
              {intelligence.win_strategy.win_themes.length > 0 && (
                <div>
                  <p className="font-medium mb-1">Win Themes</p>
                  <ul className="list-disc pl-5 space-y-1 text-muted-foreground">
                    {intelligence.win_strategy.win_themes.map((wt, i) => (
                      <li key={i}>
                        <span className="font-medium text-foreground">{wt.theme}:</span> {wt.description}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {intelligence.win_strategy.differentiators.length > 0 && (
                <div>
                  <p className="font-medium mb-1">Differentiators</p>
                  <ul className="list-disc pl-5 space-y-1 text-muted-foreground">
                    {intelligence.win_strategy.differentiators.map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </div>
              )}
              {intelligence.win_strategy.win_themes.length === 0 &&
                intelligence.win_strategy.differentiators.length === 0 && (
                  <p className="text-muted-foreground">No win-strategy highlights recorded yet.</p>
                )}
            </div>
          )}

          {onContinue && (
            <div className="flex justify-end pt-3 border-t">
              <Button
                size="lg"
                disabled={isBlocked || saving}
                onClick={onContinue}
              >
                {isBlocked ? (
                  'Resolve issues to continue'
                ) : (
                  <>
                    Generate Proposal <Sparkles className="h-4 w-4 ml-2" />
                  </>
                )}
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </section>
  )
}

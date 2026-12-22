import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { billingApi } from '../api/billing'
import { Button } from '../components/ui/Button'
import { Card, CardContent, CardHeader, CardTitle, CardDescription, CardFooter } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { Check, Loader2, CreditCard, Gauge, Zap, Coins, FileText, AlertCircle, Clock } from 'lucide-react'

const PLAN_FEATURES: Record<string, string[]> = {
  free: ['3 proposals/month', 'HTML exports', 'Basic templates', 'Community support'],
  starter: ['20 proposals/month', 'HTML + PDF exports', 'All templates', 'Email support'],
  professional: ['100 proposals/month', 'All export formats', 'Priority support', 'Advanced analytics', 'Custom branding'],
  enterprise: ['Unlimited proposals', 'All export formats', 'API access', 'Dedicated support', 'Custom branding', 'SSO', 'SLA guarantee'],
}

const STATUS_LABELS: Record<string, { label: string; color: string }> = {
  active: { label: 'Active', color: 'border-emerald-500/25 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300' },
  past_due: { label: 'Past Due', color: 'border-amber-500/25 bg-amber-500/15 text-amber-800 dark:text-amber-300' },
  canceled: { label: 'Canceled', color: 'border-destructive/25 bg-destructive/15 text-destructive' },
  trialing: { label: 'Trialing', color: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300' },
  unpaid: { label: 'Unpaid', color: 'border-destructive/25 bg-destructive/15 text-destructive' },
  incomplete: { label: 'Pending', color: 'border-border bg-muted text-muted-foreground' },
}

function PlanCard({
  plan,
  currentPlan,
  onSelect,
  loading,
}: {
  plan: { id: string; name: string; price_monthly: number; price_yearly: number }
  currentPlan?: string
  onSelect: () => void
  loading: boolean
}) {
  const isCurrent = currentPlan === plan.id
  const features = PLAN_FEATURES[plan.id] || []

  return (
    <Card className={`relative flex flex-col ${isCurrent ? 'ring-2 ring-blue-500' : ''}`}>
      {isCurrent && (
        <Badge className="absolute -top-3 left-1/2 -translate-x-1/2 bg-blue-600">
          Current Plan
        </Badge>
      )}
      <CardHeader>
        <CardTitle className="text-xl">{plan.name}</CardTitle>
        <CardDescription>{plan.id === 'free' ? 'Get started' : 'For growing teams'}</CardDescription>
      </CardHeader>
      <CardContent className="flex-1">
        <div className="mb-4">
          {plan.price_monthly === 0 ? (
            <span className="text-3xl font-bold">Free</span>
          ) : (
            <>
              <span className="text-3xl font-bold">${plan.price_monthly}</span>
              <span className="text-gray-500 ml-1">/month</span>
            </>
          )}
        </div>
        {plan.price_yearly > 0 && (
          <p className="text-sm text-gray-500 mb-4">${plan.price_yearly}/year (save ${(plan.price_monthly * 12 - plan.price_yearly)})</p>
        )}
        <ul className="space-y-2">
          {features.map((f) => (
            <li key={f} className="flex items-center gap-2 text-sm">
              <Check className="h-4 w-4 text-green-500 flex-shrink-0" />
              {f}
            </li>
          ))}
        </ul>
      </CardContent>
      <CardFooter>
        {plan.id === 'free' ? (
          <Button variant="outline" className="w-full" disabled={isCurrent}>
            {isCurrent ? 'Active' : 'Downgrade'}
          </Button>
        ) : (
          <Button
            className="w-full"
            variant={isCurrent ? 'outline' : 'default'}
            disabled={loading}
            onClick={onSelect}
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
            {isCurrent ? 'Manage' : `Choose ${plan.name}`}
          </Button>
        )}
      </CardFooter>
    </Card>
  )
}

export default function BillingPage() {
  const [interval, setInterval] = useState<'month' | 'year'>('month')
  const [pendingPlan, setPendingPlan] = useState<string | null>(null)
  const queryClient = useQueryClient()

  const { data: plansData } = useQuery({
    queryKey: ['billing-plans'],
    queryFn: () => billingApi.getPlans(),
  })

  const { data: subData, isLoading: subLoading } = useQuery({
    queryKey: ['subscription'],
    queryFn: () => billingApi.getSubscription(),
  })

  const { data: usageData } = useQuery({
    queryKey: ['usage'],
    queryFn: () => billingApi.getUsage(),
  })

  const checkout = useMutation({
    mutationFn: (planId: string) => billingApi.createCheckout(planId, interval),
    onSuccess: (data) => {
      const url = data.data?.url || data.data?.data?.url
      if (url) window.location.href = url
    },
    onSettled: () => setPendingPlan(null),
  })

  const cancelMutation = useMutation({
    mutationFn: () => billingApi.cancelSubscription(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['subscription'] }),
  })

  const plans = plansData?.data?.plans || plansData?.data?.data?.plans || []
  const subscription = subData?.data?.plan_id || subData?.data?.data?.plan_id || 'free'
  const subStatus = subData?.data?.status || subData?.data?.data?.status || 'active'
  const cancelAtEnd = subData?.data?.cancel_at_period_end || subData?.data?.data?.cancel_at_period_end || false
  const periodEnd = subData?.data?.current_period_end || subData?.data?.data?.current_period_end

  const usage = usageData?.data?.usage || {}
  const usageLimits = usageData?.data?.limits || {}
  const proposalsRemaining = usageData?.data?.proposals_remaining ?? null
  const proposalLimit = usageLimits?.proposals_per_month ?? 0
  const proposalsUsed = usage?.proposals_generated ?? 0
  const usagePct = proposalLimit > 0 ? Math.min(100, Math.round((proposalsUsed / proposalLimit) * 100)) : 0

  const statusInfo = STATUS_LABELS[subStatus]
  const isPaidPlan = subscription !== 'free'

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Billing & Plans</h1>
          <p className="text-gray-500">Choose the right plan for your team</p>
        </div>
        <Button variant="outline" onClick={() => billingApi.getPortalUrl().then(r => {
          const url = r.data?.url || r.data?.data?.url
          if (url) window.location.href = url
        })}>
          <CreditCard className="h-4 w-4 mr-2" /> Billing Portal
        </Button>
      </div>

      {statusInfo && isPaidPlan && (
        <Card>
          <CardContent className="py-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className={`px-3 py-1 rounded-full text-sm font-medium ${statusInfo.color}`}>
                  {statusInfo.label}
                </div>
                <span className="text-sm text-gray-600">
                  {subscription.charAt(0).toUpperCase() + subscription.slice(1)} Plan
                </span>
              </div>
              <div className="flex items-center gap-4">
                {cancelAtEnd && periodEnd && (
                  <div className="flex items-center gap-2 text-sm text-amber-600">
                    <Clock className="h-4 w-4" />
                    Cancels {new Date(periodEnd).toLocaleDateString()}
                  </div>
                )}
                {isPaidPlan && subStatus === 'active' && !cancelAtEnd && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-red-600 hover:text-red-700"
                    disabled={cancelMutation.isPending}
                    onClick={() => {
                      if (window.confirm('Cancel your subscription? You will retain access until the end of the billing period.')) {
                        cancelMutation.mutate()
                      }
                    }}
                  >
                    {cancelMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin mr-1" /> : null}
                    Cancel Subscription
                  </Button>
                )}
              </div>
            </div>
            {subStatus === 'past_due' && (
              <div className="mt-3 flex items-center gap-2 text-sm text-amber-600 bg-amber-50 rounded-md p-3">
                <AlertCircle className="h-4 w-4" />
                Your last payment failed. Please update your payment method in the Billing Portal.
              </div>
            )}
            {cancelMutation.isSuccess && (
              <div className="mt-3 text-sm text-green-600 bg-green-50 rounded-md p-3">
                Subscription will be canceled at the end of the billing period.
              </div>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Gauge className="h-5 w-5 text-blue-600" /> Usage ({usageData?.data?.period || ''})
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-4">
            <div className="flex justify-between text-sm mb-1.5">
              <span className="font-medium">Proposals generated</span>
              <span className="text-muted-foreground">{proposalsUsed} of {proposalLimit}</span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-muted">
              <div
                className={`h-2.5 rounded-full ${usagePct >= 100 ? 'bg-red-500' : usagePct >= 80 ? 'bg-amber-500' : 'bg-primary'}`}
                style={{ width: `${usagePct}%` }}
              />
            </div>
            {proposalsRemaining !== null && (
              <p className="text-xs text-muted-foreground mt-1.5">
                {proposalsRemaining > 0
                  ? `${proposalsRemaining} proposal${proposalsRemaining === 1 ? '' : 's'} remaining this month`
                  : 'You have reached your plan limit this month'}
              </p>
            )}
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="flex items-center gap-3 rounded-lg border p-3">
              <Zap className="h-5 w-5 text-amber-500 shrink-0" />
              <div>
                <p className="text-xs text-gray-500">LLM calls</p>
                <p className="text-lg font-semibold">{usage?.llm_calls ?? 0}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 rounded-lg border p-3">
              <FileText className="h-5 w-5 text-blue-500 shrink-0" />
              <div>
                <p className="text-xs text-gray-500">Tokens used</p>
                <p className="text-lg font-semibold">{((usage?.input_tokens ?? 0) + (usage?.output_tokens ?? 0)).toLocaleString()}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 rounded-lg border p-3">
              <Coins className="h-5 w-5 text-green-500 shrink-0" />
              <div>
                <p className="text-xs text-gray-500">AI cost</p>
                <p className="text-lg font-semibold">${(usage?.cost ?? 0).toFixed(4)}</p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      <div className="flex gap-2 justify-center">
        <Button
          variant={interval === 'month' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setInterval('month')}
        >Monthly</Button>
        <Button
          variant={interval === 'year' ? 'default' : 'outline'}
          size="sm"
          onClick={() => setInterval('year')}
        >Annual <Badge variant="secondary" className="ml-1">Save ~17%</Badge></Button>
      </div>

      {subLoading ? (
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map(i => <Skeleton key={i} className="h-80" />)}
        </div>
      ) : (
        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
          {plans.map((plan: { id: string; name: string; price_monthly: number; price_yearly: number }) => (
            <PlanCard
              key={plan.id}
              plan={plan}
              currentPlan={subscription}
              onSelect={() => {
                const isCurrent = subscription === plan.id
                if (isCurrent && !window.confirm(`Switch billing to the ${plan.name} plan with the current billing interval?`)) {
                  return
                }
                setPendingPlan(plan.id)
                checkout.mutate(plan.id)
              }}
              loading={checkout.isPending && pendingPlan === plan.id}
            />
          ))}
        </div>
      )}
    </div>
  )
}

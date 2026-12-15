import { lazy, Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { organizationsApi } from '../api/organizations'
import { billingApi } from '../api/billing'
import { notificationsApi, type NotificationPreferences } from '../api/notifications'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../hooks/useToast'
import { Toast } from '../components/ui/Toast'
import { useAppSelector } from '../store/hooks'
import { Building2, Palette, Settings2, Gauge, ShieldAlert, Loader2, Bell, Users, CreditCard, FolderOpen, Activity as ActivityIcon, User as UserIcon } from 'lucide-react'

const WorkspacePage = lazy(() => import('./Workspace'))
const TeamPage = lazy(() => import('./Team'))
const BillingPage = lazy(() => import('./Billing'))
const ActivityPage = lazy(() => import('./Activity'))
const ProfilePage = lazy(() => import('./Profile'))

type SettingsTab = 'general' | 'workspaces' | 'team' | 'billing' | 'activity' | 'profile'

export default function Settings() {
  const [searchParams, setSearchParams] = useSearchParams()
  const rawTab = searchParams.get('tab')
  const activeTab: SettingsTab =
    rawTab === 'workspaces' || rawTab === 'team' || rawTab === 'billing' || rawTab === 'activity' || rawTab === 'profile'
      ? rawTab
      : 'general'

  const switchTab = (next: SettingsTab) => {
    const nextParams = new URLSearchParams(searchParams)
    if (next === 'general') nextParams.delete('tab')
    else nextParams.set('tab', next)
    setSearchParams(nextParams, { replace: true })
  }

  const queryClient = useQueryClient()
  const { user } = useAppSelector((state) => state.auth)
  const { toasts, addToast, removeToast } = useToast()
  const isAdmin = user?.role === 'admin'

  const { data: orgData, isLoading } = useQuery({
    queryKey: ['organization', user?.organization_id],
    queryFn: () => organizationsApi.get(user?.organization_id as string),
    enabled: !!user?.organization_id && activeTab === 'general',
  })

  const { data: subData } = useQuery({
    queryKey: ['subscription'],
    queryFn: () => billingApi.getSubscription(),
    enabled: activeTab === 'general',
  })

  const defaultPrefs: NotificationPreferences = {
    proposal_in_app: true, proposal_email: true,
    collaboration_in_app: true, collaboration_email: true,
    billing_in_app: true, billing_email: true,
    account_in_app: true, account_email: false,
  }
  const [notifPrefs, setNotifPrefs] = useState<NotificationPreferences>(defaultPrefs)

  const { data: prefsData } = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: () => notificationsApi.getPreferences(),
    enabled: activeTab === 'general',
  })

  useEffect(() => {
    if (prefsData?.data) setNotifPrefs(prefsData.data)
  }, [prefsData])

  const savePrefsMutation = useMutation({
    mutationFn: () => notificationsApi.updatePreferences(notifPrefs),
    onSuccess: () => addToast('Notification preferences saved', 'success'),
    onError: () => addToast('Failed to save preferences'),
  })
  const { data: usageData } = useQuery({
    queryKey: ['usage'],
    queryFn: () => billingApi.getUsage(),
    enabled: activeTab === 'general',
  })

  const org = orgData?.data
  const usage = usageData?.data?.usage || {}
  const usageLimits = usageData?.data?.limits || {}
  const proposalsUsed = usage?.proposals_generated ?? 0
  const proposalsLimit = usageLimits?.proposals_per_month ?? 0
  const usagePct =
    proposalsLimit > 0 ? Math.min(100, Math.round((proposalsUsed / proposalsLimit) * 100)) : 0

  const [name, setName] = useState('')
  const [logoUrl, setLogoUrl] = useState('')
  const [primaryColor, setPrimaryColor] = useState('#2563eb')
  const [secondaryColor, setSecondaryColor] = useState('#7c3aed')
  const [accentColor, setAccentColor] = useState('#10b981')
  const [fontFamily, setFontFamily] = useState('Inter')
  const [defaultLocale, setDefaultLocale] = useState('en')
  const [timezone, setTimezone] = useState('UTC')

  useEffect(() => {
    if (org) {
      setName(org.name)
      setLogoUrl(org.branding.logo_url)
      setPrimaryColor(org.branding.primary_color)
      setSecondaryColor(org.branding.secondary_color)
      setAccentColor(org.branding.accent_color)
      setFontFamily(org.branding.font_family)
      const s = (org.settings || {}) as { default_locale?: string; timezone?: string }
      setDefaultLocale(s.default_locale || 'en')
      setTimezone(s.timezone || 'UTC')
    }
  }, [org])

  const saveMutation = useMutation({
    mutationFn: () =>
      organizationsApi.update(user?.organization_id as string, {
        name,
        branding: {
          logo_url: logoUrl,
          primary_color: primaryColor,
          secondary_color: secondaryColor,
          accent_color: accentColor,
          font_family: fontFamily,
        },
        settings: { default_locale: defaultLocale, timezone },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['organization', user?.organization_id] })
      addToast('Settings saved', 'success')
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      addToast(typeof msg === 'string' ? msg : 'Failed to save settings')
    },
  })

  const tabs: { id: SettingsTab; label: string; icon: typeof Building2 }[] = [
    { id: 'general', label: 'Organization', icon: Building2 },
    { id: 'workspaces', label: 'Workspaces', icon: FolderOpen },
    { id: 'team', label: 'Team', icon: Users },
    { id: 'billing', label: 'Billing', icon: CreditCard },
    { id: 'activity', label: 'Activity', icon: ActivityIcon },
    { id: 'profile', label: 'Profile', icon: UserIcon },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2 border-b pb-3">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => switchTab(t.id)}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
              activeTab === t.id ? 'bg-primary text-primary-foreground' : 'text-muted-foreground hover:bg-accent'
            }`}
          >
            <t.icon className="h-4 w-4" /> {t.label}
          </button>
        ))}
      </div>

      {activeTab === 'workspaces' ? (
        <Suspense fallback={<Skeleton className="h-64" />}>
          <WorkspacePage />
        </Suspense>
      ) : activeTab === 'team' ? (
        <Suspense fallback={<Skeleton className="h-64" />}>
          <TeamPage />
        </Suspense>
      ) : activeTab === 'billing' ? (
        <Suspense fallback={<Skeleton className="h-64" />}>
          <BillingPage />
        </Suspense>
      ) : activeTab === 'activity' ? (
        <Suspense fallback={<Skeleton className="h-64" />}>
          <ActivityPage />
        </Suspense>
      ) : activeTab === 'profile' ? (
        <Suspense fallback={<Skeleton className="h-64" />}>
          <ProfilePage />
        </Suspense>
      ) : isLoading || !org ? (
        <div className="max-w-3xl mx-auto space-y-4">
          {[1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      ) : (
    <div className="max-w-3xl mx-auto space-y-6">
      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}

      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Settings</h1>
          <p className="text-muted-foreground">Organization profile, branding, and preferences</p>
        </div>
        <Badge variant="outline" className="capitalize">
          {org.plan}
        </Badge>
      </div>

      {!isAdmin && (
        <Card>
          <CardContent className="flex items-center gap-3 py-4 text-sm text-muted-foreground">
            <ShieldAlert className="h-4 w-4 shrink-0" />
            <p>
              You are viewing settings in read-only mode. Only admins can change organization
              settings and branding.
            </p>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Building2 className="h-5 w-5 text-primary" /> Organization
          </CardTitle>
          <CardDescription>General details about your organization</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <label className="text-sm font-medium">Organization name</label>
              <Input value={name} onChange={(e) => setName(e.target.value)} disabled={!isAdmin} />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Slug</label>
              <Input value={org.slug} disabled />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Palette className="h-5 w-5 text-primary" /> Branding
          </CardTitle>
          <CardDescription>Colors and typography used in your proposals and exports</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <label className="text-sm font-medium">Logo URL</label>
            <Input
              placeholder="https://..."
              value={logoUrl}
              onChange={(e) => setLogoUrl(e.target.value)}
              disabled={!isAdmin}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <label className="text-sm font-medium">Primary color</label>
              <div className="flex items-center gap-3">
                <input
                  type="color"
                  value={primaryColor}
                  onChange={(e) => setPrimaryColor(e.target.value)}
                  disabled={!isAdmin}
                  className="h-9 w-12 cursor-pointer rounded border border-input bg-transparent disabled:opacity-50"
                />
                <Input
                  value={primaryColor}
                  onChange={(e) => setPrimaryColor(e.target.value)}
                  disabled={!isAdmin}
                />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Secondary color</label>
              <div className="flex items-center gap-3">
                <input
                  type="color"
                  value={secondaryColor}
                  onChange={(e) => setSecondaryColor(e.target.value)}
                  disabled={!isAdmin}
                  className="h-9 w-12 cursor-pointer rounded border border-input bg-transparent disabled:opacity-50"
                />
                <Input
                  value={secondaryColor}
                  onChange={(e) => setSecondaryColor(e.target.value)}
                  disabled={!isAdmin}
                />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Accent color</label>
              <div className="flex items-center gap-3">
                <input
                  type="color"
                  value={accentColor}
                  onChange={(e) => setAccentColor(e.target.value)}
                  disabled={!isAdmin}
                  className="h-9 w-12 cursor-pointer rounded border border-input bg-transparent disabled:opacity-50"
                />
                <Input
                  value={accentColor}
                  onChange={(e) => setAccentColor(e.target.value)}
                  disabled={!isAdmin}
                />
              </div>
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Font family</label>
              <Input
                value={fontFamily}
                onChange={(e) => setFontFamily(e.target.value)}
                disabled={!isAdmin}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Settings2 className="h-5 w-5 text-primary" /> Preferences
          </CardTitle>
          <CardDescription>Regional defaults for generated documents</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <label className="text-sm font-medium">Default locale</label>
            <Input
              placeholder="en"
              value={defaultLocale}
              onChange={(e) => setDefaultLocale(e.target.value)}
              disabled={!isAdmin}
            />
          </div>
          <div className="space-y-2">
            <label className="text-sm font-medium">Timezone</label>
            <Input
              placeholder="UTC"
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              disabled={!isAdmin}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Gauge className="h-5 w-5 text-primary" /> Usage this period
          </CardTitle>
          <CardDescription>{usageData?.data?.period || 'Current period'}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <div className="flex justify-between text-sm mb-1.5">
              <span className="font-medium">Proposals generated</span>
              <span className="text-muted-foreground">
                {proposalsUsed} of {proposalsLimit || 0}
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-muted">
              <div
                className={`h-2.5 rounded-full ${usagePct >= 100 ? 'bg-red-500' : usagePct >= 80 ? 'bg-amber-500' : 'bg-blue-600'}`}
                style={{ width: `${usagePct}%` }}
              />
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge variant="outline" className="capitalize">
              Plan: {subData?.data?.plan_id || subData?.data?.data?.plan_id || org.plan}
            </Badge>
            <Badge variant="outline">LLM calls: {usage?.llm_calls ?? 0}</Badge>
            <Badge variant="outline">
              Tokens: {((usage?.input_tokens ?? 0) + (usage?.output_tokens ?? 0)).toLocaleString()}
            </Badge>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Bell className="h-5 w-5" /> Notification Preferences
          </CardTitle>
          <CardDescription>Control how you receive notifications</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            {([
              { key: 'proposal' as const, label: 'Proposals' },
              { key: 'collaboration' as const, label: 'Collaboration' },
              { key: 'billing' as const, label: 'Billing' },
              { key: 'account' as const, label: 'Account & Security' },
            ]).map(({ key, label }) => (
              <div key={key} className="flex items-center justify-between">
                <span className="text-sm font-medium">{label}</span>
                <div className="flex gap-4">
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={notifPrefs[`${key}_in_app` as keyof NotificationPreferences]}
                      onChange={(e) => setNotifPrefs(p => ({ ...p, [`${key}_in_app`]: e.target.checked }))}
                      className="h-4 w-4 rounded border-gray-300"
                    />
                    In-app
                  </label>
                  <label className="flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={notifPrefs[`${key}_email` as keyof NotificationPreferences]}
                      onChange={(e) => setNotifPrefs(p => ({ ...p, [`${key}_email`]: e.target.checked }))}
                      className="h-4 w-4 rounded border-gray-300"
                    />
                    Email
                  </label>
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 flex justify-end">
            <Button
              variant="outline"
              size="sm"
              onClick={() => savePrefsMutation.mutate()}
              disabled={savePrefsMutation.isPending}
            >
              {savePrefsMutation.isPending ? <Loader2 className="mr-2 h-3 w-3 animate-spin" /> : null}
              Save Preferences
            </Button>
          </div>
        </CardContent>
      </Card>

      {isAdmin && (
        <div className="flex justify-end">
          <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : null}
            Save changes
          </Button>
        </div>
      )}
    </div>
      )}
    </div>
  )
}
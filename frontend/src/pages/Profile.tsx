import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useMutation } from '@tanstack/react-query'
import { authApi } from '../api/auth'
import { fetchCurrentUser } from '../store/slices/authSlice'
import { useAppDispatch, useAppSelector } from '../store/hooks'
import { useLogout } from '../hooks/useLogout'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { useToast } from '../hooks/useToast'
import { Toast } from '../components/ui/Toast'
import { User as UserIcon, Mail, Building2, ShieldCheck, CalendarDays, Save, Loader2, LogOut } from 'lucide-react'

const ROLE_BADGES: Record<string, string> = {
  admin: 'bg-purple-100 text-purple-800',
  editor: 'bg-blue-100 text-blue-800',
  viewer: 'bg-gray-100 text-gray-700',
}

export default function Profile() {
  const navigate = useNavigate()
  const dispatch = useAppDispatch()
  const handleLogout = useLogout()
  const { user } = useAppSelector((state) => state.auth)
  const { toasts, addToast, removeToast } = useToast()

  const [name, setName] = useState(user?.name || '')
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '')

  useEffect(() => {
    if (user) {
      setName(user.name || '')
      setAvatarUrl(user.avatar_url || '')
    }
  }, [user])

  const saveMutation = useMutation({
    mutationFn: () => authApi.updateMe({ name, avatar_url: avatarUrl }),
    onSuccess: async () => {
      await dispatch(fetchCurrentUser())
      addToast('Profile updated', 'success')
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      addToast(typeof msg === 'string' ? msg : 'Failed to update profile')
    },
  })

  if (!user) {
    return (
      <div className="max-w-3xl mx-auto space-y-4">
        <Skeleton className="h-10 w-48" />
        <Skeleton className="h-48" />
      </div>
    )
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}

      <div>
        <h1 className="text-3xl font-bold tracking-tight">Profile</h1>
        <p className="text-muted-foreground">Your account and personal details</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-xl">
            <UserIcon className="h-5 w-5 text-primary" /> Personal details
          </CardTitle>
          <CardDescription>Your name and avatar as shown across the product</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-full bg-primary text-2xl font-bold text-primary-foreground">
              {(name || user.name).charAt(0).toUpperCase()}
            </div>
            <div>
              <p className="font-medium text-lg">{user.name}</p>
              <p className="text-sm text-muted-foreground">{user.email}</p>
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <label className="text-sm font-medium">Full name</label>
              <Input value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="space-y-2">
              <label className="text-sm font-medium">Avatar URL</label>
              <Input
                placeholder="https://..."
                value={avatarUrl}
                onChange={(e) => setAvatarUrl(e.target.value)}
              />
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Account details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div className="flex items-center gap-3">
            <Mail className="h-4 w-4 text-muted-foreground" />
            <span className="w-32 text-muted-foreground">Email</span>
            <span className="font-medium">{user.email}</span>
          </div>
          <div className="flex items-center gap-3">
            <Building2 className="h-4 w-4 text-muted-foreground" />
            <span className="w-32 text-muted-foreground">Organization</span>
            <span className="font-medium">{user.organization_id}</span>
          </div>
          <div className="flex items-center gap-3">
            <ShieldCheck className="h-4 w-4 text-muted-foreground" />
            <span className="w-32 text-muted-foreground">Role</span>
            <Badge className={ROLE_BADGES[user.role] || ROLE_BADGES.viewer}>{user.role}</Badge>
          </div>
          <div className="flex items-center gap-3">
            <CalendarDays className="h-4 w-4 text-muted-foreground" />
            <span className="w-32 text-muted-foreground">Member since</span>
            <span className="font-medium">
              {user.created_at ? new Date(user.created_at).toLocaleDateString() : '—'}
            </span>
          </div>
        </CardContent>
      </Card>

      <div className="flex items-center justify-between gap-2">
        <Button variant="outline" onClick={handleLogout} className="text-rose-600 hover:bg-rose-500/10 hover:text-rose-700 dark:text-rose-400">
          <LogOut className="mr-2 h-4 w-4" />
          Log Out
        </Button>
        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => navigate('/settings')}>
            Organization settings
          </Button>
          <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Save className="mr-2 h-4 w-4" />
            )}
            Save profile
          </Button>
        </div>
      </div>
    </div>
  )
}
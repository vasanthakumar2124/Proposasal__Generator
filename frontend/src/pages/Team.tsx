import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { membersApi } from '../api/members'
import { Card, CardContent, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '../components/ui/Dialog'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '../components/ui/Select'
import { useToast } from '../hooks/useToast'
import { Toast } from '../components/ui/Toast'
import { useAppSelector } from '../store/hooks'
import type { MemberRole } from '../types/member'
import { Plus, UserPlus, Trash2, Mail } from 'lucide-react'

const ROLE_BADGES: Record<string, string> = {
  admin: 'border-purple-500/25 bg-purple-500/15 text-purple-700 dark:text-purple-300',
  editor: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300',
  viewer: 'border-border bg-muted text-muted-foreground',
}

export default function Team() {
  const queryClient = useQueryClient()
  const { user } = useAppSelector((state) => state.auth)
  const { toasts, addToast, removeToast } = useToast()
  const isAdmin = user?.role === 'admin'

  const [inviteOpen, setInviteOpen] = useState(false)
  const [email, setEmail] = useState('')
  const [role, setRole] = useState<MemberRole>('editor')

  const { data, isLoading } = useQuery({
    queryKey: ['members'],
    queryFn: () => membersApi.list(0, 100),
  })

  const inviteMutation = useMutation({
    mutationFn: () => membersApi.invite({ email, role }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['members'] })
      setInviteOpen(false)
      setEmail('')
      addToast(`Invite sent to ${email}`, 'success')
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      addToast(typeof msg === 'string' ? msg : 'Invite failed')
    },
  })

  const roleMutation = useMutation({
    mutationFn: ({ userId, newRole }: { userId: string; newRole: string }) =>
      membersApi.updateRole(userId, newRole),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['members'] })
      addToast('Role updated', 'success')
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      addToast(typeof msg === 'string' ? msg : 'Role update failed')
    },
  })

  const removeMutation = useMutation({
    mutationFn: (userId: string) => membersApi.remove(userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['members'] })
      addToast('Member removed', 'success')
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      addToast(typeof msg === 'string' ? msg : 'Remove failed')
    },
  })

  const members = data?.data?.items || []

  return (
    <div className="space-y-6">
      {toasts.map((t) => (
        <Toast key={t.id} id={t.id} message={t.message} type={t.type} onClose={removeToast} />
      ))}

      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Team</h1>
          <p className="text-muted-foreground">Invite teammates and manage roles</p>
        </div>
        <Dialog open={inviteOpen} onOpenChange={setInviteOpen}>
          <DialogTrigger asChild>
            <Button disabled={!isAdmin}>
              <Plus className="mr-2 h-4 w-4" /> Invite Member
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <UserPlus className="h-4 w-4" /> Invite Member
              </DialogTitle>
            </DialogHeader>
            <div className="space-y-4 pt-4">
              <div className="space-y-2">
                <label className="text-sm font-medium">Email address</label>
                <Input
                  type="email"
                  placeholder="teammate@company.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium">Role</label>
                <Select value={role} onValueChange={(v) => setRole(v as MemberRole)}>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="admin">Admin</SelectItem>
                    <SelectItem value="editor">Editor</SelectItem>
                    <SelectItem value="viewer">Viewer</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <Button
                className="w-full"
                disabled={!email.trim() || inviteMutation.isPending}
                onClick={() => inviteMutation.mutate()}
              >
                {inviteMutation.isPending ? 'Sending...' : 'Send Invite'}
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {!isAdmin && (
        <Card>
          <CardContent className="py-3 text-sm text-muted-foreground">
            You have {members.length} teammate{members.length === 1 ? '' : 's'}. Only admins can
            invite members or change roles.
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <div className="space-y-3 p-4">
              {[1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-14 w-full" />
              ))}
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="px-4 py-3 font-medium">Member</th>
                  <th className="px-4 py-3 font-medium">Role</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Last login</th>
                  {isAdmin && <th className="w-16 px-4 py-3" />}
                </tr>
              </thead>
              <tbody>
                {members.map((member) => (
                  <tr key={member.id} className="border-b last:border-0 hover:bg-muted/50">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                          {member.name.charAt(0).toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="font-medium truncate">
                            {member.name}
                            {member.id === user?._id && (
                              <span className="ml-1.5 text-xs text-muted-foreground">(you)</span>
                            )}
                          </p>
                          <p className="flex items-center gap-1 text-xs text-muted-foreground">
                            <Mail className="h-3 w-3" /> {member.email}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {isAdmin ? (
                        <Select
                          value={member.role}
                          onValueChange={(value) =>
                            roleMutation.mutate({ userId: member.id, newRole: value })
                          }
                        >
                          <SelectTrigger className="h-8 w-32">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="admin">Admin</SelectItem>
                            <SelectItem value="editor">Editor</SelectItem>
                            <SelectItem value="viewer">Viewer</SelectItem>
                          </SelectContent>
                        </Select>
                      ) : (
                        <Badge className={ROLE_BADGES[member.role] || ROLE_BADGES.viewer}>
                          {member.role}
                        </Badge>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={member.status === 'active' ? 'success' : 'secondary'}>
                        {member.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-muted-foreground">
                      {member.last_login
                        ? new Date(member.last_login).toLocaleDateString()
                        : 'Never'}
                    </td>
                    {isAdmin && (
                      <td className="px-4 py-3">
                        <Button
                          variant="ghost"
                          size="icon"
                          title={`Remove ${member.name}`}
                          disabled={member.id === user?._id}
                          onClick={() => {
                            if (window.confirm(`Remove ${member.name} from this organization?`)) {
                              removeMutation.mutate(member.id)
                            }
                          }}
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {!isLoading && members.length === 0 && (
            <div className="py-14 text-center">
              <UserPlus className="h-10 w-10 mx-auto text-muted-foreground/40 mb-3" />
              <p className="text-lg font-medium">No team members yet</p>
              {isAdmin && (
                <Button className="mt-4" onClick={() => setInviteOpen(true)}>
                  <Plus className="mr-2 h-4 w-4" /> Invite your first member
                </Button>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-sm">Role summary</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2 text-sm">
          <Badge className={ROLE_BADGES.admin}>Admin — full access</Badge>
          <Badge className={ROLE_BADGES.editor}>
            Editor — create and review proposals
          </Badge>
          <Badge className={ROLE_BADGES.viewer}>Viewer — read only</Badge>
        </CardContent>
      </Card>
    </div>
  )
}
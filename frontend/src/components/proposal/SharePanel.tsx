import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { proposalCollabApi, type ProposalShare } from '../../api/v2'
import { Button } from '../ui/Button'
import { Link2, Copy, Check, Trash2, ChevronDown, ChevronUp } from 'lucide-react'

const SHARE_LINK_PREFIX =
  `${window.location.origin}/shared/`

export default function SharePanel({ proposalId }: { proposalId: string }) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [days, setDays] = useState(7)
  const [copied, setCopied] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['proposal-shares', proposalId],
    queryFn: () => proposalCollabApi.listShares(proposalId),
    enabled: open,
  })

  const shares: ProposalShare[] = data?.data?.shares || []

  const createMutation = useMutation({
    mutationFn: () => proposalCollabApi.createShare(proposalId, days),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['proposal-shares', proposalId] }),
  })

  const revokeMutation = useMutation({
    mutationFn: (shareId: string) => proposalCollabApi.revokeShare(proposalId, shareId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['proposal-shares', proposalId] }),
  })

  const copyLink = async (token: string) => {
    await navigator.clipboard.writeText(`${SHARE_LINK_PREFIX}${token}`)
    setCopied(token)
    setTimeout(() => setCopied(null), 2000)
  }

  const isExpired = (s: ProposalShare) =>
    !!s.expires_at && new Date(s.expires_at).getTime() < Date.now()

  return (
    <div className="bg-white rounded-lg border p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <Link2 className="h-5 w-5 text-blue-600" /> Share Links
        </h2>
        <Button variant="outline" size="sm" onClick={() => setOpen(!open)}>
          {open ? <ChevronUp className="h-4 w-4 mr-1" /> : <ChevronDown className="h-4 w-4 mr-1" />}
          {open ? 'Hide' : 'Show'}
        </Button>
      </div>

      {open && (
        <div className="mt-4 space-y-4">
          <div className="flex items-center gap-2">
            <label className="text-sm text-gray-600">Expires in</label>
            <select
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
              className="border rounded-lg p-2 text-sm"
            >
              {[1, 3, 7, 14, 30].map((d) => (
                <option key={d} value={d}>
                  {d} day{d === 1 ? '' : 's'}
                </option>
              ))}
            </select>
            <Button size="sm" onClick={() => createMutation.mutate()} disabled={createMutation.isPending}>
              Create link
            </Button>
            <p className="text-xs text-gray-400">
              Anonymous read-only access for external reviewers
            </p>
          </div>

          {isLoading ? (
            <p className="text-sm text-gray-500">Loading links...</p>
          ) : shares.length === 0 ? (
            <p className="text-sm text-gray-400 italic">No share links created.</p>
          ) : (
            <ul className="space-y-2">
              {shares.map((s) => {
                const expired = isExpired(s)
                return (
                  <li key={s._id} className="border rounded-lg p-3">
                    <div className="flex items-center justify-between gap-2">
                      <code className="text-xs text-gray-600 truncate flex-1">
                        {SHARE_LINK_PREFIX}
                        {s.token}
                      </code>
                      <div className="flex gap-2 shrink-0">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => copyLink(s.token)}
                          disabled={s.revoked || expired}
                        >
                          {copied === s.token ? <Check /> : <Copy className="h-3.5 w-3.5 mr-1" />}
                          {copied === s.token ? 'Copied' : 'Copy'}
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => revokeMutation.mutate(s._id)}
                          disabled={s.revoked || expired || revokeMutation.isPending}
                        >
                          <Trash2 className="h-3.5 w-3.5 mr-1" /> Revoke
                        </Button>
                      </div>
                    </div>
                    <p className="text-xs text-gray-400 mt-1">
                      {expired
                        ? 'Expired'
                        : s.revoked
                          ? 'Revoked'
                          : `Expires ${new Date(s.expires_at).toLocaleDateString()}`}
                    </p>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

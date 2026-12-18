import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { proposalLifecycleApi } from '../../api/v2'

const TRANSITIONS: Record<string, string[]> = {
  draft: ['processing', 'review'],
  processing: ['draft', 'generating', 'review', 'rejected'],
  generating: ['draft', 'review'],
  review: ['draft', 'approved', 'rejected'],
  approved: ['draft', 'sent'],
  rejected: ['draft'],
  sent: [],
}

export default function StatusControl({ proposalId, status }: { proposalId: string; status: string }) {
  const qc = useQueryClient()
  const [message, setMessage] = useState<string | null>(null)
  const mutation = useMutation({
    mutationFn: (target: string) => proposalLifecycleApi.changeStatus(proposalId, target),
    onSuccess: () => {
      setMessage('Status updated')
      qc.invalidateQueries({ queryKey: ['proposal', proposalId] })
      qc.invalidateQueries({ queryKey: ['proposals', proposalId] })
      qc.invalidateQueries({ queryKey: ['analytics-dashboard'] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setMessage(typeof msg === 'string' ? msg : 'Transition failed')
    },
  })

  const targets = TRANSITIONS[status] || []

  if (targets.length === 0) return null

  return (
    <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
      <span className="font-medium">Status</span>
      <select
        aria-label="Workflow status"
        className="h-8 rounded-lg border border-stone-300 bg-white px-2.5 text-xs font-medium text-slate-800 capitalize focus:border-amber-600 focus:outline-none"
        value=""
        disabled={mutation.isPending}
        onChange={(e) => {
          const val = e.target.value
          if (!val) return
          setMessage(null)
          mutation.mutate(val)
        }}
      >
        <option value="" disabled>
          Move from {status}…
        </option>
        {targets.map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
      {message && <span className="text-[11px] text-slate-500">{message}</span>}
    </label>
  )
}

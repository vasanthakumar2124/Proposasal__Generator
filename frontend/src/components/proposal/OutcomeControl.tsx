import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { proposalLifecycleApi } from '../../api/v2'

const OUTCOMES: { value: string; label: string }[] = [
  { value: 'pending', label: 'Pending' },
  { value: 'won', label: 'Won' },
  { value: 'lost', label: 'Lost' },
  { value: 'no_decision', label: 'No Decision' },
]

export default function OutcomeControl({ proposalId, outcome }: { proposalId: string; outcome: string }) {
  const qc = useQueryClient()
  const [message, setMessage] = useState<string | null>(null)
  const mutation = useMutation({
    mutationFn: (value: string) => proposalLifecycleApi.setOutcome(proposalId, value),
    onSuccess: () => {
      setMessage('Outcome updated')
      qc.invalidateQueries({ queryKey: ['proposal', proposalId] })
      qc.invalidateQueries({ queryKey: ['proposals', proposalId] })
      qc.invalidateQueries({ queryKey: ['analytics-dashboard'] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setMessage(typeof msg === 'string' ? msg : 'Failed to update outcome')
    },
  })

  return (
    <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
      <span className="font-medium">Outcome</span>
      <select
        aria-label="Proposal outcome"
        className="h-8 rounded-lg border border-stone-300 bg-white px-2.5 text-xs font-medium text-slate-800 focus:border-amber-600 focus:outline-none"
        value={outcome || 'pending'}
        disabled={mutation.isPending}
        onChange={(e) => {
          setMessage(null)
          mutation.mutate(e.target.value)
        }}
      >
        {OUTCOMES.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      {message && <span className="text-[11px] text-slate-500">{message}</span>}
    </label>
  )
}

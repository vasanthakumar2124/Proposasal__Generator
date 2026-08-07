import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { proposalLifecycleApi } from '../../api/v2'
import { Button } from '../ui/Button'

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
      qc.invalidateQueries({ queryKey: ['proposals', proposalId] })
      qc.invalidateQueries({ queryKey: ['analytics-dashboard'] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setMessage(typeof msg === 'string' ? msg : 'Failed to update outcome')
    },
  })

  return (
    <div className="flex items-center gap-2 flex-wrap">
      <span className="text-xs text-gray-500">Outcome:</span>
      {OUTCOMES.map((o) => (
        <Button
          key={o.value}
          size="sm"
          variant={outcome === o.value ? 'default' : 'outline'}
          onClick={() => {
            setMessage(null)
            mutation.mutate(o.value)
          }}
          disabled={mutation.isPending}
        >
          {o.label}
        </Button>
      ))}
      {message && <span className="text-xs text-gray-500">{message}</span>}
    </div>
  )
}

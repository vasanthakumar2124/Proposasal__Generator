import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { proposalsApi } from '../api/proposals'
import type { GenerateProposalInput } from '../types/generation'

export function useProposal(id: string) {
  return useQuery({
    queryKey: ['proposals', id],
    queryFn: () => proposalsApi.get(id),
    enabled: !!id,
  })
}

export function useAnalyzeRequirements() {
  return useMutation({
    mutationFn: (data: { client_input: string; domain?: string; project_type?: string; project_id?: string }) =>
      proposalsApi.analyzeRequirements(data),
  })
}

export function useGenerateProposal() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (args: { data: GenerateProposalInput; idempotencyKey?: string }) =>
      proposalsApi.generate(args.data, args.idempotencyKey),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['proposals'] })
      qc.invalidateQueries({ queryKey: ['analytics-overview'] })
      qc.invalidateQueries({ queryKey: ['analytics-dashboard'] })
    },
  })
}

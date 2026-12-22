import { useState, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { proposalsApi } from '../api/proposals'
import { Button } from '../components/ui/Button'
import { Card, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { SearchInput } from '../components/search/SearchInput'
import { Pagination } from '../components/search/Pagination'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../components/ui/Dialog'
import { Plus, Trash2, Eye, FileText, AlertCircle } from 'lucide-react'

const STATUS_COLORS: Record<string, string> = {
  draft: 'border-border bg-muted text-muted-foreground',
  generating: 'border-amber-500/25 bg-amber-500/15 text-amber-800 dark:text-amber-300',
  processing: 'border-amber-500/25 bg-amber-500/15 text-amber-800 dark:text-amber-300',
  review: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300',
  approved: 'border-emerald-500/25 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  rejected: 'border-destructive/25 bg-destructive/15 text-destructive',
  sent: 'border-purple-500/25 bg-purple-500/15 text-purple-700 dark:text-purple-300',
  error: 'border-destructive/25 bg-destructive/15 text-destructive',
}

const STATUS_FILTERS = ['all', 'draft', 'review', 'approved', 'sent']

const OUTCOME_COLORS: Record<string, string> = {
  won: 'border-emerald-500/25 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  lost: 'border-destructive/25 bg-destructive/15 text-destructive',
  no_decision: 'border-border bg-muted text-muted-foreground',
  pending: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300',
}

const OUTCOME_FILTERS = ['all', 'won', 'lost', 'no_decision']

export default function ProposalHistory() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const queryClient = useQueryClient()

  const query = searchParams.get('q') || ''
  const page = parseInt(searchParams.get('page') || '1', 10)
  const statusFilter = searchParams.get('status') || ''
  const outcomeFilter = searchParams.get('outcome') || ''

  const [localQuery, setLocalQuery] = useState(query)
  const [pendingDelete, setPendingDelete] = useState<{ _id: string; title: string } | null>(null)
  const [deleteError, setDeleteError] = useState('')

  const pageSize = 20

  const { data, isLoading, error } = useQuery({
    queryKey: ['proposals', 'list', query, page, statusFilter, outcomeFilter],
    queryFn: () => proposalsApi.listWithParams({
      skip: (page - 1) * pageSize,
      limit: pageSize,
      query: query || undefined,
      status: statusFilter || undefined,
      outcome: outcomeFilter || undefined,
      sort_by: 'created_at',
      sort_order: 'desc',
    }),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => proposalsApi.delete(id),
    onSuccess: () => {
      setPendingDelete(null)
      setDeleteError('')
      queryClient.invalidateQueries({ queryKey: ['proposals'] })
    },
    onError: (err: unknown) => {
      setDeleteError(
        err instanceof Error ? err.message : 'Unable to delete proposal. Please try again.',
      )
    },
  })

  const updateParams = useCallback(
    (updates: Record<string, string>) => {
      const next = new URLSearchParams(searchParams)
      Object.entries(updates).forEach(([key, val]) => {
        if (val) next.set(key, val)
        else next.delete(key)
      })
      next.set('page', '1')
      setSearchParams(next)
    },
    [searchParams, setSearchParams],
  )

  const proposals = data?.data?.items || []
  const total = data?.data?.total || 0
  const totalPages = data?.data?.has_more ? Math.ceil(total / pageSize) : page

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <h1 className="text-2xl font-bold">Proposals</h1>
        <Button onClick={() => navigate('/generate')}>
          <Plus className="h-4 w-4 mr-2" /> New Proposal
        </Button>
      </div>

      <div className="flex flex-wrap gap-3 items-center">
        <SearchInput
          value={localQuery}
          onChange={setLocalQuery}
          onSearch={(val) => updateParams({ q: val })}
          placeholder="Search proposals..."
          className="flex-1 max-w-sm"
        />
        <div className="flex gap-1">
          {STATUS_FILTERS.map((s) => (
            <Button
              key={s}
              variant={statusFilter === s || (s === 'all' && !statusFilter) ? 'default' : 'outline'}
              size="sm"
              onClick={() => updateParams({ status: s === 'all' ? '' : s })}
            >
              {s.charAt(0).toUpperCase() + s.slice(1)}
            </Button>
          ))}
        </div>
        <div className="flex gap-1">
          {OUTCOME_FILTERS.map((o) => (
            <Button
              key={o}
              variant={outcomeFilter === o || (o === 'all' && !outcomeFilter) ? 'default' : 'outline'}
              size="sm"
              onClick={() => updateParams({ outcome: o === 'all' ? '' : o })}
            >
              {o === 'no_decision' ? 'No Decision' : o.charAt(0).toUpperCase() + o.slice(1)}
            </Button>
          ))}
        </div>
      </div>

      {error && (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="mx-auto h-12 w-12 text-red-400 mb-4" />
            <p className="text-muted-foreground">Unable to load proposals.</p>
          </CardContent>
        </Card>
      )}

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => <Skeleton key={i} className="h-20" />)}
        </div>
      ) : proposals.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center">
            <FileText className="h-12 w-12 mx-auto text-gray-300 mb-3" />
            <p className="text-gray-500 text-lg">
              {query || statusFilter || outcomeFilter ? 'No proposals match your filters' : 'No proposals yet'}
            </p>
            <Button onClick={() => navigate('/generate')} className="mt-4">
              Generate Your First Proposal
            </Button>
          </CardContent>
        </Card>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">
            {total} proposal{total !== 1 ? 's' : ''} found
          </p>
          <div className="space-y-3">
            {proposals.map((proposal: {
              _id: string; title: string; status: string; version: number; created_at: string; outcome?: string
            }) => (
              <Card key={proposal._id} className="hover:shadow-md transition-shadow">
                <CardContent className="flex items-center justify-between p-4">
                  <div className="flex-1 min-w-0">
                    <h3 className="font-semibold truncate">{proposal.title}</h3>
                    <div className="flex items-center gap-3 mt-1 text-sm text-gray-500">
                      <Badge className={STATUS_COLORS[proposal.status] || ''}>
                        {proposal.status}
                      </Badge>
                      <Badge className={OUTCOME_COLORS[proposal.outcome || 'pending'] || ''}>
                        {(proposal.outcome || 'pending').replace('_', ' ')}
                      </Badge>
                      <span>v{proposal.version}</span>
                      <span>{new Date(proposal.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 ml-4">
                    <Button variant="outline" size="sm" onClick={() => navigate(`/proposals/${proposal._id}`)}>
                      <Eye className="h-4 w-4 mr-1" /> View
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label={`Delete ${proposal.title}`}
                      onClick={() => {
                        setDeleteError('')
                        setPendingDelete({ _id: proposal._id, title: proposal.title })
                      }}
                    >
                      <Trash2 className="h-4 w-4 text-red-500" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          <Pagination
            page={page}
            totalPages={totalPages}
            total={total}
            pageSize={pageSize}
            onPageChange={(p) => setSearchParams((prev) => { prev.set('page', String(p)); return prev })}
          />
        </>
      )}

      <Dialog
        open={Boolean(pendingDelete)}
        onOpenChange={(open) => {
          if (!open && !deleteMutation.isPending) {
            setPendingDelete(null)
            setDeleteError('')
          }
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Delete Proposal</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <p className="text-sm text-muted-foreground">
              Are you sure you want to delete{' '}
              <span className="font-semibold text-foreground">{pendingDelete?.title}</span>?
              This removes it from your active proposals list.
            </p>
            {deleteError && (
              <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
                {deleteError}
              </div>
            )}
            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                disabled={deleteMutation.isPending}
                onClick={() => {
                  setPendingDelete(null)
                  setDeleteError('')
                }}
              >
                Cancel
              </Button>
              <Button
                type="button"
                variant="destructive"
                disabled={deleteMutation.isPending}
                onClick={() => pendingDelete && deleteMutation.mutate(pendingDelete._id)}
              >
                {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

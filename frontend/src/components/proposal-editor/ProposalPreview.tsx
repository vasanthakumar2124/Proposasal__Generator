import { useEffect, useState } from 'react'
import { proposalDocumentApi } from '../../api/proposalDocument'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/Dialog'
import { Skeleton } from '../ui/Skeleton'

interface ProposalPreviewProps {
  proposalId: string
  open: boolean
  onClose: () => void
}

export function ProposalPreview({ proposalId, open, onClose }: ProposalPreviewProps) {
  const [html, setHtml] = useState<string>('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!open || !proposalId) return
    setLoading(true)
    setError(null)
    proposalDocumentApi
      .getPreview(proposalId)
      .then((res) => setHtml(res.data || ''))
      .catch(() => setError('Failed to load preview'))
      .finally(() => setLoading(false))
  }, [open, proposalId])

  return (
    <Dialog open={open} onOpenChange={(next) => { if (!next) onClose() }}>
      <DialogContent className="max-w-5xl h-[85vh] flex flex-col">
        <DialogHeader>
          <DialogTitle>Proposal Preview</DialogTitle>
        </DialogHeader>
        <div className="flex-1 overflow-hidden rounded border bg-white">
          {loading ? (
            <div className="p-6 space-y-3">
              <Skeleton className="h-8 w-64" />
              <Skeleton className="h-96 w-full" />
            </div>
          ) : error ? (
            <div className="p-8 text-center text-sm text-red-600">{error}</div>
          ) : (
            <iframe
              title="Proposal Preview"
              srcDoc={html}
              className="w-full h-full border-0"
              sandbox="allow-same-origin"
            />
          )}
        </div>
      </DialogContent>
    </Dialog>
  )
}

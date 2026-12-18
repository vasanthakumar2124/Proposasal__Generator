import { useEffect, useState } from 'react'
import { proposalDocumentApi } from '../../api/proposalDocument'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/Dialog'
import { Button } from '../ui/Button'
import { Skeleton } from '../ui/Skeleton'
import { Download, FileDown, PenSquare } from 'lucide-react'

interface ProposalPreviewProps {
  proposalId: string
  open: boolean
  onClose: () => void
  onEdit?: () => void
  onExportPdf?: () => void
  onExportDocx?: () => void
  exporting?: string | null
}

export function ProposalPreview({
  proposalId,
  open,
  onClose,
  onEdit,
  onExportPdf,
  onExportDocx,
  exporting,
}: ProposalPreviewProps) {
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
        <DialogHeader className="flex flex-row items-center justify-between gap-3 pr-8">
          <DialogTitle>Proposal Preview</DialogTitle>
          {(onEdit || onExportDocx || onExportPdf) && (
            <div className="flex items-center gap-2">
              {onEdit && (
                <Button variant="outline" size="sm" onClick={onEdit}>
                  <PenSquare className="h-3.5 w-3.5 mr-1.5" />
                  Edit Proposal
                </Button>
              )}
              {onExportDocx && (
                <Button variant="outline" size="sm" onClick={onExportDocx} disabled={exporting === 'docx'}>
                  <FileDown className="h-3.5 w-3.5 mr-1.5" />
                  {exporting === 'docx' ? 'Exporting...' : 'Download DOCX'}
                </Button>
              )}
              {onExportPdf && (
                <Button variant="default" size="sm" onClick={onExportPdf} disabled={exporting === 'pdf'}>
                  <Download className="h-3.5 w-3.5 mr-1.5" />
                  {exporting === 'pdf' ? 'Exporting...' : 'Download PDF'}
                </Button>
              )}
            </div>
          )}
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

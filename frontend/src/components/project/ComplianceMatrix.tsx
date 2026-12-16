import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { rfpApi } from '../../api/v2'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { Card, CardContent, CardHeader, CardTitle } from '../ui/Card'
import { FileUp, Loader2, ShieldCheck, Trash2 } from 'lucide-react'

const COVERAGE_BADGES: Record<string, { label: string; cls: string }> = {
  covered: { label: 'Covered', cls: 'bg-green-100 text-green-800' },
  partial: { label: 'Partial', cls: 'bg-yellow-100 text-yellow-800' },
  not_covered: { label: 'Not Covered', cls: 'bg-red-100 text-red-800' },
}

export default function ComplianceMatrix({ projectId }: { projectId: string }) {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploadError, setUploadError] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['project-rfp', projectId],
    queryFn: async () => {
      try {
        return await rfpApi.getLatest(projectId)
      } catch (err: unknown) {
        if ((err as { response?: { status?: number } })?.response?.status === 404) return null
        throw err
      }
    },
    enabled: !!projectId,
    retry: false,
    refetchOnWindowFocus: false,
    staleTime: 30_000,
  })

  const uploadMutation = useMutation({
    mutationFn: (file: File) => rfpApi.upload(projectId, file),
    onSuccess: () => {
      setUploadError(null)
      qc.invalidateQueries({ queryKey: ['project-rfp', projectId] })
    },
    onError: (err: unknown) => {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setUploadError(typeof msg === 'string' ? msg : 'Upload failed')
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (rfpId: string) => rfpApi.delete(projectId, rfpId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['project-rfp', projectId] }),
  })

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) uploadMutation.mutate(file)
    e.target.value = ''
  }

  const rfp = data?.data

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><FileUp className="h-5 w-5 text-primary" /> RFP &amp; Compliance</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Upload the request for proposal (PDF, DOCX, or TXT). Requirements, compliance clauses, and deadlines are
            extracted automatically and mapped to a coverage matrix.
          </p>
          <div className="flex items-center gap-3">
            <input ref={fileRef} type="file" accept=".pdf,.docx,.txt,.md" className="hidden" onChange={handleFile} />
            <Button onClick={() => fileRef.current?.click()} disabled={uploadMutation.isPending}>
              {uploadMutation.isPending ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <FileUp className="h-4 w-4 mr-2" />}
              {rfp ? 'Replace RFP' : 'Upload RFP'}
            </Button>
            {rfp && <span className="text-sm text-muted-foreground">{rfp.filename}</span>}
          </div>
          {uploadError && <p className="text-sm text-red-600">{uploadError}</p>}
        </CardContent>
      </Card>

      {isLoading ? (
        <Card><CardContent className="py-8 text-center text-muted-foreground text-sm">Loading RFP…</CardContent></Card>
      ) : !rfp ? (
        <Card><CardContent className="py-12 text-center">
          <ShieldCheck className="h-10 w-10 mx-auto text-gray-300 mb-3" />
          <p className="text-muted-foreground">No RFP uploaded yet. Upload a document to build the compliance matrix.</p>
        </CardContent></Card>
      ) : (
        <>
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2"><ShieldCheck className="h-5 w-5 text-primary" /> Compliance Matrix</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="flex flex-wrap gap-2 mb-4">
                <Badge variant="outline">{rfp.compliance_matrix.summary.total} requirements</Badge>
                <Badge className="bg-green-100 text-green-800">{rfp.compliance_matrix.summary.covered} covered</Badge>
                <Badge className="bg-yellow-100 text-yellow-800">{rfp.compliance_matrix.summary.partial} partial</Badge>
                <Badge className="bg-red-100 text-red-800">{rfp.compliance_matrix.summary.not_covered} not covered</Badge>
              </div>
              {rfp.compliance_matrix.rows.length === 0 ? (
                <p className="text-muted-foreground text-sm">No requirements extracted from this document.</p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        <th className="pb-2 pr-4">Requirement</th>
                        <th className="pb-2 pr-4">Category</th>
                        <th className="pb-2 pr-4">Mandatory</th>
                        <th className="pb-2 pr-4">Coverage</th>
                        <th className="pb-2">Gap</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rfp.compliance_matrix.rows.map((row) => {
                        const cov = COVERAGE_BADGES[row.coverage] || COVERAGE_BADGES.partial
                        return (
                          <tr key={row.requirement_id} className="border-b last:border-0 align-top">
                            <td className="py-2 pr-4">
                              <span className="font-medium text-gray-900">{row.description}</span>
                            </td>
                            <td className="py-2 pr-4 capitalize text-gray-600">{row.category}</td>
                            <td className="py-2 pr-4">
                              {row.mandatory
                                ? <Badge className="bg-red-100 text-red-800">Yes</Badge>
                                : <Badge variant="outline">No</Badge>}
                            </td>
                            <td className="py-2 pr-4"><Badge className={cov.cls}>{cov.label}</Badge></td>
                            <td className="py-2 text-gray-500">{row.gap || '—'}</td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <CardHeader><CardTitle className="text-lg">Compliance Clauses</CardTitle></CardHeader>
              <CardContent>
                {rfp.extraction.compliance_clauses.length === 0 ? (
                  <p className="text-sm text-muted-foreground">No compliance clauses detected.</p>
                ) : (
                  <ul className="space-y-2">
                    {rfp.extraction.compliance_clauses.map((c) => (
                      <li key={c.id} className="rounded-lg border border-gray-200 p-3 text-sm">
                        <p className="text-gray-800">{c.clause}</p>
                        {c.source_section && <p className="text-xs text-muted-foreground mt-1">{c.source_section}</p>}
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <div className="space-y-6">
              <Card>
                <CardHeader><CardTitle className="text-lg">Deadlines</CardTitle></CardHeader>
                <CardContent>
                  {rfp.extraction.deadlines.length === 0 ? (
                    <p className="text-sm text-muted-foreground">No deadlines detected.</p>
                  ) : (
                    <ul className="space-y-2">
                      {rfp.extraction.deadlines.map((d, i) => (
                        <li key={i} className="flex items-center justify-between text-sm">
                          <span>{d.name}</span>
                          <span className="text-muted-foreground">{d.date}{d.mandatory ? ' (mandatory)' : ''}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
              <Card>
                <CardContent className="flex items-center justify-between py-4">
                  <div>
                    <p className="text-sm font-medium">RFP document</p>
                    <p className="text-xs text-muted-foreground">{rfp.filename}</p>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => { if (confirm('Delete this RFP and its matrix?')) deleteMutation.mutate(rfp._id) }}
                  >
                    <Trash2 className="h-4 w-4 mr-1" /> Delete
                  </Button>
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

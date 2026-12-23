import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { rfpApi } from '../api/v2'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import { Search, FileText, FolderOpen, CalendarClock, ArrowRight } from 'lucide-react'
import type { RfpDocument } from '../types/project'

interface RfpEntry {
  rfp: RfpDocument
  projectId: string
  projectName: string
  projectStatus: string
}

function coverageLabel(pct: number): { label: string; variant: 'success' | 'warning' | 'destructive' } {
  if (pct >= 90) return { label: `${pct}% covered`, variant: 'success' }
  if (pct >= 60) return { label: `${pct}% covered`, variant: 'warning' }
  return { label: `${pct}% covered`, variant: 'destructive' }
}

function nextDeadline(rfp: RfpDocument): string | null {
  const deadlines = rfp.extraction?.deadlines ?? []
  const dated = deadlines
    .filter((d) => d.date)
    .sort((a, b) => new Date(a.date as string).getTime() - new Date(b.date as string).getTime())
  return dated.length > 0 ? (dated[0].date as string) : null
}

export default function RfpLibrary() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')

  const { data: rfpData, isLoading: rfpLoading } = useQuery({
    queryKey: ['org-rfps'],
    queryFn: () => rfpApi.listOrg(),
  })

  const entries = useMemo<RfpEntry[]>(() => {
    const docs = rfpData?.data || []
    return docs
      .map((rfp) => ({
        rfp,
        projectId: rfp.project_id,
        projectName: rfp.project_name || 'Project',
        projectStatus: rfp.project_status || 'active',
      }))
      .sort((a, b) => {
        const ta = a.rfp.created_at ? new Date(a.rfp.created_at).getTime() : 0
        const tb = b.rfp.created_at ? new Date(b.rfp.created_at).getTime() : 0
        return tb - ta
      })
  }, [rfpData?.data])

  const filtered = entries.filter((e) => {
    const q = search.toLowerCase()
    if (!q) return true
    return (
      e.rfp.filename.toLowerCase().includes(q) ||
      e.projectName.toLowerCase().includes(q) ||
      (e.rfp.extraction?.title || '').toLowerCase().includes(q) ||
      (e.rfp.extraction?.client_name || '').toLowerCase().includes(q)
    )
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">RFP Library</h1>
          <p className="text-muted-foreground">Every request for proposal across your projects</p>
        </div>
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 z-10 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <Input
          placeholder="Search by RFP, project, or client..."
          className="pl-9"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {rfpLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="h-44" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="py-14 text-center">
            <FileText className="h-12 w-12 mx-auto text-muted-foreground/40 mb-3" />
            <p className="text-lg font-medium">No RFPs found</p>
            <p className="text-sm text-muted-foreground">
              Upload an RFP from a project&apos;s RFP &amp; Compliance tab to build your library.
            </p>
            <Button className="mt-4" onClick={() => navigate('/projects')}>
              <FolderOpen className="mr-2 h-4 w-4" /> Go to Projects
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map(({ rfp, projectId, projectName, projectStatus }) => {
            const deadlines = rfp.extraction?.deadlines?.length ?? 0
            const requirements = rfp.compliance_matrix?.summary?.total ?? 0
            const coverage = rfp.compliance_matrix?.summary?.coverage_pct ?? 0
            const deadline = nextDeadline(rfp)
            return (
              <Card
                key={rfp._id}
                className="cursor-pointer transition-colors hover:border-primary"
                onClick={() => navigate(`/projects/${projectId}/hub?tab=compliance`)}
              >
                <CardHeader>
                  <div className="flex items-start justify-between gap-2">
                    <CardTitle className="text-base flex items-center gap-2">
                      <FileText className="h-4 w-4 text-primary shrink-0" />
                      <span className="truncate">{rfp.extraction?.title || rfp.filename}</span>
                    </CardTitle>
                  </div>
                  <CardDescription className="line-clamp-1">{rfp.filename}</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <Badge variant={projectStatus === 'active' ? 'success' : 'secondary'}>
                      <FolderOpen className="mr-1 h-3 w-3" /> {projectName}
                    </Badge>
                    {rfp.extraction?.client_name && (
                      <span className="text-muted-foreground">{rfp.extraction.client_name}</span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Badge variant="outline">{deadlines} deadline{deadlines === 1 ? '' : 's'}</Badge>
                    <Badge variant="outline">{requirements} requirement{requirements === 1 ? '' : 's'}</Badge>
                    <Badge variant={coverageLabel(coverage).variant}>{coverageLabel(coverage).label}</Badge>
                  </div>
                  {deadline && (
                    <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
                      <CalendarClock className="h-3.5 w-3.5" />
                      Next deadline: {new Date(deadline).toLocaleDateString()}
                    </div>
                  )}
                  <Button variant="outline" size="sm" className="w-full">
                    Open RFP &amp; Compliance <ArrowRight className="ml-2 h-3.5 w-3.5" />
                  </Button>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { publicShareApi } from '../api/v2'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import { Link2, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

function SVGInline({ svg }: { svg: string }) {
  if (!svg) return null
  return <div className="my-4 flex justify-center" dangerouslySetInnerHTML={{ __html: svg }} />
}

function SectionView({ data }: { data: unknown }) {
  if (data === null || data === undefined) return null
  if (typeof data === 'string') return data.includes('<svg') ? <SVGInline svg={data} /> : <p className="text-gray-700 mb-2">{data}</p>
  if (typeof data === 'object' && !Array.isArray(data)) {
    const entries = Object.entries(data as Record<string, unknown>).filter(([, v]) => v)
    if (entries.length === 0) return null
    return (
      <div className="space-y-3">
        {entries.map(([key, value]) => (
          <div key={key}>
            <h4 className="text-sm font-semibold text-gray-800 capitalize mb-1">
              {key.replace(/_/g, ' ')}
            </h4>
            <SectionView data={value} />
          </div>
        ))}
      </div>
    )
  }
  if (Array.isArray(data)) {
    return (
      <ul className="space-y-1 ml-4">
        {data.map((item, i) => (
          <li key={i} className="text-gray-700">
            {typeof item === 'object' ? <SectionView data={item} /> : String(item)}
          </li>
        ))}
      </ul>
    )
  }
  return <span>{String(data)}</span>
}

export default function PublicShareView() {
  const { token } = useParams<{ token: string }>()
  const [errorVisible, setErrorVisible] = useState(false)

  const { data, isLoading, error } = useQuery({
    queryKey: ['public-share', token],
    queryFn: () => publicShareApi.view(token!),
    retry: false,
  })

  if (isLoading) {
    return (
      <div className="max-w-4xl mx-auto py-16 px-4">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-96 mt-6" />
      </div>
    )
  }

  if (error || !data?.data) {
    return (
      <div className="max-w-2xl mx-auto py-24 px-4 text-center">
        <Link2 className="h-12 w-12 text-gray-300 mx-auto mb-4" />
        <h1 className="text-xl font-bold text-gray-700 mb-2">Link unavailable</h1>
        <p className="text-gray-500 mb-6">
          This share link has expired, been revoked, or is invalid. Ask the sender for a new link.
        </p>
        {!errorVisible && (
          <Button variant="outline" onClick={() => setErrorVisible(true)}>
            Details
          </Button>
        )}
        {errorVisible && (
          <p className="text-xs text-gray-400 mt-4 break-all">
            {(error as Error)?.message || 'Unknown error'}
          </p>
        )}
      </div>
    )
  }

  const share = data.data
  const diagramData = (share.sections as Record<string, unknown>)['diagram_data'] as Record<string, string> | undefined

  const displaySections = Object.entries(share.sections).filter(
    ([key]) => !['metadata', 'cover_page', 'table_of_contents', 'diagram_data'].includes(key)
  )

  return (
    <div className="max-w-4xl mx-auto py-10 px-4">
      <div className="flex items-center justify-between gap-3 mb-6">
        <div>
          <h1 className="text-2xl font-bold">{share.title}</h1>
          <p className="text-sm text-gray-500">
            v{share.version} &middot; {share.status}
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs text-gray-500 bg-gray-100 rounded-full px-3 py-1.5">
          <ShieldCheck className="h-4 w-4 text-green-600" />
          Shared read-only
        </span>
      </div>

      {diagramData && (
        <div className="space-y-8">
          {diagramData.workflow_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">Solution Workflow</h2>
              <SVGInline svg={diagramData.workflow_svg} />
            </div>
          )}
          {diagramData.architecture_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">System Architecture</h2>
              <SVGInline svg={diagramData.architecture_svg} />
            </div>
          )}
          {diagramData.timeline_svg && (
            <div className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4">Project Timeline</h2>
              <SVGInline svg={diagramData.timeline_svg} />
            </div>
          )}
        </div>
      )}

      <div className="space-y-8">
        {displaySections.length === 0 ? (
          <p className="text-gray-400 italic text-center py-10">No proposal content.</p>
        ) : (
          displaySections.map(([key, value]) => (
            <div key={key} className="bg-white rounded-lg border p-6">
              <h2 className="text-xl font-bold text-blue-700 border-b pb-2 mb-4 capitalize">
                {key.replace(/_/g, ' ')}
              </h2>
              <SectionView data={value} />
            </div>
          ))
        )}
      </div>

      <p className="text-center text-xs text-gray-400 mt-10">
        Shared via Proposal Generator &middot; read-only link
      </p>
    </div>
  )
}

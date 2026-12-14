import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { publicShareApi } from '../api/v2'
import { Skeleton } from '../components/ui/Skeleton'
import { Button } from '../components/ui/Button'
import { Link2, ShieldCheck } from 'lucide-react'
import { useState } from 'react'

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

  if (share.rendered_html) {
    return (
      <div className="min-h-screen bg-gray-100">
        <div className="max-w-5xl mx-auto py-6 px-4">
          <div className="flex items-center justify-between gap-3 mb-4">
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
        </div>
        <iframe
          srcDoc={share.rendered_html}
          className="w-full border-0 bg-white"
          style={{ minHeight: 'calc(100vh - 120px)' }}
          title="Shared proposal"
          sandbox="allow-same-origin"
        />
      </div>
    )
  }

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

      <p className="text-center text-xs text-gray-400 mt-10">
        Shared via Proposal Generator &middot; read-only link
      </p>
    </div>
  )
}

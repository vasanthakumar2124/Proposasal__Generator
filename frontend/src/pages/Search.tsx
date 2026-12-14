import { useState, useCallback } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { searchApi, type SearchResultItem } from '../api/search'
import { SearchInput } from '../components/search/SearchInput'
import { FilterBar, type FilterField } from '../components/search/FilterBar'
import { Pagination } from '../components/search/Pagination'
import { Card, CardContent } from '../components/ui/Card'
import { Badge } from '../components/ui/Badge'
import { Skeleton } from '../components/ui/Skeleton'
import {
  FileText, FolderOpen, Users, FileSearch,
  Search as SearchIcon, AlertCircle, Calendar,
} from 'lucide-react'

const ENTITY_ICONS: Record<string, typeof FileText> = {
  proposal: FileText,
  project: FolderOpen,
  client: Users,
  rfp: FileSearch,
}

const ENTITY_LABELS: Record<string, string> = {
  proposal: 'Proposal',
  project: 'Project',
  client: 'Client',
  rfp: 'RFP',
}

const STATUS_VARIANTS: Record<string, 'success' | 'warning' | 'default' | 'secondary' | 'outline'> = {
  draft: 'outline',
  review: 'default',
  approved: 'success',
  sent: 'secondary',
  won: 'success',
  lost: 'warning',
  active: 'success',
  extracted: 'secondary',
  pending: 'outline',
}

const ENTITY_TYPE_OPTIONS = [
  { value: 'proposal', label: 'Proposals' },
  { value: 'project', label: 'Projects' },
  { value: 'client', label: 'Clients' },
  { value: 'rfp', label: 'RFPs' },
]

const SORT_OPTIONS = [
  { value: 'created_at', label: 'Date created' },
  { value: 'updated_at', label: 'Date updated' },
  { value: 'title', label: 'Title' },
]

export default function SearchPage() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()

  const query = searchParams.get('q') || ''
  const page = parseInt(searchParams.get('page') || '1', 10)
  const entityType = searchParams.get('type') || ''
  const sortBy = searchParams.get('sort_by') || 'created_at'
  const sortOrder = searchParams.get('sort_order') || 'desc'

  const [localQuery, setLocalQuery] = useState(query)

  const { data, isLoading, error } = useQuery({
    queryKey: ['search', query, page, entityType, sortBy, sortOrder],
    queryFn: () => searchApi.global({
      query,
      page,
      page_size: 20,
      sort_by: sortBy,
      sort_order: sortOrder as 'asc' | 'desc',
      entity_types: entityType || undefined,
    }),
  })

  const updateParams = useCallback(
    (updates: Record<string, string>) => {
      const next = new URLSearchParams(searchParams)
      Object.entries(updates).forEach(([key, val]) => {
        if (val) next.set(key, val)
        else next.delete(key)
      })
      if (updates.query !== undefined || updates.type !== undefined) {
        next.set('page', '1')
      }
      setSearchParams(next)
    },
    [searchParams, setSearchParams],
  )

  const handleSearch = (value: string) => {
    updateParams({ q: value })
  }

  const items: SearchResultItem[] = data?.data?.items || []
  const total = data?.data?.total || 0
  const totalPages = data?.data?.total_pages || 1

  const filters: FilterField[] = [
    {
      key: 'type',
      label: 'Type',
      options: ENTITY_TYPE_OPTIONS,
      value: entityType,
      onChange: (val) => updateParams({ type: val }),
    },
    {
      key: 'sort_by',
      label: 'Sort',
      options: SORT_OPTIONS,
      value: sortBy,
      onChange: (val) => updateParams({ sort_by: val }),
    },
    {
      key: 'sort_order',
      label: 'Order',
      options: [
        { value: 'desc', label: 'Newest first' },
        { value: 'asc', label: 'Oldest first' },
      ],
      value: sortOrder,
      onChange: (val) => updateParams({ sort_order: val }),
    },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Search</h1>
        <p className="text-muted-foreground">Search across proposals, projects, clients, and RFPs</p>
      </div>

      <div className="flex flex-col gap-4">
        <SearchInput
          value={localQuery}
          onChange={setLocalQuery}
          onSearch={handleSearch}
          placeholder="Search everything..."
          className="max-w-xl"
        />
        <FilterBar
          filters={filters}
          onClearAll={() => {
            setLocalQuery('')
            setSearchParams({})
          }}
        />
      </div>

      {error && (
        <Card>
          <CardContent className="py-12 text-center">
            <AlertCircle className="mx-auto h-12 w-12 text-red-400 mb-4" />
            <p className="text-muted-foreground">Unable to load search results.</p>
          </CardContent>
        </Card>
      )}

      {isLoading && (
        <div className="space-y-3">
          {[1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-20 w-full" />
          ))}
        </div>
      )}

      {!isLoading && !error && items.length === 0 && (
        <Card>
          <CardContent className="py-12 text-center">
            <SearchIcon className="mx-auto h-12 w-12 text-muted-foreground mb-4" />
            <p className="text-muted-foreground">
              {query ? 'No results found' : 'Start typing to search'}
            </p>
          </CardContent>
        </Card>
      )}

      {!isLoading && !error && items.length > 0 && (
        <>
          <p className="text-sm text-muted-foreground">
            {total} result{total !== 1 ? 's' : ''} found
          </p>
          <div className="space-y-2">
            {items.map((item) => {
              const Icon = ENTITY_ICONS[item.entity_type] || FileText
              return (
                <Card
                  key={`${item.entity_type}-${item.id}`}
                  className="cursor-pointer transition-colors hover:bg-muted/50"
                  onClick={() => navigate(item.url)}
                >
                  <CardContent className="flex items-center gap-4 py-3">
                    <Icon className="h-5 w-5 text-muted-foreground shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="font-medium truncate">{item.title}</p>
                      {item.subtitle && (
                        <p className="text-sm text-muted-foreground truncate">{item.subtitle}</p>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <Badge variant="outline" className="text-xs">
                        {ENTITY_LABELS[item.entity_type]}
                      </Badge>
                      {item.status && (
                        <Badge variant={STATUS_VARIANTS[item.status] || 'outline'}>
                          {item.status}
                        </Badge>
                      )}
                      {item.created_at && (
                        <span className="text-xs text-muted-foreground flex items-center gap-1">
                          <Calendar className="h-3 w-3" />
                          {new Date(item.created_at).toLocaleDateString()}
                        </span>
                      )}
                    </div>
                  </CardContent>
                </Card>
              )
            })}
          </div>

          <Pagination
            page={page}
            totalPages={totalPages}
            total={total}
            pageSize={20}
            onPageChange={(p) => updateParams({ page: String(p) })}
          />
        </>
      )}
    </div>
  )
}

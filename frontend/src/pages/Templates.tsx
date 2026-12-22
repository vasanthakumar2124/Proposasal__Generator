import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { templatesApi, type Template, type TemplateCreateRequest } from '../api/templates'
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from '../components/ui/Card'
import { Button } from '../components/ui/Button'
import { Badge } from '../components/ui/Badge'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../components/ui/Dialog'
import { Input } from '../components/ui/Input'
import { useToast } from '../hooks/useToast'
import { useAppSelector } from '../store/hooks'
import { FileText, LayoutTemplate, Plus, Copy, Trash2, Star, Loader2, Search, Filter, Pencil } from 'lucide-react'

const CATEGORY_LABELS: Record<string, string> = {
  executive: 'Executive',
  full: 'Full Proposal',
  rfp: 'RFP Response',
  technical: 'Technical',
  staffing: 'Staffing',
  custom: 'Custom',
}

const CATEGORY_COLORS: Record<string, string> = {
  executive: 'border-blue-500/25 bg-blue-500/15 text-blue-700 dark:text-blue-300',
  full: 'border-purple-500/25 bg-purple-500/15 text-purple-700 dark:text-purple-300',
  rfp: 'border-emerald-500/25 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  technical: 'border-orange-500/25 bg-orange-500/15 text-orange-700 dark:text-orange-300',
  staffing: 'border-cyan-500/25 bg-cyan-500/15 text-cyan-700 dark:text-cyan-300',
  custom: 'border-border bg-muted text-muted-foreground',
}

export default function Templates() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { addToast } = useToast()
  const { user } = useAppSelector((state) => state.auth)
  const canEdit = user?.role === 'admin' || user?.role === 'editor'

  const [searchQuery, setSearchQuery] = useState('')
  const [categoryFilter, setCategoryFilter] = useState<string>('all')
  const [showCreateDialog, setShowCreateDialog] = useState(false)
  const [newName, setNewName] = useState('')
  const [newDescription, setNewDescription] = useState('')
  const [deleteTarget, setDeleteTarget] = useState<Template | null>(null)

  const { data: templatesData, isLoading } = useQuery({
    queryKey: ['templates'],
    queryFn: () => templatesApi.list({ limit: 100 }),
  })

  const { data: systemData } = useQuery({
    queryKey: ['system-templates'],
    queryFn: () => templatesApi.listSystem(),
  })

  const createMutation = useMutation({
    mutationFn: (data: TemplateCreateRequest) => templatesApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['templates'] })
      setShowCreateDialog(false)
      setNewName('')
      setNewDescription('')
      addToast('Template created', 'success')
    },
    onError: () => addToast('Failed to create template'),
  })

  const duplicateMutation = useMutation({
    mutationFn: (id: string) => templatesApi.duplicate(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['templates'] })
      addToast('Template duplicated', 'success')
    },
    onError: () => addToast('Failed to duplicate template'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => templatesApi.delete(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['templates'] })
      setDeleteTarget(null)
      addToast('Template deleted', 'success')
    },
    onError: () => addToast('Failed to delete template'),
  })

  const setDefaultMutation = useMutation({
    mutationFn: (id: string) => templatesApi.setDefault(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['templates'] })
      addToast('Default template updated', 'success')
    },
    onError: () => addToast('Failed to set default'),
  })

  const orgTemplates = templatesData?.data?.items || []
  const systemTemplates = systemData?.data || []

  const filteredOrg = orgTemplates.filter((t) => {
    if (categoryFilter !== 'all' && t.category !== categoryFilter) return false
    if (searchQuery && !t.name.toLowerCase().includes(searchQuery.toLowerCase())) return false
    return true
  })

  const filteredSystem = systemTemplates.filter((t) => {
    if (categoryFilter !== 'all' && t.category !== categoryFilter) return false
    if (searchQuery && !t.name.toLowerCase().includes(searchQuery.toLowerCase())) return false
    return true
  })

  const handleUseTemplate = (template: Template) => {
    navigate(`/generate?template_id=${template.id}`)
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2">
            <LayoutTemplate className="h-7 w-7 text-primary" /> Templates
          </h1>
          <p className="text-muted-foreground">Reusable proposal structures for your organization</p>
        </div>
        {canEdit && (
          <Button onClick={() => setShowCreateDialog(true)}>
            <Plus className="mr-2 h-4 w-4" /> New Template
          </Button>
        )}
      </div>

      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 z-10 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search templates..."
            className="pl-8"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-1">
          <Filter className="h-4 w-4 text-muted-foreground" />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded-md border bg-background px-2 py-1.5 text-sm"
          >
            <option value="all">All categories</option>
            {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
              <option key={key} value={key}>{label}</option>
            ))}
          </select>
        </div>
      </div>

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <Card key={i} className="animate-pulse">
              <CardHeader className="space-y-2">
                <div className="h-4 bg-muted rounded w-1/2" />
                <div className="h-3 bg-muted rounded w-3/4" />
              </CardHeader>
              <CardContent>
                <div className="h-3 bg-muted rounded w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <>
          {filteredOrg.length > 0 && (
            <div>
              <h2 className="text-lg font-semibold mb-3">Your Templates</h2>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filteredOrg.map((t) => (
                  <TemplateCard
                    key={t.id}
                    template={t}
                    canEdit={canEdit}
                    onUse={handleUseTemplate}
                    onDuplicate={() => duplicateMutation.mutate(t.id)}
                    onDelete={() => setDeleteTarget(t)}
                    onSetDefault={() => setDefaultMutation.mutate(t.id)}
                  />
                ))}
              </div>
            </div>
          )}

          {filteredSystem.length > 0 && (
            <div>
              <h2 className="text-lg font-semibold mb-3">Built-in Templates</h2>
              <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {filteredSystem.map((t) => (
                  <TemplateCard
                    key={t.id}
                    template={t}
                    canEdit={false}
                    onUse={handleUseTemplate}
                    onDuplicate={() => duplicateMutation.mutate(t.id)}
                    onDelete={undefined}
                    onSetDefault={undefined}
                  />
                ))}
              </div>
            </div>
          )}

          {filteredOrg.length === 0 && filteredSystem.length === 0 && (
            <Card>
              <CardContent className="py-12 text-center">
                <LayoutTemplate className="mx-auto h-12 w-12 text-muted-foreground mb-4" />
                <p className="text-muted-foreground">
                  {searchQuery || categoryFilter !== 'all'
                    ? 'No templates match your filters'
                    : 'No templates yet. Create your first template or use a built-in one.'}
                </p>
              </CardContent>
            </Card>
          )}
        </>
      )}

      <Dialog open={showCreateDialog} onOpenChange={setShowCreateDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create Template</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">Define a reusable proposal structure.</p>
          <div className="space-y-4">
            <div>
              <label className="text-sm font-medium">Name *</label>
              <Input
                placeholder="e.g., Enterprise SaaS Proposal"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
            </div>
            <div>
              <label className="text-sm font-medium">Description</label>
              <Input
                placeholder="Brief description..."
                value={newDescription}
                onChange={(e) => setNewDescription(e.target.value)}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setShowCreateDialog(false)}>Cancel</Button>
            <Button
              onClick={() => createMutation.mutate({ name: newName, description: newDescription })}
              disabled={!newName.trim() || createMutation.isPending}
            >
              {createMutation.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              Create
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={!!deleteTarget} onOpenChange={() => setDeleteTarget(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete Template</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            Are you sure you want to delete &quot;{deleteTarget?.name}&quot;? This cannot be undone.
          </p>
          <div className="flex justify-end gap-2 mt-4">
            <Button variant="outline" onClick={() => setDeleteTarget(null)}>Cancel</Button>
            <Button
              variant="destructive"
              onClick={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
              disabled={deleteMutation.isPending}
            >
              {deleteMutation.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              Delete
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function TemplateCard({
  template,
  canEdit,
  onUse,
  onDuplicate,
  onDelete,
  onSetDefault,
}: {
  template: Template
  canEdit: boolean
  onUse: (t: Template) => void
  onDuplicate: () => void
  onDelete?: () => void
  onSetDefault?: () => void
}) {
  const navigate = useNavigate()
  return (
    <Card className="flex flex-col transition-colors hover:border-primary">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle className="text-base flex items-center gap-2">
            <FileText className="h-4 w-4 text-primary shrink-0" />
            {template.name}
            {template.is_system && <Badge variant="secondary" className="text-xs">Built-in</Badge>}
            {template.is_default && <Badge variant="default" className="text-xs">Default</Badge>}
          </CardTitle>
        </div>
        <CardDescription className="line-clamp-2">{template.description || 'No description'}</CardDescription>
      </CardHeader>
      <CardContent className="flex-1 space-y-3">
        <div className="flex flex-wrap gap-1.5">
          <Badge variant="outline" className={CATEGORY_COLORS[template.category] || ''}>
            {CATEGORY_LABELS[template.category] || template.category}
          </Badge>
          <Badge variant="outline">{template.section_order.length} sections</Badge>
          <Badge variant="outline">v{template.version}</Badge>
        </div>
        <p className="text-xs text-muted-foreground">
          Updated {new Date(template.updated_at).toLocaleDateString()}
        </p>
      </CardContent>
      <CardFooter className="flex gap-2">
        <Button variant="outline" className="flex-1" onClick={() => onUse(template)}>
          <Sparkles className="mr-2 h-4 w-4" /> Use
        </Button>
        {canEdit && !template.is_system && (
          <>
            <Button
              variant="ghost"
              size="icon"
              title="Edit template"
              onClick={() => navigate(`/templates/${template.id}/edit`)}
            >
              <Pencil className="h-4 w-4" />
            </Button>
            <Button variant="ghost" size="icon" title="Duplicate" onClick={onDuplicate}>
              <Copy className="h-4 w-4" />
            </Button>
            {onSetDefault && !template.is_default && (
              <Button variant="ghost" size="icon" title="Set as default" onClick={onSetDefault}>
                <Star className="h-4 w-4" />
              </Button>
            )}
            {onDelete && (
              <Button variant="ghost" size="icon" title="Delete" onClick={onDelete}>
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            )}
          </>
        )}
      </CardFooter>
    </Card>
  )
}

function Sparkles(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" {...props}>
      <path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z" />
      <path d="M5 3v4" /><path d="M19 17v4" /><path d="M3 5h4" /><path d="M17 19h4" />
    </svg>
  )
}

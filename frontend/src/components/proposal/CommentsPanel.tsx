import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { proposalCollabApi, type ProposalComment } from '../../api/v2'
import { Button } from '../ui/Button'
import { Badge } from '../ui/Badge'
import { MessageSquare, CheckCircle2, ChevronDown, ChevronUp } from 'lucide-react'

export default function CommentsPanel({ proposalId }: { proposalId: string }) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [section, setSection] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['proposal-comments', proposalId],
    queryFn: () => proposalCollabApi.listComments(proposalId),
    enabled: open,
  })

  const comments: ProposalComment[] = data?.data?.comments || []

  const addMutation = useMutation({
    mutationFn: () => proposalCollabApi.addComment(proposalId, text, section || undefined),
    onSuccess: () => {
      setText('')
      setSection('')
      queryClient.invalidateQueries({ queryKey: ['proposal-comments', proposalId] })
    },
  })

  const resolveMutation = useMutation({
    mutationFn: (commentId: string) => proposalCollabApi.resolveComment(proposalId, commentId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['proposal-comments', proposalId] }),
  })

  return (
    <div className="bg-white rounded-lg border p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <MessageSquare className="h-5 w-5 text-blue-600" /> Review Comments
        </h2>
        <Button variant="outline" size="sm" onClick={() => setOpen(!open)}>
          {open ? <ChevronUp className="h-4 w-4 mr-1" /> : <ChevronDown className="h-4 w-4 mr-1" />}
          {open ? 'Hide' : 'Show'}
        </Button>
      </div>

      {open && (
        <div className="mt-4 space-y-4">
          <div className="space-y-2">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Leave a review comment..."
              className="w-full border rounded-lg p-2 text-sm"
              rows={2}
            />
            <div className="flex items-center gap-2">
              <input
                value={section}
                onChange={(e) => setSection(e.target.value)}
                placeholder="Section (optional)"
                className="border rounded-lg p-2 text-sm flex-1"
              />
              <Button
                size="sm"
                onClick={() => addMutation.mutate()}
                disabled={!text.trim() || addMutation.isPending}
              >
                Add
              </Button>
            </div>
          </div>

          {isLoading ? (
            <p className="text-sm text-muted-foreground">Loading comments...</p>
          ) : comments.length === 0 ? (
            <p className="text-sm text-muted-foreground italic">No comments yet.</p>
          ) : (
            <ul className="space-y-2">
              {comments.map((c) => (
                <li key={c._id} className={`border border-border/75 rounded-lg p-3 ${c.resolved ? 'bg-muted/50' : ''}`}>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <Badge variant={c.resolved ? 'outline' : 'default'}>
                        {c.resolved ? 'Resolved' : 'Open'}
                      </Badge>
                      {c.section && <span className="text-xs text-muted-foreground truncate">in {c.section}</span>}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-xs text-muted-foreground">
                        {new Date(c.created_at).toLocaleDateString()}
                      </span>
                      {!c.resolved && (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => resolveMutation.mutate(c._id)}
                          disabled={resolveMutation.isPending}
                        >
                          <CheckCircle2 className="h-3.5 w-3.5 mr-1" /> Resolve
                        </Button>
                      )}
                    </div>
                  </div>
                  <p className="text-sm text-foreground mt-2">{c.text}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

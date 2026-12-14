import { useState } from 'react'
import type { AIEditOperation, AIEditResponse } from '../../types/proposalDocument'
import { Button } from '../ui/Button'
import { Card, CardContent, CardHeader, CardTitle } from '../ui/Card'
import { Sparkles, Check, X } from 'lucide-react'

interface AIEditMenuProps {
  onAction: (operation: AIEditOperation) => void
  disabled?: boolean
}

const OPERATIONS: Array<{ op: AIEditOperation; label: string }> = [
  { op: 'improve', label: 'Improve' },
  { op: 'rewrite', label: 'Rewrite' },
  { op: 'shorten', label: 'Shorten' },
  { op: 'expand', label: 'Expand' },
  { op: 'professional', label: 'Executive Tone' },
  { op: 'grammar', label: 'Fix Grammar' },
  { op: 'tone', label: 'Custom Tone...' },
]

export function AIEditMenu({ onAction, disabled = false }: AIEditMenuProps) {
  return (
    <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="AI edit actions">
      <span className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground mr-1">
        <Sparkles className="h-3.5 w-3.5" /> AI Edit:
      </span>
      {OPERATIONS.map(({ op, label }) => (
        <Button
          key={op}
          type="button"
          variant="outline"
          size="sm"
          disabled={disabled}
          onClick={() => onAction(op)}
        >
          {label}
        </Button>
      ))}
    </div>
  )
}

interface ToneInstructionInputProps {
  onSubmit: (instruction: string) => void
  onCancel: () => void
}

export function ToneInstructionInput({ onSubmit, onCancel }: ToneInstructionInputProps) {
  const [instruction, setInstruction] = useState('')

  return (
    <div className="flex items-center gap-2 rounded-md border bg-muted/30 p-2.5">
      <input
        type="text"
        value={instruction}
        onChange={(e) => setInstruction(e.target.value)}
        placeholder="Describe desired tone (e.g. concise and confident)..."
        className="flex-1 rounded-md border bg-background px-3 py-1.5 text-sm"
      />
      <Button
        type="button"
        size="sm"
        disabled={!instruction.trim()}
        onClick={() => onSubmit(instruction.trim())}
      >
        Apply
      </Button>
      <Button type="button" variant="ghost" size="sm" onClick={onCancel}>
        Cancel
      </Button>
    </div>
  )
}

interface AIEditDialogProps {
  result: AIEditResponse
  isApplying?: boolean
  onAccept: (proposedContent: string) => void
  onReject: () => void
}

export function AIEditDialog({
  result,
  isApplying = false,
  onAccept,
  onReject,
}: AIEditDialogProps) {
  return (
    <Card className="border-blue-200 bg-blue-50/40">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-semibold flex items-center justify-between">
          <span>AI Suggestion ({result.operation})</span>
          <div className="flex items-center gap-2">
            <Button
              type="button"
              size="sm"
              disabled={isApplying}
              onClick={() => onAccept(result.proposed_content)}
            >
              <Check className="h-4 w-4 mr-1" /> Accept
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={isApplying}
              onClick={onReject}
            >
              <X className="h-4 w-4 mr-1" /> Reject
            </Button>
          </div>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        {result.explanation && (
          <p className="text-xs text-muted-foreground">{result.explanation}</p>
        )}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded border bg-white p-3">
            <p className="text-xs font-semibold text-muted-foreground mb-1">Original</p>
            <p className="whitespace-pre-wrap text-xs">{result.original_content}</p>
          </div>
          <div className="rounded border border-blue-300 bg-white p-3">
            <p className="text-xs font-semibold text-blue-700 mb-1">Proposed</p>
            <p className="whitespace-pre-wrap text-xs">{result.proposed_content}</p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}

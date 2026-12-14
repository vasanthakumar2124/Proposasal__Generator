import { Button } from '../ui/Button'

export interface FilterField {
  key: string
  label: string
  options: Array<{ value: string; label: string }>
  value: string
  onChange: (value: string) => void
}

interface FilterBarProps {
  filters: FilterField[]
  onClearAll?: () => void
}

export function FilterBar({ filters, onClearAll }: FilterBarProps) {
  const hasActive = filters.some((f) => Boolean(f.value))

  return (
    <div className="flex flex-wrap items-center gap-3">
      {filters.map((filter) => (
        <div key={filter.key} className="flex items-center gap-1.5">
          <label
            htmlFor={`filter-${filter.key}`}
            className="text-xs font-medium text-muted-foreground"
          >
            {filter.label}:
          </label>
          <select
            id={`filter-${filter.key}`}
            value={filter.value}
            onChange={(e) => filter.onChange(e.target.value)}
            className="h-8 rounded-md border border-input bg-background px-2 text-xs"
          >
            <option value="">All</option>
            {filter.options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      ))}
      {onClearAll && hasActive && (
        <Button variant="ghost" size="sm" onClick={onClearAll}>
          Clear filters
        </Button>
      )}
    </div>
  )
}

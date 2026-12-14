import type { Template } from '../../api/templates'
import type { ProposalDocument, ProposalSection } from '../../types/proposalDocument'
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '../ui/Dialog'

interface TemplatePreviewDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  template: Template
  sections: ProposalSection[]
  document: ProposalDocument | null
}

export function TemplatePreviewDialog({
  open,
  onOpenChange,
  template,
  sections,
  document,
}: TemplatePreviewDialogProps) {
  const theme = document?.theme ?? template.theme
  const branding = document?.branding ?? template.branding
  const cover = document?.cover ?? template.cover
  const header = document?.header ?? template.header
  const footer = document?.footer ?? template.footer
  const pageSettings = document?.page_settings ?? template.page_settings

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-3xl max-h-[85vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Template Preview: {template.name}</DialogTitle>
        </DialogHeader>

        <div className="space-y-5 text-sm">
          <div className="rounded-md border p-4 space-y-2">
            <h3 className="font-semibold">Theme & Branding</h3>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <span className="text-muted-foreground">Theme: </span>
                <span className="font-medium">{theme}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Company: </span>
                <span className="font-medium">{branding?.company_name || 'Organization default'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Font: </span>
                <span className="font-medium">{branding?.font_family || 'Inter'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Primary Color: </span>
                <span className="font-medium">{branding?.primary_color || '#1a56db'}</span>
              </div>
            </div>
          </div>

          <div className="rounded-md border p-4 space-y-1.5">
            <h3 className="font-semibold">Cover Page</h3>
            <p className="font-medium">{cover?.title || template.name}</p>
            {cover?.subtitle && <p className="text-xs text-muted-foreground">{cover.subtitle}</p>}
            <p className="text-xs text-muted-foreground">
              Prepared for: {cover?.prepared_for || 'Client'} | Prepared by: {cover?.prepared_by || branding?.company_name || 'Organization'}
            </p>
          </div>

          <div className="rounded-md border p-4 space-y-1.5">
            <h3 className="font-semibold">Header & Footer</h3>
            <p className="text-xs text-muted-foreground">
              Header Right: <span className="font-medium text-foreground">{header?.right || 'CONFIDENTIAL'}</span>
            </p>
            <p className="text-xs text-muted-foreground">
              Page Numbers: <span className="font-medium text-foreground">{footer?.show_page_numbers ? 'Enabled' : 'Disabled'}</span>
            </p>
          </div>

          <div className="rounded-md border p-4 space-y-2">
            <h3 className="font-semibold">Sections ({sections.length})</h3>
            <ul className="space-y-1 text-xs">
              {sections.map((s) => (
                <li key={s.key} className="flex items-center justify-between">
                  <span>{s.label}</span>
                  {!s.visible && <span className="text-muted-foreground">(hidden)</span>}
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-md border p-4 space-y-1.5">
            <h3 className="font-semibold">Page Settings</h3>
            <p className="text-xs text-muted-foreground">
              Size: <span className="font-medium text-foreground">{pageSettings?.page_size || 'A4'}</span>
            </p>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  )
}

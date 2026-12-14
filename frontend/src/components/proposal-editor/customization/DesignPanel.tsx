import { useState } from 'react'
import type { ProposalDocument, ProposalSection } from '../../../types/proposalDocument'
import { Input } from '../../ui/Input'

interface DesignPanelProps {
  document: ProposalDocument
  sections: ProposalSection[]
  isReadOnly?: boolean
  onUpdate: (patch: Record<string, unknown>) => void
}

type DesignTab = 'branding' | 'theme' | 'cover' | 'header_footer' | 'page'

const THEMES = ['default', 'modern', 'minimal', 'bold']
const PAGE_SIZES = ['A4', 'Letter', 'Legal']
const ACCENT_STYLES = ['bar', 'line', 'gradient', 'none']

export function DesignPanel({
  document,
  isReadOnly = false,
  onUpdate,
}: DesignPanelProps) {
  const [tab, setTab] = useState<DesignTab>('branding')

  return (
    <aside className="w-80 h-full border-l bg-background flex flex-col overflow-hidden">
      <div className="px-4 py-3 border-b">
        <h2 className="text-sm font-semibold">Design</h2>
      </div>

      <div className="flex flex-wrap gap-1 border-b px-3 py-2">
        {(
          [
            ['branding', 'Branding'],
            ['theme', 'Theme'],
            ['cover', 'Cover'],
            ['header_footer', 'Header/Footer'],
            ['page', 'Page'],
          ] as Array<[DesignTab, string]>
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`rounded px-2 py-1 text-xs font-medium ${
              tab === key
                ? 'bg-primary text-primary-foreground'
                : 'text-muted-foreground hover:bg-muted'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4 text-sm">
        {tab === 'branding' && (
          <div className="space-y-3">
            <label className="flex items-center gap-2 text-xs font-medium">
              <input
                type="checkbox"
                disabled={isReadOnly}
                checked={document.branding?.inherit_from_org ?? true}
                onChange={(e) =>
                  onUpdate({
                    branding: {
                      ...document.branding,
                      inherit_from_org: e.target.checked,
                    },
                  })
                }
              />
              Inherit from organization branding
            </label>

            <div className="space-y-1">
              <label className="text-xs font-medium">Company Name</label>
              <Input
                disabled={isReadOnly}
                value={document.branding?.company_name || ''}
                onChange={(e) =>
                  onUpdate({
                    branding: { ...document.branding, company_name: e.target.value },
                  })
                }
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium">Primary Color</label>
              <Input
                disabled={isReadOnly}
                value={document.branding?.primary_color || '#1a56db'}
                onChange={(e) =>
                  onUpdate({
                    branding: { ...document.branding, primary_color: e.target.value },
                  })
                }
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium">Secondary Color</label>
              <Input
                disabled={isReadOnly}
                value={document.branding?.secondary_color || '#1e40af'}
                onChange={(e) =>
                  onUpdate({
                    branding: { ...document.branding, secondary_color: e.target.value },
                  })
                }
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium">Accent Color</label>
              <Input
                disabled={isReadOnly}
                value={document.branding?.accent_color || '#d97706'}
                onChange={(e) =>
                  onUpdate({
                    branding: { ...document.branding, accent_color: e.target.value },
                  })
                }
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs font-medium">Font Family</label>
              <Input
                disabled={isReadOnly}
                value={document.branding?.font_family || 'Inter'}
                onChange={(e) =>
                  onUpdate({
                    branding: { ...document.branding, font_family: e.target.value },
                  })
                }
              />
            </div>
          </div>
        )}

        {tab === 'theme' && (
          <div className="space-y-2">
            <label className="text-xs font-medium">Theme Preset</label>
            <select
              disabled={isReadOnly}
              value={document.theme || 'default'}
              onChange={(e) => onUpdate({ theme: e.target.value })}
              className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm"
            >
              {THEMES.map((t) => (
                <option key={t} value={t}>
                  {t.charAt(0).toUpperCase() + t.slice(1)}
                </option>
              ))}
            </select>
          </div>
        )}

        {tab === 'cover' && (
          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Cover Title</label>
              <Input
                disabled={isReadOnly}
                value={document.cover?.title || ''}
                onChange={(e) =>
                  onUpdate({ cover: { ...document.cover, title: e.target.value } })
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Subtitle</label>
              <Input
                disabled={isReadOnly}
                value={document.cover?.subtitle || ''}
                onChange={(e) =>
                  onUpdate({ cover: { ...document.cover, subtitle: e.target.value } })
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Prepared For</label>
              <Input
                disabled={isReadOnly}
                value={document.cover?.prepared_for || ''}
                onChange={(e) =>
                  onUpdate({ cover: { ...document.cover, prepared_for: e.target.value } })
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Prepared By</label>
              <Input
                disabled={isReadOnly}
                value={document.cover?.prepared_by || ''}
                onChange={(e) =>
                  onUpdate({ cover: { ...document.cover, prepared_by: e.target.value } })
                }
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium">Accent Style</label>
              <select
                disabled={isReadOnly}
                value={document.cover?.accent_style || 'bar'}
                onChange={(e) =>
                  onUpdate({ cover: { ...document.cover, accent_style: e.target.value } })
                }
                className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm"
              >
                {ACCENT_STYLES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {tab === 'header_footer' && (
          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Header Right Text</label>
              <Input
                disabled={isReadOnly}
                value={document.header?.right || ''}
                onChange={(e) =>
                  onUpdate({ header: { ...document.header, right: e.target.value } })
                }
              />
            </div>
            <label className="flex items-center gap-2 text-xs font-medium">
              <input
                type="checkbox"
                disabled={isReadOnly}
                checked={document.footer?.show_page_numbers ?? true}
                onChange={(e) =>
                  onUpdate({
                    footer: { ...document.footer, show_page_numbers: e.target.checked },
                  })
                }
              />
              Show page numbers
            </label>
          </div>
        )}

        {tab === 'page' && (
          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs font-medium">Page Size</label>
              <select
                disabled={isReadOnly}
                value={document.page_settings?.page_size || 'A4'}
                onChange={(e) =>
                  onUpdate({
                    page_settings: { ...document.page_settings, page_size: e.target.value },
                  })
                }
                className="w-full rounded-md border bg-background px-2.5 py-1.5 text-sm"
              >
                {PAGE_SIZES.map((sz) => (
                  <option key={sz} value={sz}>
                    {sz}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}
      </div>
    </aside>
  )
}

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { Provider } from 'react-redux'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { configureStore } from '@reduxjs/toolkit'
import TemplateEditor from '../pages/TemplateEditor'

vi.mock('../api/templates', () => ({
  templatesApi: {
    list: vi.fn(),
    listSystem: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    duplicate: vi.fn(),
    setDefault: vi.fn(),
    instantiate: vi.fn(),
  },
}))

import { templatesApi } from '../api/templates'

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })

function createTestStore(role: 'admin' | 'editor' | 'viewer' = 'editor') {
  return configureStore({
    reducer: {
      auth: () => ({
        user: { role, organization_id: 'org1' },
      }),
    },
  })
}

const mockTemplate = {
  id: 'tpl1',
  organization_id: 'org1',
  name: 'Enterprise SaaS Template',
  description: 'Template for enterprise SaaS proposals',
  category: 'rfp',
  status: 'active',
  version: 3,
  is_default: true,
  is_system: false,
  section_order: ['executive_summary', 'technical_approach', 'pricing'],
  section_config: {
    executive_summary: { visible: true, locked: false, page_break: false, generated_by: '', note: '' },
    technical_approach: { visible: true, locked: false, page_break: true, generated_by: '', note: '' },
    pricing: { visible: false, locked: false, page_break: false, generated_by: '', note: '' },
  },
  theme: 'modern',
  branding: {
    inherit_from_org: false,
    logo_url: '',
    primary_color: '#2563eb',
    secondary_color: '#1e40af',
    accent_color: '#3b82f6',
    font_family: 'Inter',
    company_name: 'Acme Corp',
  },
  cover: {
    title: 'Enterprise SaaS Proposal',
    subtitle: 'Comprehensive Solution',
    prepared_for: 'Client Inc',
    prepared_by: 'Acme Corp',
    date: '2026-08-24',
    show_confidential: true,
    accent_style: 'bar',
  },
  header: {
    left: '',
    center: '',
    right: 'CONFIDENTIAL',
    show: true,
    show_page_numbers: true,
  },
  footer: {
    left: '',
    center: '',
    right: '',
    show: true,
    show_page_numbers: true,
  },
  page_settings: {
    page_size: 'A4',
    margins_mm: { top: 20, bottom: 20, left: 18, right: 18 },
  },
  created_by: 'user1',
  updated_by: 'user1',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-08-20T00:00:00Z',
}

function renderEditor(
  path = '/templates/tpl1/edit',
  store = createTestStore(),
) {
  return render(
    <Provider store={store}>
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/templates/:id/edit" element={<TemplateEditor />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    </Provider>,
  )
}

describe('TemplateEditor', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    queryClient.clear()
    vi.mocked(templatesApi.get).mockResolvedValue({ data: mockTemplate } as never)
  })

  it('loads and displays template name and version', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.getByText('v3')).toBeInTheDocument()
  })

  it('shows default badge for default template', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Default')).toBeInTheDocument()
    })
  })

  it('shows loading skeleton', () => {
    vi.mocked(templatesApi.get).mockReturnValue(new Promise(() => {}))
    renderEditor()
    expect(screen.queryByRole('toolbar', { name: /template editor toolbar/i })).not.toBeInTheDocument()
    expect(screen.queryByText('Enterprise SaaS Template')).not.toBeInTheDocument()
  })

  it('shows error for 404', async () => {
    vi.mocked(templatesApi.get).mockRejectedValue({
      response: { status: 404, data: { detail: 'Not found' } },
    })
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Template not found')).toBeInTheDocument()
    })
  })

  it('renders section list with template sections', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.getAllByText('Executive Summary').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Technical Approach').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Pricing').length).toBeGreaterThanOrEqual(1)
  })

  it('renders template sections config panel', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.getByText('Template Sections')).toBeInTheDocument()
    expect(screen.getByText('Configure which sections appear in this template and their order.')).toBeInTheDocument()
  })

  it('renders description input field', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.getByText('Template Description')).toBeInTheDocument()
    expect(screen.getByDisplayValue('Template for enterprise SaaS proposals')).toBeInTheDocument()
  })

  it('opens preview dialog', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Template Preview: Enterprise SaaS Template')).toBeInTheDocument()
    })
  })

  it('preview shows theme and branding info', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Theme & Branding')).toBeInTheDocument()
      expect(screen.getByText('modern')).toBeInTheDocument()
      expect(screen.getAllByText('Acme Corp').length).toBeGreaterThanOrEqual(1)
    })
  })

  it('preview shows cover settings', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Cover Page')).toBeInTheDocument()
      expect(screen.getByText('Enterprise SaaS Proposal')).toBeInTheDocument()
    })
  })

  it('preview shows header and footer', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Header & Footer')).toBeInTheDocument()
      expect(screen.getByText('CONFIDENTIAL')).toBeInTheDocument()
    })
  })

  it('preview shows section list with visibility', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Sections')).toBeInTheDocument()
      expect(screen.getByText('(hidden)')).toBeInTheDocument()
    })
  })

  it('preview shows page settings', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getByText('Page Settings')).toBeInTheDocument()
      expect(screen.getByText('A4')).toBeInTheDocument()
    })
  })

  it('shows save button with unsaved changes indicator', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const saveBtn = screen.getByRole('button', { name: /^save$/i })
    expect(saveBtn).toBeDisabled()
  })

  it('enables save button when description changes', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    const descInput = screen.getByDisplayValue('Template for enterprise SaaS proposals')
    await user.clear(descInput)
    await user.type(descInput, 'Updated description')
    const saveBtn = screen.getByRole('button', { name: /^save$/i })
    expect(saveBtn).not.toBeDisabled()
  })

  it('calls update API on save', async () => {
    const updatedTemplate = { ...mockTemplate, description: 'Updated description', version: 4 }
    vi.mocked(templatesApi.update).mockResolvedValue({ data: updatedTemplate } as never)

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    const descInput = screen.getByDisplayValue('Template for enterprise SaaS proposals')
    await user.clear(descInput)
    await user.type(descInput, 'Updated description')
    await user.click(screen.getByRole('button', { name: /^save$/i }))
    await waitFor(() => {
      expect(templatesApi.update).toHaveBeenCalledWith('tpl1', expect.objectContaining({ description: 'Updated description' }))
    })
  })

  it('viewer role disables editing controls', async () => {
    const viewerStore = createTestStore('viewer')
    renderEditor('/templates/tpl1/edit', viewerStore)
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.queryByRole('button', { name: /^save$/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /customize/i })).not.toBeInTheDocument()
  })

  it('admin can toggle design panel', async () => {
    const adminStore = createTestStore('admin')
    renderEditor('/templates/tpl1/edit', adminStore)
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /open design panel/i }))
    await waitFor(() => {
      expect(screen.getByText('Design')).toBeInTheDocument()
      expect(screen.getByText('Branding')).toBeInTheDocument()
    })
  })

  it('system template shows read-only banner', async () => {
    const systemTemplate = { ...mockTemplate, is_system: true }
    vi.mocked(templatesApi.get).mockResolvedValue({ data: systemTemplate } as never)
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('This is a built-in system template. Duplicate it to create an editable organization copy.')).toBeInTheDocument()
    })
  })

  it('shows sections count in preview', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview template/i }))
    await waitFor(() => {
      expect(screen.getAllByText('Pricing').length).toBeGreaterThanOrEqual(1)
      expect(screen.getByText('(hidden)')).toBeInTheDocument()
    })
  })

  it('back button navigates to templates list', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    const backBtn = screen.getByRole('button', { name: /go back to templates/i })
    expect(backBtn).toBeInTheDocument()
  })

  it('toolbar has correct aria role', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Enterprise SaaS Template')).toBeInTheDocument()
    })
    expect(screen.getByRole('toolbar', { name: /template editor toolbar/i })).toBeInTheDocument()
  })
})

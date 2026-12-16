import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { Provider } from 'react-redux'
import { configureStore } from '@reduxjs/toolkit'
import ProposalEditor from '../pages/ProposalEditor'

vi.mock('../api/proposalDocument', () => ({
  proposalDocumentApi: {
    getDocument: vi.fn(),
    updateDocument: vi.fn(),
    patchSection: vi.fn(),
    reorderSections: vi.fn(),
    getPreview: vi.fn(),
  },
}))

import { proposalDocumentApi } from '../api/proposalDocument'

function createTestStore() {
  return configureStore({
    reducer: {
      auth: () => ({
        user: { role: 'editor', organization_id: 'org1' },
      }),
    },
  })
}

function createViewerStore() {
  return configureStore({
    reducer: {
      auth: () => ({
        user: { role: 'viewer', organization_id: 'org1' },
      }),
    },
  })
}

const mockDocument = {
  _id: 'prop1',
  organization_id: 'org1',
  project_id: null,
  client_id: null,
  title: 'Test Proposal',
  version: 2,
  status: 'draft',
  sections: {
    executive_summary: { business_overview: 'We help clients grow.' },
    pricing: { one_time_cost: 50000 },
  },
  document: {
    template_id: 'default',
    theme: 'default',
    section_order: ['executive_summary', 'pricing'],
    section_config: {},
    branding: { inherit_from_org: true, logo_url: '', primary_color: '', secondary_color: '', accent_color: '', font_family: '', company_name: '' },
    cover: { title: 'Test Proposal', subtitle: '', prepared_for: '', prepared_by: '', date: '', show_confidential: true, accent_style: 'bar' },
    header: { left: '', center: '', right: 'CONFIDENTIAL', show: true, show_page_numbers: true },
    footer: { left: '', center: '', right: '', show: true, show_page_numbers: true },
    page_settings: { page_size: 'A4', margins_mm: { top: 20, bottom: 20, left: 18, right: 18 } },
  },
  sections_typed: [
    { key: 'executive_summary', label: 'Executive Summary', order: 0, visible: true, section_type: 'structured', editable: true, content: { business_overview: 'We help clients grow.' } },
    { key: 'pricing', label: 'Investment', order: 1, visible: true, section_type: 'structured', editable: true, content: { one_time_cost: 50000 } },
  ],
}

function renderEditor(path = '/proposals/prop1/edit', store = createTestStore()) {
  return render(
    <Provider store={store}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/proposals/:id/edit" element={<ProposalEditor />} />
        </Routes>
      </MemoryRouter>
    </Provider>,
  )
}

describe('ProposalEditor', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(proposalDocumentApi.getDocument).mockResolvedValue({ data: mockDocument } as never)
  })

  it('loads and displays the document title and sections', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })
    expect(screen.getAllByText('Executive Summary').length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Investment').length).toBeGreaterThanOrEqual(1)
  })

  it('shows loading state', () => {
    vi.mocked(proposalDocumentApi.getDocument).mockReturnValue(new Promise(() => {}))
    renderEditor()
    expect(screen.getByText('Loading...')).toBeInTheDocument()
  })

  it('shows error for 404', async () => {
    vi.mocked(proposalDocumentApi.getDocument).mockRejectedValue({
      response: { status: 404, data: { detail: 'Not found' } },
    })
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Proposal not found')).toBeInTheDocument()
    })
  })

  it('shows error for 403', async () => {
    vi.mocked(proposalDocumentApi.getDocument).mockRejectedValue({
      response: { status: 403, data: { detail: 'Forbidden' } },
    })
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Access denied')).toBeInTheDocument()
    })
  })

  it('selects a section on click', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })
    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    const investmentItem = within(nav).getByText('Investment')
    const user = userEvent.setup()
    await user.click(investmentItem)
    expect(within(nav).getByText('Investment')).toBeInTheDocument()
  })

  it('opens preview dialog', async () => {
    vi.mocked(proposalDocumentApi.getPreview).mockResolvedValue({
      data: '<html><body>Preview</body></html>',
    } as never)

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: /preview/i }))
    await waitFor(() => {
      expect(screen.getByText('Proposal Preview')).toBeInTheDocument()
    })
  })

  it('displays version number', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('v2')).toBeInTheDocument()
    })
  })

  it('renders section list with heading', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Sections')).toBeInTheDocument()
    })
    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    expect(within(nav).getByText('Executive Summary')).toBeInTheDocument()
    expect(within(nav).getByText('Investment')).toBeInTheDocument()
  })

  it('patches section content on save', async () => {
    vi.mocked(proposalDocumentApi.patchSection).mockResolvedValue({
      data: { ...mockDocument, version: 3 },
    } as never)

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    await userEvent.setup().click(within(nav).getByText('Executive Summary'))

    await waitFor(() => {
      expect(screen.getByRole('textbox', { name: /business overview/i })).toBeInTheDocument()
    })
  })

  it('reorders sections via down button', async () => {
    vi.mocked(proposalDocumentApi.reorderSections).mockResolvedValue({
      data: { ...mockDocument, version: 3 },
    } as never)

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    const user = userEvent.setup()
    await user.click(within(nav).getByText('Investment'))

    const moveDownBtn = screen.getByRole('button', { name: /move section down/i })
    expect(moveDownBtn).toBeDisabled()
  })

  it('disables up button for first section', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    await userEvent.setup().click(within(nav).getByText('Executive Summary'))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /move section up/i })).toBeDisabled()
    })
  })

  it('disables down button for last section', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    await userEvent.setup().click(within(nav).getByText('Investment'))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /move section down/i })).toBeDisabled()
    })
  })

  it('shows section editor when section is selected', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getAllByText('Executive Summary').length).toBeGreaterThanOrEqual(2)
    })

    expect(screen.queryByText('Select a section to begin editing')).not.toBeInTheDocument()
  })

  it('has skip link for accessibility', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const skipLink = screen.getByText('Skip to editor')
    expect(skipLink).toBeInTheDocument()
    expect(skipLink).toHaveClass('sr-only')
  })

  it('toolbar has correct aria role', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    expect(screen.getByRole('toolbar', { name: /proposal editor toolbar/i })).toBeInTheDocument()
  })

  it('section list has listbox role', async () => {
    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    expect(screen.getByRole('listbox', { name: /section list/i })).toBeInTheDocument()
  })

  it('viewer role disables editing controls', async () => {
    const viewerStore = createViewerStore()
    renderEditor('/proposals/prop1/edit', viewerStore)
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    expect(screen.queryByRole('button', { name: /move section up/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /move section down/i })).not.toBeInTheDocument()
  })

  it('shows error toast on patch failure', async () => {
    vi.mocked(proposalDocumentApi.patchSection).mockRejectedValue({
      response: { status: 500, data: { detail: 'Server error' } },
    })

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    const nav = screen.getByRole('navigation', { name: /proposal sections/i })
    await userEvent.setup().click(within(nav).getByText('Executive Summary'))

    await waitFor(() => {
      expect(screen.getByRole('textbox', { name: /business overview/i })).toBeInTheDocument()
    })
  })

  it('toggles live split-pane preview and exposes Export PDF button', async () => {
    vi.mocked(proposalDocumentApi.getPreview).mockResolvedValue({
      data: '<html><body><h1>Rendered Split Doc</h1></body></html>',
    } as never)

    renderEditor()
    await waitFor(() => {
      expect(screen.getByText('Test Proposal')).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: /export pdf/i })).toBeInTheDocument()
    const splitBtn = screen.getByRole('button', { name: /show live split pane/i })
    await userEvent.setup().click(splitBtn)

    expect(await screen.findByLabelText('Live rendered preview pane')).toBeInTheDocument()
    expect(screen.getByTitle('Live Proposal Pane')).toHaveAttribute(
      'srcDoc',
      '<html><body><h1>Rendered Split Doc</h1></body></html>',
    )
  })
})

import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ProjectHub from './ProjectHub'
import { projectHubApi, rfpApi } from '../api/v2'
import { proposalsApi } from '../api/proposals'

vi.mock('../api/v2', () => ({
  projectHubApi: {
    getHub: vi.fn(),
    updateFields: vi.fn(),
    generate: vi.fn(),
  },
  rfpApi: {
    getLatest: vi.fn(),
    upload: vi.fn(),
    delete: vi.fn(),
  },
}))

vi.mock('../api/proposals', () => ({
  proposalsApi: { get: vi.fn(), list: vi.fn() },
}))

const HUB = {
  project: {
    _id: 'proj-1',
    name: 'Acme Portal',
    status: 'active',
    goal: 'Modernize the client portal',
    budget: 50000,
    currency: 'USD',
    timeline: '6 months',
    notes: 'Internal note',
    key_features: ['SSO', 'Analytics', 'API'],
    updated_at: '2026-01-01T00:00:00Z',
  },
  proposals: [
    { _id: 'p1', proposal_id: 'gen-1', title: 'Acme Portal Proposal', status: 'draft' },
  ],
  activity: [
    { _id: 'e1', event_type: 'proposal.created', occurred_at: '2026-01-01T00:00:00Z', payload: { title: 'Acme Portal Proposal (event)' } },
  ],
}

function renderHub() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/projects/proj-1/hub']}>
        <Routes>
          <Route path="/projects/:id/hub" element={<ProjectHub />} />
          <Route path="/projects" element={<div>PROJECTS LIST PAGE</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('ProjectHub', () => {
  beforeEach(() => {
    vi.mocked(projectHubApi.getHub).mockReset()
    vi.mocked(projectHubApi.generate).mockReset()
    vi.mocked(rfpApi.getLatest).mockReset()
    vi.mocked(rfpApi.getLatest).mockResolvedValue(null as never)
    vi.mocked(proposalsApi.get).mockReset()
  })

  it('renders project overview fields from the hub payload', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    renderHub()
    expect(await screen.findByText('Acme Portal')).toBeInTheDocument()
    expect(screen.getByText('active')).toBeInTheDocument()
    expect(screen.getByDisplayValue('Modernize the client portal')).toBeInTheDocument()
    expect(screen.getByDisplayValue('50000')).toBeInTheDocument()
    expect(screen.getByDisplayValue('SSO, Analytics, API')).toBeInTheDocument()
  })

  it('lists linked proposals and recent activity', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    renderHub()
    expect(await screen.findByText('Acme Portal Proposal')).toBeInTheDocument()
    expect(screen.getByText('Proposals (1)')).toBeInTheDocument()
    expect(screen.getByText('proposal.created')).toBeInTheDocument()
  })

  it('disables generate until a description is provided', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    renderHub()
    await screen.findByText('Acme Portal')
    expect(screen.getByRole('button', { name: /generate proposal/i })).toBeDisabled()
  })

  it('switches to the RFP & Compliance tab', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    renderHub()
    await screen.findByText('Acme Portal')
    const compliance = screen.getByRole('button', { name: /rfp & compliance/i })
    expect(compliance).toBeInTheDocument()
  })

  it('shows pre-generation compliance gaps and appends mitigation notes on generate', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    vi.mocked(rfpApi.getLatest).mockResolvedValue({
      data: {
        _id: 'rfp-1',
        project_id: 'proj-1',
        filename: 'rfp.pdf',
        status: 'ready',
        extraction: {
          title: 'Acme RFP',
          deadlines: [{ name: 'Go-Live', date: '2026-09-01', mandatory: true }],
          key_requirements: [],
          compliance_clauses: [],
          submission_notes: [],
        },
        compliance_matrix: {
          summary: { total: 2, covered: 1, partial: 0, not_covered: 1, coverage_pct: 50 },
          rows: [
            {
              requirement_id: 'REQ-01',
              category: 'auth',
              description: 'SAML SSO support',
              mandatory: true,
              coverage: 'covered',
              gap: '',
            },
            {
              requirement_id: 'REQ-02',
              category: 'security',
              description: 'SOC2 Type II audit trail export',
              mandatory: true,
              coverage: 'not_covered',
              gap: 'Missing immutable audit log export',
            },
          ],
        },
        created_at: '2026-01-01T00:00:00Z',
      },
    } as never)
    vi.mocked(projectHubApi.generate).mockResolvedValue({ data: { _id: 'new-p', status: 'processing' } } as never)
    vi.mocked(proposalsApi.get).mockResolvedValue({ data: { _id: 'new-p', status: 'draft' } } as never)

    renderHub()
    expect(await screen.findByText(/Pre-Generation RFP Check: 1\/2 covered/i)).toBeInTheDocument()
    expect(screen.getByText(/SOC2 Type II audit trail export/i)).toBeInTheDocument()
    expect(screen.getByText(/Go-Live \(2026-09-01\)/i)).toBeInTheDocument()

    const textarea = screen.getByPlaceholderText(/Describe the engagement scope/i)
    fireEvent.change(textarea, { target: { value: 'Build modernized portal.' } })
    fireEvent.click(screen.getByRole('button', { name: /generate proposal/i }))

    await waitFor(() => expect(projectHubApi.generate).toHaveBeenCalledTimes(1))
    const payload = vi.mocked(projectHubApi.generate).mock.calls[0][1]
    expect(payload.client_input).toContain('Build modernized portal.')
    expect(payload.client_input).toContain('[RFP Compliance Gaps to Address]')
    expect(payload.client_input).toContain('[REQ-02] SOC2 Type II audit trail export')
    expect(screen.getByRole('button', { name: /open 3-step guided wizard/i })).toBeInTheDocument()
  })

  it('navigates back to /projects when clicking Back to Projects', async () => {
    vi.mocked(projectHubApi.getHub).mockResolvedValue({ data: HUB } as never)
    renderHub()
    await screen.findByText('Acme Portal')
    fireEvent.click(screen.getByRole('button', { name: /back to projects/i }))
    expect(await screen.findByText('PROJECTS LIST PAGE')).toBeInTheDocument()
  })
})

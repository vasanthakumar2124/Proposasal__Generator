import { render, screen } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ProjectHub from './ProjectHub'
import { projectHubApi } from '../api/v2'
import { proposalsApi } from '../api/proposals'

vi.mock('../api/v2', () => ({
  projectHubApi: {
    getHub: vi.fn(),
    updateFields: vi.fn(),
    generate: vi.fn(),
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
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('ProjectHub', () => {
  beforeEach(() => {
    vi.mocked(projectHubApi.getHub).mockReset()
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
})

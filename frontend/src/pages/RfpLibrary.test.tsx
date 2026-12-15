import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import RfpLibrary from './RfpLibrary'
import { rfpApi } from '../api/v2'

vi.mock('../api/v2', () => ({
  rfpApi: {
    listOrg: vi.fn(),
  },
}))

const ORG_RFPS = [
  {
    _id: 'rfp-1',
    project_id: 'proj-1',
    project_name: 'Civic Portal',
    project_status: 'active',
    filename: 'civic_rfp.pdf',
    status: 'extracted',
    extraction: {
      title: 'Civic Modernization RFP',
      client_name: 'City Hall',
      deadlines: [{ name: 'Go-Live', date: '2026-09-01', mandatory: true }],
      key_requirements: [],
      compliance_clauses: [],
      submission_notes: [],
    },
    compliance_matrix: {
      rows: [],
      summary: { total: 4, covered: 3, partial: 1, not_covered: 0, coverage_pct: 75 },
    },
    created_at: '2026-02-01T00:00:00Z',
  },
  {
    _id: 'rfp-2',
    project_id: 'proj-2',
    project_name: 'Fintech Wallet',
    project_status: 'active',
    filename: 'wallet_rfp.docx',
    status: 'extracted',
    extraction: {
      title: 'Digital Wallet RFP',
      client_name: 'Acme Bank',
      deadlines: [],
      key_requirements: [],
      compliance_clauses: [],
      submission_notes: [],
    },
    compliance_matrix: {
      rows: [],
      summary: { total: 2, covered: 2, partial: 0, not_covered: 0, coverage_pct: 100 },
    },
    created_at: '2026-01-15T00:00:00Z',
  },
]

function renderLibrary() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <RfpLibrary />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('RfpLibrary', () => {
  beforeEach(() => {
    vi.mocked(rfpApi.listOrg).mockReset()
  })

  it('fetches org RFPs in a single query and filters by search', async () => {
    vi.mocked(rfpApi.listOrg).mockResolvedValue({ data: ORG_RFPS } as never)
    renderLibrary()

    expect(await screen.findByText('Civic Modernization RFP')).toBeInTheDocument()
    expect(screen.getByText('Digital Wallet RFP')).toBeInTheDocument()
    expect(rfpApi.listOrg).toHaveBeenCalledTimes(1)

    fireEvent.change(screen.getByPlaceholderText(/Search by RFP, project, or client/i), {
      target: { value: 'Acme Bank' },
    })
    expect(screen.getByText('Digital Wallet RFP')).toBeInTheDocument()
    expect(screen.queryByText('Civic Modernization RFP')).not.toBeInTheDocument()
  })

  it('renders empty state when org has no RFPs', async () => {
    vi.mocked(rfpApi.listOrg).mockResolvedValue({ data: [] } as never)
    renderLibrary()

    expect(await screen.findByText('No RFPs found')).toBeInTheDocument()
  })
})

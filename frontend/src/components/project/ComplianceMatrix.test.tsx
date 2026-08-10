import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import ComplianceMatrix from './ComplianceMatrix'
import { rfpApi } from '../../api/v2'

vi.mock('../../api/v2', () => ({
  rfpApi: {
    getLatest: vi.fn(),
    upload: vi.fn(),
    delete: vi.fn(),
  },
}))

function renderMatrix() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <ComplianceMatrix projectId="proj-1" />
    </QueryClientProvider>
  )
}

describe('ComplianceMatrix', () => {
  beforeEach(() => {
    vi.mocked(rfpApi.getLatest).mockReset()
    vi.mocked(rfpApi.upload).mockReset()
  })

  it('shows the empty state when no RFP is uploaded', async () => {
    vi.mocked(rfpApi.getLatest).mockRejectedValue({ response: { status: 404 } } as never)
    renderMatrix()
    expect(await screen.findByText(/No RFP uploaded yet/)).toBeInTheDocument()
  })

  it('renders the compliance matrix rows and summary badges', async () => {
    vi.mocked(rfpApi.getLatest).mockResolvedValue({
      data: {
        _id: 'rfp1',
        filename: 'tender.pdf',
        compliance_matrix: {
          summary: { total: 2, covered: 1, partial: 0, not_covered: 1 },
          rows: [
            { requirement_id: 'r1', description: 'Provide API docs', category: 'delivery', mandatory: true, coverage: 'covered', gap: '' },
            { requirement_id: 'r2', description: 'ISO 27001 evidence', category: 'security', mandatory: true, coverage: 'not_covered', gap: 'No cert on file' },
          ],
        },
        extraction: { compliance_clauses: [], deadlines: [] },
      },
    } as never)
    renderMatrix()
    expect(await screen.findByText('Provide API docs')).toBeInTheDocument()
    expect(screen.getByText('ISO 27001 evidence')).toBeInTheDocument()
    expect(screen.getByText('No cert on file')).toBeInTheDocument()
    expect(screen.getByText('2 requirements')).toBeInTheDocument()
    expect(screen.getByText('1 covered')).toBeInTheDocument()
    expect(screen.getByText('Not Covered')).toBeInTheDocument()
  })

  it('uploads a file and refreshes the matrix', async () => {
    let rfp: unknown = null
    vi.mocked(rfpApi.getLatest).mockImplementation(async () => ({ data: rfp }) as never)
    vi.mocked(rfpApi.upload).mockImplementation(async () => {
      rfp = {
        _id: 'rfp2',
        filename: 'new.pdf',
        compliance_matrix: {
          summary: { total: 1, covered: 1, partial: 0, not_covered: 0 },
          rows: [
            { requirement_id: 'r9', description: 'On-site workshop', category: 'delivery', mandatory: false, coverage: 'covered', gap: '' },
          ],
        },
        extraction: { compliance_clauses: [], deadlines: [] },
      }
      return rfp as never
    })
    const { container } = renderMatrix()
    await waitFor(() => expect(rfpApi.getLatest).toHaveBeenCalledWith('proj-1'))
    const input = container.querySelector('input[type="file"]') as HTMLInputElement
    await userEvent.upload(input, new File(['x'], 'new.pdf', { type: 'application/pdf' }))
    await waitFor(() => expect(rfpApi.upload).toHaveBeenCalled())
    expect(await screen.findByText('On-site workshop')).toBeInTheDocument()
    expect(screen.getAllByText('new.pdf').length).toBeGreaterThan(0)
  })
})

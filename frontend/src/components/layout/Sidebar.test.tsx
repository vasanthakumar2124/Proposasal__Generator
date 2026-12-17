import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, it, expect, vi } from 'vitest'
import { Sidebar } from './Sidebar'
import { authApi } from '../../api/auth'

vi.mock('../../api/auth', () => ({
  authApi: { logout: vi.fn().mockResolvedValue({ data: { message: 'Logged out' } }) },
}))

const mockDispatch = vi.fn()

vi.mock('../../store/hooks', () => ({
  useAppSelector: () => ({ user: { name: 'Jane Doe', email: 'jane@acme.com' } }),
  useAppDispatch: () => mockDispatch,
}))

function renderSidebar(collapsed = false) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route path="/dashboard" element={<Sidebar collapsed={collapsed} onToggle={vi.fn()} />} />
          <Route path="/login" element={<div>LoginPage</div>} />
          <Route path="/settings" element={<div>SettingsProfile</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Sidebar', () => {
  it('renders the 5 consolidated top-level navigation items', () => {
    renderSidebar(false)

    const links = screen.getAllByRole('link')
    expect(links).toHaveLength(5)
    expect(links.map((l) => l.textContent)).toEqual([
      'Dashboard',
      'Projects & RFPs',
      'Proposals',
      'Company & Knowledge',
      'Settings',
    ])
    expect(screen.getByText('Jane Doe')).toBeInTheDocument()
    expect(screen.getByAltText('ProposIQ')).toBeInTheDocument()
    expect(screen.getByText('Propos')).toBeInTheDocument()
    expect(screen.getByText('IQ')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /log out/i })).toBeInTheDocument()
  })

  it('logs out from sidebar footer and redirects to /login', async () => {
    mockDispatch.mockClear()
    renderSidebar(false)
    await userEvent.click(screen.getByRole('button', { name: /log out/i }))
    expect(authApi.logout).toHaveBeenCalled()
    expect(mockDispatch).toHaveBeenCalled()
    expect(await screen.findByText('LoginPage')).toBeInTheDocument()
  })
})

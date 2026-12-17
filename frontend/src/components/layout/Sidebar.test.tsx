import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, it, expect, vi } from 'vitest'
import { Sidebar } from './Sidebar'

vi.mock('../../store/hooks', () => ({
  useAppSelector: () => ({ user: { name: 'Jane Doe', email: 'jane@acme.com' } }),
}))

describe('Sidebar', () => {
  it('renders the 5 consolidated top-level navigation items', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Sidebar collapsed={false} onToggle={vi.fn()} />
      </MemoryRouter>
    )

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
  })
})

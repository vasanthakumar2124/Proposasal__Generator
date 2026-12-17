import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Provider } from 'react-redux'
import { configureStore } from '@reduxjs/toolkit'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, it, expect } from 'vitest'
import Login from './Login'
import Register from './Register'
import ForgotPassword from './ForgotPassword'

function createTestStore(authOverrides: Record<string, unknown> = {}) {
  return configureStore({
    reducer: {
      auth: () => ({
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        loading: false,
        error: null,
        ...authOverrides,
      }),
    },
  })
}

function renderLogin(authOverrides: Record<string, unknown> = {}) {
  const store = createTestStore(authOverrides)
  return render(
    <Provider store={store}>
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
        </Routes>
      </MemoryRouter>
    </Provider>
  )
}

describe('Login UI', () => {
  it('renders ProposIQ branding, hero footer text, and Sign In form controls', () => {
    renderLogin()

    expect(screen.getByAltText('ProposIQ')).toBeInTheDocument()
    expect(screen.getByAltText('Proposiq AI Emblem')).toBeInTheDocument()
    expect(screen.getByText('Smart AI-Powered Proposal Creation')).toBeInTheDocument()
    expect(
      screen.getByText('Turn complex RFPs into Winning Proposals in minutes')
    ).toBeInTheDocument()

    expect(screen.getByRole('heading', { name: 'Sign In' })).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
    expect(screen.getByLabelText('Remember me')).toBeChecked()
    expect(screen.getByRole('link', { name: 'Forgot Password?' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sign In' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Sign up' })).toBeInTheDocument()
  })

  it('toggles password visibility when clicking the eye button', async () => {
    renderLogin()
    const passwordInput = screen.getByLabelText('Password')
    expect(passwordInput).toHaveAttribute('type', 'password')

    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(passwordInput).toHaveAttribute('type', 'text')

    await userEvent.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(passwordInput).toHaveAttribute('type', 'password')
  })

  it('shows validation errors on invalid submit', async () => {
    renderLogin()
    await userEvent.type(screen.getByLabelText('Email'), 'not-an-email')
    await userEvent.click(screen.getByRole('button', { name: 'Sign In' }))

    expect(await screen.findByText('Invalid email address')).toBeInTheDocument()
    expect(await screen.findByText('Password is required')).toBeInTheDocument()
  })

  it('navigates to Register and Forgot Password routes', async () => {
    renderLogin()
    await userEvent.click(screen.getByRole('link', { name: 'Sign up' }))
    expect(await screen.findByRole('heading', { name: 'Create your account' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Sign in' }))
    expect(await screen.findByRole('heading', { name: 'Sign In' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('link', { name: 'Forgot Password?' }))
    expect(await screen.findByRole('heading', { name: 'Reset your password' })).toBeInTheDocument()
  })
})

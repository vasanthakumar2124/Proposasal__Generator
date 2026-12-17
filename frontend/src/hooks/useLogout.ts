import { useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { authApi } from '../api/auth'
import { useAppDispatch } from '../store/hooks'
import { logout } from '../store/slices/authSlice'

/** Revoke session, clear cached tenant data, and return to the login screen. */
export function useLogout() {
  const dispatch = useAppDispatch()
  const queryClient = useQueryClient()
  const navigate = useNavigate()

  return useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      // Local logout must proceed even if token revocation fails.
    }
    dispatch(logout())
    queryClient.clear()
    navigate('/login', { replace: true })
  }, [dispatch, queryClient, navigate])
}

import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios'
import type { ApiError } from '../types/common'

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1'

export function createApiClient(baseURL: string) {
  const client = axios.create({
    baseURL,
    headers: {
      'Content-Type': 'application/json',
    },
    timeout: 300000,
  })

  client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('access_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  })

  client.interceptors.response.use(
    (response) => response,
    async (error: AxiosError<ApiError>) => {
      const originalRequest = error.config as InternalAxiosRequestConfig & { _retry?: boolean }

      const requestUrl = originalRequest?.url || ''
      const isAuthEndpoint = /\/auth\/(?:login|register|refresh)\b/.test(requestUrl)

      if (error.response?.status === 401 && !isAuthEndpoint && !originalRequest._retry) {
        originalRequest._retry = true
        const refreshToken = localStorage.getItem('refresh_token')

        if (refreshToken) {
          try {
            const { data } = await axios.post(`${API_BASE}/auth/refresh`, {
              refresh_token: refreshToken,
            })
            localStorage.setItem('access_token', data.access_token)
            localStorage.setItem('refresh_token', data.refresh_token)
            originalRequest.headers.Authorization = `Bearer ${data.access_token}`
            return client(originalRequest)
          } catch {
            localStorage.removeItem('access_token')
            localStorage.removeItem('refresh_token')
            if (window.location.pathname !== '/login') {
              window.location.href = '/login'
            }
          }
        } else {
          localStorage.removeItem('access_token')
          if (window.location.pathname !== '/login') {
            window.location.href = '/login'
          }
        }
      }

      return Promise.reject(error)
    }
  )

  return client
}

const apiClient = createApiClient(API_BASE)

export default apiClient

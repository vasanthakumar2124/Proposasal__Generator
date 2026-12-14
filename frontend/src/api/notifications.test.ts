import { describe, it, expect, vi, beforeEach } from 'vitest'
import { notificationsApi } from './notifications'

vi.mock('./client', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
  },
}))

import apiClient from './client'

describe('notificationsApi', () => {
  beforeEach(() => {
    vi.mocked(apiClient.get).mockReset()
    vi.mocked(apiClient.post).mockReset()
    vi.mocked(apiClient.put).mockReset()
  })

  it('list calls GET /notifications with params', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    await notificationsApi.list({ limit: 5, unread_only: true })
    expect(apiClient.get).toHaveBeenCalledWith('/notifications', {
      params: { limit: 5, unread_only: true },
    })
  })

  it('list calls GET /notifications without params', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { items: [], total: 0 } } as never)
    await notificationsApi.list()
    expect(apiClient.get).toHaveBeenCalledWith('/notifications', { params: undefined })
  })

  it('unreadCount calls GET /notifications/unread-count', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { unread_count: 5 } } as never)
    const res = await notificationsApi.unreadCount()
    expect(apiClient.get).toHaveBeenCalledWith('/notifications/unread-count')
    expect(res.data.unread_count).toBe(5)
  })

  it('markRead calls POST /notifications/mark-read', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { success: true } } as never)
    await notificationsApi.markRead('notif123')
    expect(apiClient.post).toHaveBeenCalledWith('/notifications/mark-read', {
      notification_id: 'notif123',
    })
  })

  it('markAllRead calls POST /notifications/mark-all-read', async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { count: 3 } } as never)
    await notificationsApi.markAllRead()
    expect(apiClient.post).toHaveBeenCalledWith('/notifications/mark-all-read')
  })

  it('getPreferences calls GET /notifications/preferences', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({
      data: { proposal_in_app: true, proposal_email: true },
    } as never)
    await notificationsApi.getPreferences()
    expect(apiClient.get).toHaveBeenCalledWith('/notifications/preferences')
  })

  it('updatePreferences calls PUT /notifications/preferences', async () => {
    vi.mocked(apiClient.put).mockResolvedValue({ data: {} } as never)
    const prefs = {
      proposal_in_app: true,
      proposal_email: false,
      collaboration_in_app: true,
      collaboration_email: true,
      billing_in_app: true,
      billing_email: true,
      account_in_app: true,
      account_email: false,
    }
    await notificationsApi.updatePreferences(prefs)
    expect(apiClient.put).toHaveBeenCalledWith('/notifications/preferences', prefs)
  })
})

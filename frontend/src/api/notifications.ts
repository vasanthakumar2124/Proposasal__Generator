import apiClient from './client'

export interface Notification {
  id: string
  organization_id: string
  user_id: string
  type: string
  category: string
  title: string
  message: string
  data: Record<string, unknown>
  read: boolean
  read_at: string | null
  created_at: string
}

export interface NotificationListResponse {
  items: Notification[]
  total: number
  unread_count: number
}

export interface NotificationPreferences {
  proposal_in_app: boolean
  proposal_email: boolean
  collaboration_in_app: boolean
  collaboration_email: boolean
  billing_in_app: boolean
  billing_email: boolean
  account_in_app: boolean
  account_email: boolean
}

export const notificationsApi = {
  list: (params?: { skip?: number; limit?: number; unread_only?: boolean }) =>
    apiClient.get<NotificationListResponse>('/notifications', { params }),

  unreadCount: () =>
    apiClient.get<{ unread_count: number }>('/notifications/unread-count'),

  markRead: (notificationId: string) =>
    apiClient.post('/notifications/mark-read', { notification_id: notificationId }),

  markAllRead: () =>
    apiClient.post('/notifications/mark-all-read'),

  getPreferences: () =>
    apiClient.get<NotificationPreferences>('/notifications/preferences'),

  updatePreferences: (prefs: NotificationPreferences) =>
    apiClient.put<NotificationPreferences>('/notifications/preferences', prefs),
}

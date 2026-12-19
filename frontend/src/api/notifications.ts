import { request } from './client'
import type { NotificationList } from './types'

export const notificationsApi = {
  list: (limit = 20) => request<NotificationList>(`/api/notifications?limit=${limit}`),

  markRead: (id: string) => request<void>(`/api/notifications/${id}/read`, { method: 'POST' }),

  markAllRead: () => request<void>('/api/notifications/read-all', { method: 'POST' }),
}

import { request } from './client'
import type { Conversation } from './types'

export const conversationsApi = {
  list: () => request<Conversation[]>('/api/conversations'),

  create: () => request<Conversation>('/api/conversations', { method: 'POST' }),

  get: (id: string) => request<Conversation>(`/api/conversations/${id}`),

  remove: (id: string) => request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),

  messages: (id: string) => request<unknown[]>(`/api/conversations/${id}/messages`),
}

export function chatUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/chat`
}

import { ApiError, request } from './client'
import type { User } from './types'

export const authApi = {
  me: async (): Promise<User | null> => {
    try {
      return await request<User>('/api/auth/me')
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null
      throw error
    }
  },

  login: (email: string, password: string) =>
    request<User>('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    }),

  register: (email: string, password: string, displayName?: string) =>
    request<User>('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password, display_name: displayName?.trim() || null }),
    }),

  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
}

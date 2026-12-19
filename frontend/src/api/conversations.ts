import { request } from './client'
import type { AnswerPayload, Conversation, RunRecord, RunState } from './types'

export const conversationsApi = {
  list: () => request<Conversation[]>('/api/conversations'),

  create: (projectId?: string) =>
    request<Conversation>('/api/conversations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ project_id: projectId ?? null }),
    }),

  get: (id: string) => request<Conversation>(`/api/conversations/${id}`),

  remove: (id: string) => request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),

  updateModel: (id: string, model: string) =>
    request<Conversation>(`/api/conversations/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model }),
    }),

  messages: (id: string) => request<unknown[]>(`/api/conversations/${id}/messages`),

  runState: (id: string) => request<RunState>(`/api/conversations/${id}/run`),

  cancelRun: (id: string) =>
    request<{ cancelled: boolean }>(`/api/conversations/${id}/cancel`, { method: 'POST' }),

  runs: (id: string) => request<RunRecord[]>(`/api/conversations/${id}/runs`),

  resume: (id: string, runId?: string, prompt?: string) =>
    request<{ run_id: string }>(`/api/conversations/${id}/resume`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId ?? null, prompt: prompt ?? null }),
    }),

  fork: (id: string, runId: string) =>
    request<Conversation>(`/api/conversations/${id}/runs/${runId}/fork`, { method: 'POST' }),

  answerQuestion: (id: string, payload: AnswerPayload) =>
    request<{ answered: boolean }>(`/api/conversations/${id}/answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
}

export function chatUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/chat`
}

export function streamUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/stream`
}

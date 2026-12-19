import { request } from './client'
import type {
  AdminOverview,
  Conversation,
  EvalRecord,
  FileItem,
  MemoryFile,
  Project,
  TaskTemplate,
  UsageMe,
} from './types'

const jsonHeaders = { 'Content-Type': 'application/json' }

export const projectsApi = {
  list: (archived: boolean) => request<Project[]>(`/api/projects?archived=${archived}`),
  create: (name: string, description?: string) =>
    request<Project>('/api/projects', {
      method: 'POST',
      headers: jsonHeaders,
      body: JSON.stringify({ name, description: description || null }),
    }),
  setArchived: (id: string, archived: boolean) =>
    request<Project>(`/api/projects/${id}`, {
      method: 'PATCH',
      headers: jsonHeaders,
      body: JSON.stringify({ archived }),
    }),
  remove: (id: string) => request<void>(`/api/projects/${id}?confirm=true`, { method: 'DELETE' }),
  conversations: (id: string) =>
    request<Conversation[]>(`/api/projects/${id}/conversations`),
  files: (id: string) => request<FileItem[]>(`/api/projects/${id}/files`),
}

export const templatesApi = {
  list: () => request<TaskTemplate[]>('/api/templates'),
}

export const memoryApi = {
  list: () => request<MemoryFile[]>('/api/memory'),
  remove: (path: string) =>
    request<void>(`/api/memory?path=${encodeURIComponent(path)}`, { method: 'DELETE' }),
}

export const feedbackApi = {
  submit: (conversationId: string, messageId: string, rating: 1 | -1, comment?: string) =>
    request<{ id: string; rating: number }>(
      `/api/conversations/${conversationId}/messages/${encodeURIComponent(messageId)}/feedback`,
      {
        method: 'POST',
        headers: jsonHeaders,
        body: JSON.stringify({ rating, comment: comment || null }),
      },
    ),
}

export const usageApi = {
  me: (days: number) => request<UsageMe>(`/api/usage/me?days=${days}`),
  overview: (days: number) => request<AdminOverview>(`/api/admin/overview?days=${days}`),
}

export const evalsApi = {
  list: () => request<EvalRecord[]>('/api/evals'),
}

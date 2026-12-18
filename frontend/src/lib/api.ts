import type { AppConfig, Conversation, FileItem } from './types'

export class ApiError extends Error {
  code: string
  status: number

  constructor(message: string, code: string, status: number) {
    super(message)
    this.code = code
    this.status = status
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError('无法连接到服务，请确认后端已启动', 'network_error', 0)
  }
  if (!res.ok) {
    let code = `http_${res.status}`
    let message = '请求失败，请稍后重试'
    try {
      const data = await res.json()
      if (data?.code) code = data.code
      if (data?.message) message = data.message
    } catch {
      /* ignore */
    }
    throw new ApiError(message, code, res.status)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const api = {
  getConfig: () => request<AppConfig>('/api/config'),

  listConversations: () => request<Conversation[]>('/api/conversations'),

  createConversation: () => request<Conversation>('/api/conversations', { method: 'POST' }),

  getConversation: (id: string) => request<Conversation>(`/api/conversations/${id}`),

  deleteConversation: (id: string) => request<void>(`/api/conversations/${id}`, { method: 'DELETE' }),

  getMessages: (id: string) => request<unknown[]>(`/api/conversations/${id}/messages`),

  listFiles: (id: string) => request<FileItem[]>(`/api/conversations/${id}/files`),

  uploadFile: (id: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<FileItem>(`/api/conversations/${id}/files`, { method: 'POST', body: form })
  },
}

export function fileContentUrl(fileId: string, download = false): string {
  return `/api/files/${fileId}/content${download ? '?download=1' : ''}`
}

export function outputsZipUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/files.zip`
}

import { request } from './client'
import type { FileItem } from './types'

export const filesApi = {
  list: (conversationId: string) => request<FileItem[]>(`/api/conversations/${conversationId}/files`),

  upload: (conversationId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<FileItem>(`/api/conversations/${conversationId}/files`, { method: 'POST', body: form })
  },
}

export function fileContentUrl(fileId: string, download = false): string {
  return `/api/files/${fileId}/content${download ? '?download=1' : ''}`
}

export function outputsZipUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/files.zip`
}

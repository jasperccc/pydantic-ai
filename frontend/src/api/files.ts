import { fetchResource, request } from './client'
import type { FileItem } from './types'

export const filesApi = {
  list: (conversationId: string) => request<FileItem[]>(`/api/conversations/${conversationId}/files`),

  upload: (conversationId: string, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<FileItem>(`/api/conversations/${conversationId}/files`, { method: 'POST', body: form })
  },

  remove: (fileId: string) => request<void>(`/api/files/${fileId}`, { method: 'DELETE' }),
}

export function fileContentUrl(fileId: string, download = false): string {
  return `/api/files/${fileId}/content${download ? '?download=1' : ''}`
}

export function outputsZipUrl(conversationId: string): string {
  return `/api/conversations/${conversationId}/files.zip`
}

function filenameFromDisposition(header: string | null, fallback: string): string {
  if (!header) return fallback
  const star = /filename\*=UTF-8''([^;]+)/i.exec(header)
  if (star?.[1]) {
    try {
      return decodeURIComponent(star[1])
    } catch {
      /* 解码失败时回退到普通 filename */
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(header)
  return plain?.[1] ?? fallback
}

/** 带登录态和 401 处理的下载：先取 blob 再触发浏览器保存，过期时会跳回登录页而不是打开一页 JSON。 */
export async function downloadUrl(url: string, fallbackName = 'download'): Promise<void> {
  const res = await fetchResource(url)
  const blob = await res.blob()
  const name = filenameFromDisposition(res.headers.get('Content-Disposition'), fallbackName)
  const objectUrl = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = objectUrl
  anchor.download = name
  anchor.rel = 'noopener'
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
}

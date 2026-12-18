import { useCallback, useEffect, useMemo, useState } from 'react'
import type { Conversation } from '@/api/types'

function readUrlId(): string | null {
  return new URLSearchParams(window.location.search).get('c')
}

function buildUrl(id: string | null): string {
  const url = new URL(window.location.href)
  if (id) url.searchParams.set('c', id)
  else url.searchParams.delete('c')
  return url.toString()
}

function writeUrlId(id: string | null, mode: 'replace' | 'push' = 'replace') {
  const href = buildUrl(id)
  if (href === window.location.href) return
  if (mode === 'push') window.history.pushState(null, '', href)
  else window.history.replaceState(null, '', href)
}

/**
 * 当前会话 ID：与 URL 的 ?c= 保持同步。
 * 用户主动切换会话时 pushState，浏览器的前进/后退可以在会话之间切换；
 * URL 里的 ID 不存在（被删除或手输错误）时回落到列表第一个会话。
 */
export function useActiveConversation(conversations: Conversation[]) {
  const [requestedId, setRequestedId] = useState<string | null>(() => readUrlId())

  const activeId = useMemo(() => {
    if (conversations.length === 0) return null
    if (requestedId && conversations.some((c) => c.id === requestedId)) return requestedId
    return conversations[0].id
  }, [conversations, requestedId])

  useEffect(() => {
    writeUrlId(activeId)
  }, [activeId])

  useEffect(() => {
    const onPopState = () => setRequestedId(readUrlId())
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [])

  const setActiveId = useCallback((id: string | null) => {
    setRequestedId(id)
    writeUrlId(id, 'push')
  }, [])

  return { activeId, setActiveId }
}

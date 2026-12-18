import { useQuery } from '@tanstack/react-query'
import type { UIMessage } from 'ai'
import { conversationsApi } from '@/api/conversations'
import { queryKeys } from './keys'

/**
 * 会话消息只在进入会话时读取一次，之后由 useChat 的流式状态接管。
 * gcTime 设为 0：离开会话即丢弃缓存，切回来时重新拉取，避免把旧的初始消息喂给 useChat。
 */
export function useConversationMessages(id: string | null) {
  return useQuery({
    queryKey: queryKeys.messages(id ?? 'none'),
    queryFn: async () => (await conversationsApi.messages(id as string)) as UIMessage[],
    enabled: Boolean(id),
    staleTime: 0,
    gcTime: 0,
  })
}

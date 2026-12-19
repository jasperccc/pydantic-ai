import { useQuery } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import { queryKeys } from './keys'

/** 会话的运行历史与检查点：在跑时随运行状态一起刷新。 */
export function useConversationRuns(conversationId: string) {
  return useQuery({
    queryKey: queryKeys.runs(conversationId),
    queryFn: () => conversationsApi.runs(conversationId),
    enabled: !!conversationId,
    staleTime: 5_000,
  })
}

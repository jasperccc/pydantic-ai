import { useQuery } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import { queryKeys } from './keys'

/**
 * 会话当前运行状态：在跑/排队时每 1.5 秒轮询一次（含排队位次与进度计数），
 * 结束后停止轮询；重新打开页面时靠它发现后台还在跑的任务并恢复界面。
 */
export function useRunState(conversationId: string) {
  return useQuery({
    queryKey: queryKeys.runState(conversationId),
    queryFn: () => conversationsApi.runState(conversationId),
    enabled: !!conversationId,
    refetchInterval: (query) => (query.state.data?.active ? 1500 : false),
    refetchOnWindowFocus: true,
    staleTime: 0,
  })
}

import { useCallback, useEffect, useMemo, useRef } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useChat } from '@ai-sdk/react'
import type { UIMessage } from 'ai'
import { queryKeys } from '@/queries/keys'
import { dropChat, getOrCreateChat } from './chatStore'

/**
 * 单个会话的流式对话状态。消息列表由 useChat 持有，不放进 Query 缓存；
 * Chat 实例存在模块级 chatStore 里，切走会话不会中断正在进行的生成。
 */
export function useChatSession(conversationId: string, initialMessages: UIMessage[]) {
  const queryClient = useQueryClient()

  const chat = useMemo(
    () => getOrCreateChat(conversationId, initialMessages, queryClient),
    [conversationId, initialMessages, queryClient],
  )

  const result = useChat<UIMessage>({ chat, experimental_throttle: 50 })
  const busy = result.status === 'submitted' || result.status === 'streaming'

  // 本地流开始/结束时都让运行状态重新查一次，这样长任务进度条和后台恢复能及时接上
  const prevBusy = useRef(false)
  useEffect(() => {
    if (busy !== prevBusy.current) {
      prevBusy.current = busy
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversationId) })
    }
  }, [busy, conversationId, queryClient])

  /** 丢掉本地对话状态并重新拉取服务端消息（审批失效、后台任务结束等场景用）。 */
  const reload = useCallback(async () => {
    dropChat(conversationId)
    await queryClient.invalidateQueries({ queryKey: queryKeys.messages(conversationId) })
  }, [conversationId, queryClient])

  return { ...result, busy, reload }
}

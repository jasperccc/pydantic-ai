import { useMemo } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { useChat } from '@ai-sdk/react'
import { DefaultChatTransport, lastAssistantMessageIsCompleteWithApprovalResponses, type UIMessage } from 'ai'
import { chatFetch } from '@/api/client'
import { chatUrl } from '@/api/conversations'
import { queryKeys } from '@/queries/keys'

/**
 * 单个会话的流式对话状态。消息列表由 useChat 持有，不放进 Query 缓存；
 * 一轮结束后只刷新会话列表、会话详情和文件列表。
 */
export function useChatSession(conversationId: string, initialMessages: UIMessage[]) {
  const queryClient = useQueryClient()

  const transport = useMemo(
    () => new DefaultChatTransport({ api: chatUrl(conversationId), fetch: chatFetch }),
    [conversationId],
  )

  const chat = useChat<UIMessage>({
    id: conversationId,
    messages: initialMessages,
    transport,
    experimental_throttle: 50,
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithApprovalResponses,
    onFinish: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversation(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.files(conversationId) })
    },
  })

  const busy = chat.status === 'submitted' || chat.status === 'streaming'

  return { ...chat, busy }
}

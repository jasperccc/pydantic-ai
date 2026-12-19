import type { QueryClient } from '@tanstack/react-query'
import { Chat } from '@ai-sdk/react'
import {
  DefaultChatTransport,
  lastAssistantMessageIsCompleteWithApprovalResponses,
  type UIMessage,
} from 'ai'
import { chatFetch } from '@/api/client'
import { chatUrl, streamUrl } from '@/api/conversations'
import { queryKeys } from '@/queries/keys'
import { registerChatStopper, unregisterChatStopper } from './chatRegistry'

/**
 * 每个会话一份对话状态，放在模块级 Map 里而不是组件内：
 * 切换会话时 ChatView 会卸载，如果状态跟着组件销毁，useChat 的清理会 abort 掉正在进行的流，
 * 服务端会把这当成“停止生成”取消 run。存在这里后切走只是退订，流继续消费，回来还能接着看。
 */
const chats = new Map<string, Chat<UIMessage>>()

export function hasChat(conversationId: string): boolean {
  return chats.has(conversationId)
}

export function getOrCreateChat(
  conversationId: string,
  initialMessages: UIMessage[],
  queryClient: QueryClient,
): Chat<UIMessage> {
  const existing = chats.get(conversationId)
  if (existing) return existing
  const chat = new Chat<UIMessage>({
    id: conversationId,
    messages: initialMessages,
    transport: new DefaultChatTransport({
      api: chatUrl(conversationId),
      fetch: chatFetch,
      // 重连到后台仍在跑的 run：GET /api/conversations/{id}/stream 会从头重放事件并继续跟随
      prepareReconnectToStreamRequest: ({ id }) => ({ api: streamUrl(id) }),
    }),
    sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithApprovalResponses,
    onFinish: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversation(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.files(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.approvals(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runs(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.notifications })
    },
  })
  chats.set(conversationId, chat)
  registerChatStopper(conversationId, () => {
    void chat.stop()
  })
  return chat
}

/** 丢弃某个会话的对话状态（删除会话、刷新会话时用）；会中止仍在进行的流。 */
export function dropChat(conversationId: string) {
  const chat = chats.get(conversationId)
  if (!chat) return
  chats.delete(conversationId)
  unregisterChatStopper(conversationId)
  void chat.stop()
}

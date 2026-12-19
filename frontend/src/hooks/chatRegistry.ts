import type { Chat } from '@ai-sdk/react'
import type { UIMessage } from 'ai'

// 仅导入类型，登录入口可以清理所有会话，无需提前加载 AI SDK。
export const chats = new Map<string, Chat<UIMessage>>()

/** 登录态变化时先移除旧实例，再停止仍在消费的会话流。 */
export function dropAllChats() {
  const previous = [...chats.values()]
  chats.clear()
  for (const chat of previous) void chat.stop()
}

type ChatStopper = () => void

const chatStoppers = new Map<string, ChatStopper>()

export function registerChatStopper(conversationId: string, stop: ChatStopper) {
  chatStoppers.set(conversationId, stop)
}

export function unregisterChatStopper(conversationId: string) {
  chatStoppers.delete(conversationId)
}

/** 退出登录或切换账号时，同步停止所有仍在后台消费的会话流。 */
export function stopAllChats() {
  for (const stop of chatStoppers.values()) stop()
  chatStoppers.clear()
}

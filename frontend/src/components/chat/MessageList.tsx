import type { UIMessage } from 'ai'
import { ErrorBanner } from '@/components/ui/ErrorBanner'
import { MessageItem } from './MessageItem'

export function MessageList({
  messages,
  busy,
  error,
  onRetry,
  onApproval,
}: {
  messages: UIMessage[]
  busy: boolean
  error: Error | undefined
  onRetry: () => void
  onApproval: (id: string, approved: boolean) => void
}) {
  const lastIndex = messages.length - 1

  return (
    <>
      {messages.map((m, i) => (
        <MessageItem
          key={m.id}
          message={m}
          isLast={i === lastIndex}
          busy={busy}
          onApproval={onApproval}
        />
      ))}
      {error && <ErrorBanner message={error.message || '连接断开，请重试'} onRetry={onRetry} />}
    </>
  )
}

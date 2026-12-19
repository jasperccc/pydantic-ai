import type { UIMessage } from 'ai'
import type { PendingApproval } from '@/api/types'
import { ErrorBanner } from '@/components/ui/ErrorBanner'
import type { ApprovalDecision } from './ApprovalCard'
import { MessageItem } from './MessageItem'

export function MessageList({
  messages,
  busy,
  error,
  onRetry,
  onRegenerate,
  onFeedback,
  onApproval,
  approvalMeta,
  approvalMetaStatus,
  onReloadConversation,
}: {
  messages: UIMessage[]
  busy: boolean
  error: Error | undefined
  onRetry: () => void
  onRegenerate: (messageId: string) => void
  onFeedback?: (messageId: string, rating: 1 | -1) => void
  onApproval: (id: string, decision: ApprovalDecision) => Promise<void> | void
  approvalMeta?: Map<string, PendingApproval>
  approvalMetaStatus?: 'loading' | 'ready' | 'error'
  onReloadConversation?: () => void
}) {
  const lastIndex = messages.length - 1
  const lastWaitingApproval = ((messages[lastIndex]?.parts ?? []) as { state?: string }[]).some(
    (p) => p.state === 'approval-requested',
  )

  return (
    <>
      {messages.map((m, i) => (
        <MessageItem
          key={m.id}
          message={m}
          isLast={i === lastIndex}
          busy={busy}
          onApproval={onApproval}
          onRegenerate={
            i === lastIndex && m.role === 'assistant' && !busy && !lastWaitingApproval
              ? () => onRegenerate(m.id)
              : undefined
          }
          onFeedback={onFeedback ? (rating) => onFeedback(m.id, rating) : undefined}
          approvalMeta={approvalMeta}
          approvalMetaStatus={approvalMetaStatus}
          onReloadConversation={onReloadConversation}
        />
      ))}
      {error && <ErrorBanner message={error.message || '连接断开，请重试'} onRetry={onRetry} />}
    </>
  )
}

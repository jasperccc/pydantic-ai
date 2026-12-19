import { useState } from 'react'
import type { UIMessage } from 'ai'
import { RotateCcw, ThumbsDown, ThumbsUp } from 'lucide-react'
import type { PendingApproval } from '@/api/types'
import { getToolName, isToolPart, type AnyPart } from '@/lib/parts'
import type { ApprovalDecision } from './ApprovalCard'
import { Markdown } from './Markdown'
import { ReasoningBlock } from './ReasoningBlock'
import { ToolTimeline } from './ToolTimeline'

type Segment = { kind: 'tools'; parts: AnyPart[] } | { kind: 'part'; part: AnyPart }

export function MessageItem({
  message,
  isLast,
  busy,
  onApproval,
  onRegenerate,
  onFeedback,
  approvalMeta,
  approvalMetaStatus,
  onReloadConversation,
}: {
  message: UIMessage
  isLast: boolean
  busy: boolean
  onApproval: (id: string, decision: ApprovalDecision) => Promise<void> | void
  onRegenerate?: () => void
  onFeedback?: (rating: 1 | -1) => void
  approvalMeta?: Map<string, PendingApproval>
  approvalMetaStatus?: 'loading' | 'ready' | 'error'
  onReloadConversation?: () => void
}) {
  const [rating, setRating] = useState<1 | -1 | null>(null)
  const parts = (message.parts ?? []) as unknown as AnyPart[]

  if (message.role === 'user') {
    const text = parts
      .filter((p) => p.type === 'text')
      .map((p) => String(p.text ?? ''))
      .join('\n')
    if (!text.trim()) return null
    return (
      <div className="animate-fade-up mb-4 flex justify-end sm:mb-5">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl border border-border bg-surface-2 px-3.5 py-2.5 text-[14.5px] leading-relaxed text-text sm:max-w-[78%] sm:text-[14px]">
          {text}
        </div>
      </div>
    )
  }

  if (message.role !== 'assistant') return null

  const segments: Segment[] = []
  for (const part of parts) {
    if (isToolPart(part)) {
      // AskUser 的选择题用独立卡片展示，时间线里不再重复显示原始工具调用
      if (getToolName(part) === 'ask_user_question') continue
      const last = segments[segments.length - 1]
      if (last && last.kind === 'tools') last.parts.push(part)
      else segments.push({ kind: 'tools', parts: [part] })
    } else if (part.type === 'text') {
      if (!String(part.text ?? '').trim()) continue
      segments.push({ kind: 'part', part })
    } else if (part.type === 'reasoning') {
      if (!String(part.text ?? '').trim()) continue
      segments.push({ kind: 'part', part })
    }
  }

  if (segments.length === 0 && !(isLast && busy)) return null

  return (
    <div className="animate-fade-up mb-6 min-w-0 sm:mb-8">
      {segments.map((seg, i) => {
        if (seg.kind === 'tools') {
          return (
            <ToolTimeline
              key={i}
              parts={seg.parts}
              onApproval={onApproval}
              approvalMeta={approvalMeta}
              approvalMetaStatus={approvalMetaStatus}
              onReloadConversation={onReloadConversation}
            />
          )
        }
        const part = seg.part
        if (part.type === 'reasoning') {
          return (
            <ReasoningBlock key={i} text={String(part.text ?? '')} streaming={part.state === 'streaming'} />
          )
        }
        return (
          <div key={i} className="mb-1">
            <Markdown streaming={part.state === 'streaming'}>{String(part.text ?? '')}</Markdown>
          </div>
        )
      })}
      {isLast && busy && segments.length === 0 && (
        <div className="w-fit animate-shimmer text-[13px]" role="status">
          正在思考…
        </div>
      )}
      {!busy && (onRegenerate || onFeedback) && (
        <div className="mt-1.5 flex items-center gap-0.5">
          {onRegenerate && (
            <button
              type="button"
              onClick={onRegenerate}
              className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-2 text-[12px] text-text-3 transition-colors duration-150 hover:bg-surface-2 hover:text-text-2 sm:px-2 sm:py-1"
            >
              <RotateCcw size={12} />
              重新生成
            </button>
          )}
          {onFeedback && (
            <>
              <button
                type="button"
                aria-label="有帮助"
                aria-pressed={rating === 1}
                onClick={() => {
                  setRating(1)
                  onFeedback(1)
                }}
                className={`inline-flex items-center rounded-md p-2.5 transition-colors duration-150 hover:bg-surface-2 sm:p-1.5 ${
                  rating === 1 ? 'text-accent' : 'text-text-3 hover:text-text-2'
                }`}
              >
                <ThumbsUp size={12} />
              </button>
              <button
                type="button"
                aria-label="没帮助"
                aria-pressed={rating === -1}
                onClick={() => {
                  setRating(-1)
                  onFeedback(-1)
                }}
                className={`inline-flex items-center rounded-md p-2.5 transition-colors duration-150 hover:bg-surface-2 sm:p-1.5 ${
                  rating === -1 ? 'text-danger' : 'text-text-3 hover:text-text-2'
                }`}
              >
                <ThumbsDown size={12} />
              </button>
            </>
          )}
        </div>
      )}
    </div>
  )
}

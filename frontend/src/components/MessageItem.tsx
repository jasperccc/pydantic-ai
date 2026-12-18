import type { UIMessage } from 'ai'
import { isToolPart } from '../lib/parts'
import { Markdown } from './Markdown'
import { ReasoningBlock } from './ReasoningBlock'
import { ToolTimeline } from './ToolTimeline'

type AnyPart = Record<string, any>
type Segment = { kind: 'tools'; parts: AnyPart[] } | { kind: 'part'; part: AnyPart }

export function MessageItem({
  message,
  isLast,
  busy,
  onApproval,
}: {
  message: UIMessage
  isLast: boolean
  busy: boolean
  onApproval: (id: string, approved: boolean) => void
}) {
  const parts = (message.parts ?? []) as unknown as AnyPart[]

  if (message.role === 'user') {
    const text = parts
      .filter((p) => p.type === 'text')
      .map((p) => String(p.text ?? ''))
      .join('\n')
    if (!text.trim()) return null
    return (
      <div className="animate-fade-up mb-5 flex justify-end">
        <div className="max-w-[78%] whitespace-pre-wrap break-words rounded-xl bg-surface-2 px-3.5 py-2.5 text-[14px] leading-relaxed text-text">
          {text}
        </div>
      </div>
    )
  }

  if (message.role !== 'assistant') return null

  const segments: Segment[] = []
  for (const part of parts) {
    if (isToolPart(part)) {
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
    <div className="animate-fade-up mb-7">
      {segments.map((seg, i) => {
        if (seg.kind === 'tools') {
          return <ToolTimeline key={i} parts={seg.parts} onApproval={onApproval} />
        }
        const part = seg.part
        if (part.type === 'reasoning') {
          return (
            <ReasoningBlock
              key={i}
              text={String(part.text ?? '')}
              streaming={part.state === 'streaming'}
            />
          )
        }
        return (
          <div key={i} className="mb-1">
            <Markdown streaming={part.state === 'streaming'}>{String(part.text ?? '')}</Markdown>
          </div>
        )
      })}
      {isLast && busy && segments.length === 0 && (
        <div className="w-fit animate-shimmer text-[13px]">正在思考…</div>
      )}
    </div>
  )
}

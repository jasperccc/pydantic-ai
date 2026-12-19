import { useState } from 'react'
import { Ban, Check, ChevronRight, CircleAlert, Loader2, ShieldAlert, X } from 'lucide-react'
import type { PendingApproval } from '@/api/types'
import { cn } from '@/lib/utils'
import { getToolName, summarizeTool, type AnyPart } from '@/lib/parts'
import { ApprovalCard, type ApprovalDecision } from './ApprovalCard'
import { ToolBody } from './toolRenderers'

type OnApproval = (id: string, decision: ApprovalDecision) => Promise<void> | void

function StatusIcon({ state, approved }: { state: string; approved?: boolean }) {
  if (state === 'input-streaming' || state === 'input-available') {
    return <Loader2 size={14} className="animate-spin text-text-3" />
  }
  if (state === 'approval-requested') return <ShieldAlert size={14} className="text-warning" />
  if (state === 'approval-responded') {
    return approved ? <Check size={14} className="text-text-2" /> : <X size={14} className="text-danger" />
  }
  if (state === 'output-available') return <Check size={14} className="text-success" />
  if (state === 'output-error') return <CircleAlert size={14} className="text-danger" />
  if (state === 'output-denied') return <Ban size={14} className="text-danger" />
  return <span className="h-1.5 w-1.5 rounded-full bg-text-3" />
}

function ToolItem({
  part,
  onApproval,
  approvalMeta,
  approvalMetaStatus,
  onReloadConversation,
}: {
  part: AnyPart
  onApproval: OnApproval
  approvalMeta?: Map<string, PendingApproval>
  approvalMetaStatus?: 'loading' | 'ready' | 'error'
  onReloadConversation?: () => void
}) {
  const [open, setOpen] = useState(false)
  const name = getToolName(part)
  const state = String(part.state || '')
  const approval = part.approval as { id: string; approved?: boolean } | undefined
  const needsApproval = state === 'approval-requested' && !!approval?.id
  const summary = summarizeTool(name, part.input)
  const meta = approvalMeta?.get(String(part.toolCallId ?? approval?.id ?? ''))

  return (
    <div className="relative pl-6">
      <span className="absolute left-0 top-[6px] flex h-[15px] w-[15px] items-center justify-center rounded-full bg-bg">
        <StatusIcon state={state} approved={approval?.approved} />
      </span>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="-ml-1.5 flex h-8 w-full items-center gap-2 rounded-md px-1.5 text-left transition-[background-color,color] duration-150 hover:bg-surface focus-visible:bg-surface"
      >
        <span className="shrink-0 font-mono text-[12px] text-text-2">{name}</span>
        <span className="min-w-0 flex-1 truncate text-[13px] text-text">
          {summary || (state === 'input-streaming' ? '准备参数…' : '')}
        </span>
        <ChevronRight
          size={13}
          className={cn('shrink-0 text-text-3 transition-transform duration-150', open && 'rotate-90')}
        />
      </button>

      {needsApproval && (
        <ApprovalCard
          toolName={name}
          input={part.input}
          approvalId={approval!.id}
          meta={meta}
          metaStatus={approvalMetaStatus}
          onReload={onReloadConversation}
          onRespond={onApproval}
        />
      )}
      {state === 'approval-responded' && (
        <div className="my-1 text-[12.5px] text-text-2">{approval?.approved ? '已批准，等待执行…' : '已拒绝执行'}</div>
      )}
      {state === 'output-denied' && <div className="my-1 text-[12.5px] text-danger">已拒绝执行</div>}
      {open && !needsApproval && <ToolBody tool={part} />}
    </div>
  )
}

export function ToolTimeline({
  parts,
  onApproval,
  approvalMeta,
  approvalMetaStatus,
  onReloadConversation,
}: {
  parts: AnyPart[]
  onApproval: OnApproval
  approvalMeta?: Map<string, PendingApproval>
  approvalMetaStatus?: 'loading' | 'ready' | 'error'
  onReloadConversation?: () => void
}) {
  return (
    <section className="my-3 rounded-lg border border-border bg-surface/45 px-2 py-2" aria-label="执行步骤">
      <div className="mb-1 flex items-center gap-2 px-1.5 text-[11px] font-medium text-text-3">
        <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
        执行步骤
      </div>
      <div className="relative">
      {parts.length > 1 && <span className="absolute bottom-3 left-[7px] top-3 w-px bg-border" aria-hidden />}
      <div className="flex flex-col gap-0.5">
        {parts.map((part, i) => (
          <ToolItem
            key={`${part.toolCallId ?? 'tool'}-${i}`}
            part={part}
            onApproval={onApproval}
            approvalMeta={approvalMeta}
            approvalMetaStatus={approvalMetaStatus}
            onReloadConversation={onReloadConversation}
          />
        ))}
      </div>
      </div>
    </section>
  )
}

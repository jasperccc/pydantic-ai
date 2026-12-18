import { useState } from 'react'
import { Ban, Check, ChevronRight, CircleAlert, Loader2, ShieldAlert, X } from 'lucide-react'
import { cn } from '../lib/utils'
import { getToolName, summarizeTool, type AnyPart } from '../lib/parts'
import { ApprovalCard } from './ApprovalCard'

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

function DiffView({ input }: { input: AnyPart }) {
  const pairs: Array<{ oldText: string; newText: string }> = Array.isArray(input?.replacements)
    ? input.replacements.map((r: AnyPart) => ({
        oldText: String(r.old_text ?? r.oldText ?? ''),
        newText: String(r.new_text ?? r.newText ?? ''),
      }))
    : [{ oldText: String(input?.old_text ?? input?.oldText ?? ''), newText: String(input?.new_text ?? input?.newText ?? '') }]

  return (
    <div className="space-y-2">
      {input?.path && <div className="text-text-2">{String(input.path)}</div>}
      {pairs.map((pair, i) => (
        <div key={i} className="overflow-hidden rounded-md border border-border">
          {pair.oldText.split('\n').map((line, j) => (
            <div
              key={`o-${j}`}
              className="whitespace-pre-wrap break-words px-2 py-0.5 text-danger"
              style={{ background: 'color-mix(in srgb, var(--danger) 9%, transparent)' }}
            >
              <span className="mr-1.5 select-none opacity-70">-</span>
              {line}
            </div>
          ))}
          {pair.newText.split('\n').map((line, j) => (
            <div
              key={`n-${j}`}
              className="whitespace-pre-wrap break-words px-2 py-0.5 text-success"
              style={{ background: 'color-mix(in srgb, var(--success) 9%, transparent)' }}
            >
              <span className="mr-1.5 select-none opacity-70">+</span>
              {line}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

function stringify(value: unknown): string {
  if (value === undefined || value === null) return ''
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

function ToolBody({ tool }: { tool: AnyPart }) {
  const name = getToolName(tool)
  const input = tool.input as AnyPart | undefined
  const state = tool.state as string
  const errorText = tool.errorText as string | undefined

  if (state === 'input-streaming') {
    return (
      <div className="mb-2 mt-1 rounded-lg border border-border bg-code-bg px-3 py-2.5 font-mono text-[12px] text-text-3">
        正在生成参数…
      </div>
    )
  }

  let content: React.ReactNode
  if (name === 'shell') {
    content = (
      <>
        <div className="text-text-2">$ {String(input?.command ?? '')}</div>
        {tool.output !== undefined && (
          <div className="mt-2 whitespace-pre-wrap break-words">{stringify(tool.output).slice(0, 16000)}</div>
        )}
        {state === 'input-available' && <div className="mt-2 text-text-3">执行中…</div>}
      </>
    )
  } else if (name === 'edit_file') {
    content = <DiffView input={input ?? {}} />
  } else if (name === 'write_file') {
    content = (
      <>
        <div className="text-text-2">{String(input?.path ?? '')}</div>
        {typeof input?.content === 'string' && (
          <div className="mt-2 whitespace-pre-wrap break-words">{input.content.slice(0, 8000)}</div>
        )}
      </>
    )
  } else if (tool.output !== undefined) {
    content = <div className="whitespace-pre-wrap break-words">{stringify(tool.output).slice(0, 16000)}</div>
  } else {
    content = <div className="text-text-3">{state === 'input-available' ? '执行中…' : '暂无输出'}</div>
  }

  return (
    <div className="mb-2 mt-1 max-h-72 overflow-auto rounded-lg border border-border bg-code-bg px-3 py-2.5 font-mono text-[12px] leading-relaxed text-text">
      {content}
      {errorText && <div className="mt-1.5 text-danger">{errorText}</div>}
    </div>
  )
}

function ToolItem({ part, onApproval }: { part: AnyPart; onApproval: (id: string, approved: boolean) => void }) {
  const [open, setOpen] = useState(false)
  const name = getToolName(part)
  const state = String(part.state || '')
  const approval = part.approval as { id: string; approved?: boolean } | undefined
  const needsApproval = state === 'approval-requested' && !!approval?.id
  const summary = summarizeTool(name, part.input)

  return (
    <div className="relative pl-6">
      <span className="absolute left-0 top-[6px] flex h-[15px] w-[15px] items-center justify-center rounded-full bg-bg">
        <StatusIcon state={state} approved={approval?.approved} />
      </span>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="-ml-1.5 flex h-7 w-full items-center gap-2 rounded-md px-1.5 text-left transition-colors duration-150 hover:bg-surface"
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
        <ApprovalCard toolName={name} input={part.input} approvalId={approval!.id} onRespond={onApproval} />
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
}: {
  parts: AnyPart[]
  onApproval: (id: string, approved: boolean) => void
}) {
  return (
    <div className="relative my-2">
      {parts.length > 1 && <span className="absolute bottom-3 left-[7px] top-3 w-px bg-border" aria-hidden />}
      <div className="flex flex-col gap-0.5">
        {parts.map((part, i) => (
          <ToolItem key={`${part.toolCallId ?? 'tool'}-${i}`} part={part} onApproval={onApproval} />
        ))}
      </div>
    </div>
  )
}

import { useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import { Button } from '@/components/ui/Button'

export function ApprovalCard({
  toolName,
  input,
  approvalId,
  onRespond,
}: {
  toolName: string
  input: unknown
  approvalId: string
  onRespond: (id: string, approved: boolean) => void
}) {
  const [pending, setPending] = useState<boolean | null>(null)

  const command =
    toolName === 'shell' && input && typeof input === 'object' && 'command' in input
      ? String((input as Record<string, unknown>).command)
      : JSON.stringify(input, null, 2)

  const respond = (approved: boolean) => {
    if (pending !== null) return
    setPending(approved)
    onRespond(approvalId, approved)
  }

  return (
    <div className="my-2 rounded-xl border border-approval-border bg-approval-bg p-3.5">
      <div className="flex items-center gap-2">
        <ShieldAlert size={16} className="shrink-0 text-warning" />
        <span className="text-[13.5px] font-medium">需要你的确认</span>
        <span className="ml-auto font-mono text-[12px] text-text-2">{toolName}</span>
      </div>
      <p className="mt-1.5 text-[12.5px] text-text-2">Agent 想执行下面的操作，确认后才会继续：</p>
      <pre className="mt-2 max-h-56 overflow-y-auto whitespace-pre-wrap break-words rounded-lg border border-approval-border bg-bg/70 px-3 py-2 font-mono text-[12.5px] leading-relaxed text-text">
        {command}
      </pre>
      <div className="mt-3 flex items-center justify-end gap-2">
        <Button disabled={pending !== null} onClick={() => respond(false)}>
          拒绝
        </Button>
        <Button variant="primary" className="px-3.5" disabled={pending !== null} onClick={() => respond(true)}>
          批准
        </Button>
      </div>
    </div>
  )
}

import { useEffect, useRef, useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import type { PendingApproval } from '@/api/types'
import { Button } from '@/components/ui/Button'

export type ApprovalDecision = { approved: boolean; remember?: boolean; reason?: string }

export const APPROVAL_TIMEOUT_SECONDS = 10 * 60
export const APPROVAL_TIMEOUT_REASON =
  '审批超时（10 分钟无人响应），该操作未执行。请换用不需要审批的方案，或说明未完成项并收尾。'

function formatRemaining(seconds: number) {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

export function ApprovalCard({
  toolName,
  input,
  approvalId,
  meta,
  metaStatus = 'ready',
  onRespond,
  onReload,
}: {
  toolName: string
  input: unknown
  approvalId: string
  meta?: PendingApproval
  metaStatus?: 'loading' | 'ready' | 'error'
  onRespond: (id: string, decision: ApprovalDecision) => Promise<void> | void
  onReload?: () => void
}) {
  const [pending, setPending] = useState<'approve' | 'deny' | 'always' | 'timeout' | null>(null)
  const [remaining, setRemaining] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const respondedRef = useRef(false)

  const command =
    toolName === 'shell' && input && typeof input === 'object' && 'command' in input
      ? String((input as Record<string, unknown>).command)
      : JSON.stringify(input, null, 2)

  // 只有拿到服务端的过期时间才倒计时；不再用本地假定的 10 分钟兜底
  useEffect(() => {
    if (!meta?.expires_at) {
      setRemaining(null)
      return
    }
    const deadlineMs = new Date(meta.expires_at).getTime()
    const tick = () => setRemaining(Math.max(0, Math.ceil((deadlineMs - Date.now()) / 1000)))
    tick()
    const timer = window.setInterval(tick, 1000)
    return () => window.clearInterval(timer)
  }, [meta?.expires_at])

  // 待审批记录已经查过但没有这条：审批已超时或被作废
  const stale = metaStatus === 'ready' && !meta
  const unavailable = stale || metaStatus === 'error'

  const send = async (decision: ApprovalDecision, kind: 'approve' | 'deny' | 'always' | 'timeout') => {
    if (respondedRef.current || pending !== null || unavailable) return
    setError(null)
    respondedRef.current = true
    setPending(kind)
    try {
      await onRespond(approvalId, decision)
    } catch (e) {
      respondedRef.current = false
      setPending(null)
      setError(e instanceof Error ? e.message : '操作失败，请重试')
    }
  }

  // 倒计时归零：自动拒绝并把超时原因告诉模型（后端定时任务会兜底页面已关闭的情况）
  useEffect(() => {
    if (remaining !== 0 || respondedRef.current || unavailable) return
    void send({ approved: false, reason: APPROVAL_TIMEOUT_REASON }, 'timeout')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [remaining, unavailable])

  const disabled = pending !== null || unavailable

  return (
    <div className="my-2 rounded-xl border border-approval-border bg-approval-bg p-3 sm:p-3.5">
      <div className="flex items-center gap-2">
        <ShieldAlert size={16} className="shrink-0 text-warning" />
        <span className="text-[13.5px] font-medium">需要你的确认</span>
        <span className="ml-auto truncate font-mono text-[12px] text-text-2">{toolName}</span>
      </div>
      <p className="mt-1.5 text-[12.5px] text-text-2">Agent 想执行下面的操作，确认后才会继续：</p>
      <pre className="mt-2 max-h-44 overflow-auto whitespace-pre-wrap break-words rounded-lg border border-approval-border bg-bg/70 px-3 py-2 font-mono text-[12px] leading-relaxed text-text sm:max-h-56 sm:text-[12.5px]">
        {command}
      </pre>
      {meta?.reason && (
        <p className="mt-2 text-[12.5px] text-text-2">
          <span className="text-text-3">原因：</span>
          {meta.reason}
        </p>
      )}
      <p className="mt-1 text-[12px] text-text-3">影响范围：仅当前会话的沙箱工作区（/workspace）</p>

      {unavailable ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
          <span className="text-[12px] text-danger">
            {stale ? '这个审批已失效（已超时或已作废）' : '无法确认审批状态'}
          </span>
          {onReload && (
            <Button size="sm" onClick={onReload}>
              刷新会话
            </Button>
          )}
        </div>
      ) : (
        <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-end">
          {remaining !== null ? (
            <span className="text-[12px] tabular-nums text-text-3 sm:mr-auto">
              {remaining > 0 ? `剩余 ${formatRemaining(remaining)}，超时自动拒绝` : '已超时，自动拒绝'}
            </span>
          ) : metaStatus === 'loading' ? (
            <span className="text-[12px] text-text-3 sm:mr-auto">正在同步审批状态…</span>
          ) : null}
          <Button
            disabled={disabled}
            className="w-full sm:w-auto"
            onClick={() => void send({ approved: false }, 'deny')}
          >
            拒绝
          </Button>
          <Button
            disabled={disabled}
            className="w-full sm:w-auto"
            onClick={() => void send({ approved: true, remember: true }, 'always')}
          >
            本次会话内总是允许
          </Button>
          <Button
            variant="primary"
            className="w-full px-3.5 sm:w-auto"
            disabled={disabled}
            onClick={() => void send({ approved: true }, 'approve')}
          >
            {pending === 'approve' ? '批准中…' : '批准'}
          </Button>
        </div>
      )}
      {error && <p className="mt-2 text-[12.5px] text-danger">{error}</p>}
    </div>
  )
}

import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { GitBranch, History, Play, RotateCcw } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { conversationsApi } from '@/api/conversations'
import type { RunRecord, RunState } from '@/api/types'
import { cn } from '@/lib/utils'
import { formatCost, formatDuration, formatTokens } from '@/lib/format'
import { queryKeys } from '@/queries/keys'
import { useConversationRuns } from '@/queries/useConversationRuns'
import { IconButton } from '@/components/ui/IconButton'
import { Spinner } from '@/components/ui/Spinner'

const STATUS_LABEL: Record<string, string> = {
  queued: '排队中',
  running: '运行中',
  succeeded: '成功',
  failed: '失败',
  cancelled: '已取消',
}

const STATUS_CLASS: Record<string, string> = {
  queued: 'bg-surface-2 text-text-2',
  running: 'bg-accent-soft text-accent',
  succeeded: 'bg-surface-2 text-success',
  failed: 'bg-surface-2 text-danger',
  cancelled: 'bg-surface-2 text-text-3',
}

function formatTime(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return d.toLocaleString('zh-CN', {
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function runErrorText(run: RunRecord): string {
  if (run.error_code === 'sandbox_unavailable') return '沙箱容器不可用'
  if (run.error_code === 'server_restarted') return '服务重启导致中断'
  return run.error_message || (run.error_code ? `错误：${run.error_code}` : '')
}

/** 顶栏“运行历史”面板：查看每次运行的状态/用量/检查点，并从检查点继续或分叉。 */
export function RunHistoryPanel({
  conversationId,
  runState,
  onOpenConversation,
}: {
  conversationId: string
  runState?: RunState
  onOpenConversation: (conversationId: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const queryClient = useQueryClient()
  const { data: runs = [], isLoading } = useConversationRuns(conversationId)
  const active = !!runState?.active

  useEffect(() => {
    setOpen(false)
  }, [conversationId])

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false)
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  const handleResume = async (run: RunRecord) => {
    if (busyId || active) return
    setBusyId(run.id)
    try {
      await conversationsApi.resume(conversationId, run.id)
      toast.success('已从检查点继续执行')
      setOpen(false)
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversationId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runs(conversationId) })
    } catch (e) {
      toast.error(errorMessage(e, '从检查点继续失败'))
    } finally {
      setBusyId(null)
    }
  }

  const handleFork = async (run: RunRecord) => {
    if (busyId) return
    setBusyId(run.id)
    try {
      const created = await conversationsApi.fork(conversationId, run.id)
      toast.success('已从检查点分叉出新会话')
      setOpen(false)
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      onOpenConversation(created.id)
    } catch (e) {
      toast.error(errorMessage(e, '分叉失败'))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div ref={rootRef} className="relative">
      <IconButton
        label="运行历史"
        aria-expanded={open}
        active={open}
        onClick={() => setOpen((v) => !v)}
      >
        <History size={16} />
      </IconButton>

      {open && (
        <div className="fixed left-2 right-2 top-[calc(3.25rem+env(safe-area-inset-top))] z-40 overflow-hidden rounded-xl border border-border bg-bg shadow-[0_8px_30px_rgba(0,0,0,0.12)] sm:absolute sm:left-auto sm:right-0 sm:top-10 sm:w-[380px]">
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-[13px] font-medium text-text">运行历史</span>
            <span className="text-[12px] text-text-3">共 {runs.length} 次</span>
          </div>
          {isLoading ? (
            <div className="flex items-center justify-center gap-2 px-3 py-8 text-[12.5px] text-text-3">
              <Spinner size={13} />
              加载中…
            </div>
          ) : runs.length === 0 ? (
            <div className="px-3 py-8 text-center text-[12.5px] text-text-3">还没有运行记录</div>
          ) : (
            <ul className="max-h-[60dvh] divide-y divide-border overflow-y-auto sm:max-h-[420px]">
              {runs.map((run) => {
                const tokens = run.input_tokens + run.output_tokens
                const checkpoints = run.checkpoints.length
                const working = busyId === run.id
                return (
                  <li key={run.id} className="px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          'rounded-full px-2 py-0.5 text-[11px]',
                          STATUS_CLASS[run.status] ?? 'bg-surface-2 text-text-2',
                        )}
                      >
                        {STATUS_LABEL[run.status] ?? run.status}
                      </span>
                      <span className="text-[12px] text-text-2">{formatTime(run.created_at)}</span>
                      <span className="ml-auto truncate font-mono text-[11px] text-text-3">
                        {run.model.replace(/^deepseek:/, '')}
                      </span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[12px] text-text-3">
                      <span>{run.steps} 步</span>
                      {tokens > 0 && <span>{formatTokens(tokens)} tokens</span>}
                      {run.cost_usd > 0 && <span>{formatCost(run.cost_usd)}</span>}
                      {run.duration_ms != null && <span>{formatDuration(run.duration_ms)}</span>}
                      <span>{checkpoints} 个检查点</span>
                    </div>
                    {run.status === 'failed' && runErrorText(run) && (
                      <div className="mt-1 text-[12px] text-danger">{runErrorText(run)}</div>
                    )}
                    {checkpoints > 0 && (
                      <div className="mt-2 flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={working || active}
                          title={active ? '当前会话有任务在运行，稍后再继续' : undefined}
                          onClick={() => void handleResume(run)}
                          className="inline-flex items-center gap-1 rounded-md border border-border bg-bg px-2.5 py-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-40 sm:py-1"
                        >
                          {working ? <Spinner size={11} /> : run.status === 'failed' ? <RotateCcw size={12} /> : <Play size={12} />}
                          从检查点继续
                        </button>
                        <button
                          type="button"
                          disabled={working}
                          onClick={() => void handleFork(run)}
                          className="inline-flex items-center gap-1 rounded-md border border-border bg-bg px-2.5 py-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-40 sm:py-1"
                        >
                          <GitBranch size={12} />
                          分叉为新会话
                        </button>
                      </div>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

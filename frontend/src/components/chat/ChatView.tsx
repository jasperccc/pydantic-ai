import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { UIMessage } from 'ai'
import { useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { ArrowDown, Play, RotateCcw, Upload } from 'lucide-react'
import { approvalsApi } from '@/api/approvals'
import { ApiError, errorMessage } from '@/api/client'
import { conversationsApi } from '@/api/conversations'
import type { Conversation, FileItem, RunState, TaskTemplate } from '@/api/types'
import { queryKeys } from '@/queries/keys'
import { useConfig } from '@/queries/useConfig'
import { usePendingApprovals } from '@/queries/useApprovals'
import { useConversationRuns } from '@/queries/useConversationRuns'
import { useSubmitFeedback } from '@/queries/usePhase4'
import { useAutoScroll } from '@/hooks/useAutoScroll'
import { useChatSession } from '@/hooks/useChatSession'
import { Spinner } from '@/components/ui/Spinner'
import type { ApprovalDecision } from './ApprovalCard'
import { MessageList } from './MessageList'
import { Deliverables } from './Deliverables'
import { EmptyState } from './EmptyState'
import { Composer } from './Composer'
import { AskUserCard } from './AskUserCard'

function userTextOf(message?: UIMessage): string {
  if (!message || message.role !== 'user') return ''
  return ((message.parts ?? []) as { type?: string; text?: string }[])
    .filter((p) => p.type === 'text')
    .map((p) => String(p.text ?? ''))
    .join('\n')
    .trim()
}

function hasLeftElement(event: React.DragEvent<HTMLElement>): boolean {
  const next = event.relatedTarget as Node | null
  return !next || !event.currentTarget.contains(next)
}

function runStatusText(run: RunState): string {
  if (run.status === 'queued') {
    const position = run.queue_position
    return position && position > 0
      ? `排队中 · 前面还有 ${position} 个任务`
      : '排队中 · 等待空闲名额'
  }
  const bits: string[] = ['任务运行中']
  if (run.text_chars > 0) bits.push(`已输出 ${run.text_chars} 字`)
  if (run.tool_calls > 0) bits.push(`工具调用 ${run.tool_calls} 次`)
  return bits.join(' · ')
}

function runErrorText(run: RunState): string {
  if (run.error_code === 'server_restarted') return '服务重启导致上次运行中断，可以重新发送上一条消息重试。'
  return run.error_message || '上次运行失败了，可以重新发送上一条消息重试。'
}

export function ChatView({
  conversation,
  files,
  initialMessages,
  models,
  model,
  modelUpdating,
  runState,
  onChangeModel,
  uploading,
  onUpload,
  onRemoveFile,
  onOpenFile,
}: {
  conversation: Conversation
  files: FileItem[]
  initialMessages: UIMessage[]
  models: string[]
  model: string
  modelUpdating: boolean
  runState?: RunState
  onChangeModel: (model: string) => void
  uploading: boolean
  onUpload: (file: File) => void
  onRemoveFile: (file: FileItem) => void
  onOpenFile: (fileId: string) => void
}) {
  const [input, setInput] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const [resuming, setResuming] = useState(false)
  const queryClient = useQueryClient()
  const { data: config = null } = useConfig()
  const { data: runs = [] } = useConversationRuns(conversation.id)
  const feedback = useSubmitFeedback(conversation.id)
  const {
    messages,
    setMessages,
    sendMessage,
    stop,
    error,
    clearError,
    regenerate,
    resumeStream,
    addToolApprovalResponse,
    busy: localBusy,
    reload,
  } = useChatSession(conversation.id, initialMessages)
  const { scrollRef, stick, setStick, onScroll, pinToBottom } = useAutoScroll(messages)

  const serverActive = !!runState?.active
  const busy = localBusy || serverActive

  const recoveryRef = useRef<{ runId: string | null; sawStreaming: boolean }>({
    runId: null,
    sawStreaming: false,
  })
  const prevActiveRef = useRef(false)

  // 本窗口前台流式输出过，就说明消息状态已经是完整的；否则（刷新/断线后恢复）结束后要重新拉取
  useEffect(() => {
    if (localBusy) recoveryRef.current.sawStreaming = true
  }, [localBusy])

  useEffect(() => {
    if (!runState) return
    const active = runState.active
    const wasActive = prevActiveRef.current
    prevActiveRef.current = active

    if (active) {
      if (localBusy || recoveryRef.current.runId === runState.run_id) return
      recoveryRef.current = { runId: runState.run_id, sawStreaming: false }
      const pending = runState.pending_user_text?.trim()
      if (pending) {
        const last = messages[messages.length - 1]
        const lastText = last?.role === 'user' ? userTextOf(last) : ''
        if (lastText !== pending) {
          setMessages((prev) => [
            ...prev,
            {
              id: `pending-${runState.run_id ?? 'run'}`,
              role: 'user',
              parts: [{ type: 'text', text: pending }],
            },
          ])
        }
      }
      setStick(true)
      void resumeStream()
      return
    }

    if (wasActive) {
      void queryClient.invalidateQueries({ queryKey: queryKeys.files(conversation.id) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversations })
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversation(conversation.id) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.notifications })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runs(conversation.id) })
      if (!recoveryRef.current.sawStreaming) void reload()
      recoveryRef.current = { runId: null, sawStreaming: false }
    }
  }, [
    runState,
    localBusy,
    messages,
    setMessages,
    resumeStream,
    reload,
    queryClient,
    conversation.id,
    setStick,
  ])

  const hasApprovalRequest = useMemo(
    () =>
      messages.some((m) =>
        ((m.parts ?? []) as { state?: string }[]).some((p) => p.state === 'approval-requested'),
      ),
    [messages],
  )
  const {
    data: pendingApprovals = [],
    isSuccess: approvalsLoaded,
    isError: approvalsError,
  } = usePendingApprovals(conversation.id, hasApprovalRequest)
  const approvalMeta = useMemo(
    () => new Map(pendingApprovals.map((a) => [a.tool_call_id, a])),
    [pendingApprovals],
  )
  const approvalMetaStatus: 'loading' | 'ready' | 'error' = approvalsError
    ? 'error'
    : approvalsLoaded
      ? 'ready'
      : 'loading'

  const submit = () => {
    const text = input.trim()
    if (!text || busy) return
    if (hasApprovalRequest) {
      toast.info('请先处理上方待确认的操作')
      return
    }
    setInput('')
    setStick(true)
    void sendMessage({ text })
  }

  const handleApproval = useCallback(
    async (id: string, decision: ApprovalDecision) => {
      if (decision.approved && decision.remember) {
        // 先让后端记住“本次会话内总是允许”，再提交批准
        try {
          await approvalsApi.remember(conversation.id, id)
        } catch (e) {
          if (e instanceof ApiError && e.code === 'approval_not_found') {
            throw new Error('这个审批已经失效（可能已超时或已作废），请刷新会话后重试。')
          }
          throw e
        }
      }
      await addToolApprovalResponse({ id, approved: decision.approved, reason: decision.reason })
    },
    [addToolApprovalResponse, conversation.id],
  )

  /**
   * 用原来的用户消息重新提交这一轮。
   * 走 submit-message + 原 messageId：服务端历史里有这条消息时会截断到它之前重跑（等价于重新生成），
   * 没有时（上一轮发送被 429/预算/网络错误拦下或 run 失败未落库）就当作新消息正常执行。
   * 直接用 regenerate() 的话，服务端会因为找不到这条已存的用户消息而报错。
   */
  const resendUserTurn = (userMessage?: UIMessage): boolean => {
    const text = userTextOf(userMessage)
    if (!userMessage || !text) return false
    void sendMessage({ text, messageId: userMessage.id })
    return true
  }

  const handleRetry = () => {
    clearError()
    setStick(true)
    const lastUser = [...messages].reverse().find((m) => m.role === 'user')
    if (resendUserTurn(lastUser)) return
    void regenerate()
  }

  const handleRegenerate = (messageId: string) => {
    clearError()
    setStick(true)
    const index = messages.findIndex((m) => m.id === messageId)
    const userMessage =
      index > 0
        ? [...messages.slice(0, index)].reverse().find((m) => m.role === 'user')
        : undefined
    if (resendUserTurn(userMessage)) return
    void regenerate({ messageId })
  }

  /** 真正取消服务端的 run（不只是断开本地连接）；已完成的部分消息后端会保留。 */
  const handleStop = async () => {
    setStick(true)
    try {
      const res = await conversationsApi.cancelRun(conversation.id)
      if (!res.cancelled) stop()
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversation.id) })
    } catch (e) {
      toast.error(errorMessage(e, '取消任务失败'))
      stop()
    }
  }

  const handleResume = async () => {
    if (resuming) return
    setResuming(true)
    try {
      await conversationsApi.resume(conversation.id, runState?.run_id ?? undefined)
      toast.success('已从检查点继续执行')
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversation.id) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runs(conversation.id) })
    } catch (e) {
      toast.error(errorMessage(e, '从检查点继续失败'))
    } finally {
      setResuming(false)
    }
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const dropped = Array.from(e.dataTransfer.files ?? [])
    for (const file of dropped) onUpload(file)
  }

  const outputs = files.filter((f) => f.kind === 'output')
  const inputs = files.filter((f) => f.kind === 'input')
  const failedRun = !serverActive && runState?.status === 'failed' ? runState : null
  const latestRun = runs.find((r) => r.id === runState?.run_id) ?? runs[0]
  const hasCheckpoint = !!latestRun?.checkpoints.length
  const sandboxFailed = failedRun?.error_code === 'sandbox_unavailable'

  return (
    <div
      className="relative flex h-full min-h-0 flex-col"
      onDragOver={(e) => {
        e.preventDefault()
        setDragOver(true)
      }}
      onDragLeave={(e) => {
        if (hasLeftElement(e)) setDragOver(false)
      }}
      onDrop={onDrop}
    >
      <div ref={scrollRef} onScroll={onScroll} className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
        {messages.length === 0 && !busy ? (
          <EmptyState
            onPick={(prompt: string, template?: TaskTemplate) => {
              setInput(prompt)
              window.requestAnimationFrame(() => document.getElementById('composer-input')?.focus())
              if (template?.needs_upload) {
                toast.info(
                  template.sample_file
                    ? `记得先上传 inputs/${template.sample_file}（或你自己的数据文件）`
                    : '记得先上传输入文件',
                )
              }
            }}
          />
        ) : (
          <div className="mx-auto w-full max-w-[760px] px-3 pb-4 pt-4 sm:px-6 sm:pt-8">
            <MessageList
              messages={messages}
              busy={busy}
              error={error}
              onRetry={handleRetry}
              onRegenerate={handleRegenerate}
              onFeedback={(messageId, rating) =>
                feedback.mutate(
                  { messageId, rating },
                  {
                    onSuccess: () =>
                      toast.success(rating === 1 ? '感谢反馈' : '已记录，我们会持续改进'),
                    onError: (e) => toast.error(errorMessage(e, '反馈提交失败')),
                  },
                )
              }
              onApproval={handleApproval}
              approvalMeta={approvalMeta}
              approvalMetaStatus={approvalMetaStatus}
              onReloadConversation={() => void reload()}
            />
            {failedRun && !error && (
              <div className="mb-5 flex flex-col gap-2 rounded-xl border border-border bg-surface px-3.5 py-2.5 text-[13px] text-text-2 sm:flex-row sm:flex-wrap sm:items-start sm:justify-between sm:gap-3">
                <span className="min-w-0 flex-1">{runErrorText(failedRun)}</span>
                <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                  {hasCheckpoint && (
                    <button
                      type="button"
                      disabled={resuming}
                      onClick={() => void handleResume()}
                      className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-50 sm:py-1"
                    >
                      <Play size={12} />
                      {resuming ? '继续中…' : '从检查点继续'}
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={handleRetry}
                    className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:py-1"
                  >
                    <RotateCcw size={12} />
                    {sandboxFailed ? '在新沙箱重试' : '重试'}
                  </button>
                </div>
              </div>
            )}
            {outputs.length > 0 && !busy && <Deliverables outputs={outputs} onOpenFile={onOpenFile} />}
          </div>
        )}
      </div>

      {serverActive && runState?.pending_question && (
        <AskUserCard conversationId={conversation.id} question={runState.pending_question} />
      )}

      {serverActive && runState && (
        <div className="mx-auto flex w-full max-w-[760px] items-center gap-2 px-3 pb-1.5 text-[12px] text-text-3 sm:px-6">
          <Spinner size={12} />
          <span>{runStatusText(runState)}</span>
          {!localBusy && <span>· 已重新连接后台任务</span>}
        </div>
      )}

      {!stick && messages.length > 0 && (
        <button
          type="button"
          onClick={pinToBottom}
          className="absolute bottom-[168px] left-1/2 z-10 flex h-9 -translate-x-1/2 items-center gap-1.5 rounded-full border border-border bg-bg px-3 text-[12px] text-text-2 shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:bottom-[132px] sm:h-8"
        >
          <ArrowDown size={13} />
          回到底部
        </button>
      )}

      <Composer
        value={input}
        onChange={setInput}
        onSubmit={submit}
        onStop={handleStop}
        onUpload={onUpload}
        onRemoveFile={onRemoveFile}
        busy={busy}
        blocked={hasApprovalRequest}
        uploading={uploading}
        config={config}
        inputFiles={inputs}
        models={models}
        model={model}
        modelUpdating={modelUpdating}
        onChangeModel={onChangeModel}
      />

      {dragOver && (
        <div
          className="absolute inset-0 z-20 m-2 flex items-center justify-center rounded-2xl border-2 border-dashed border-accent bg-accent-soft/80 sm:m-3"
          onDragLeave={(e) => {
            if (hasLeftElement(e)) setDragOver(false)
          }}
          onDrop={onDrop}
        >
          <div className="flex items-center gap-2 text-[14px] font-medium text-accent">
            <Upload size={16} />
            松开上传文件
          </div>
        </div>
      )}
    </div>
  )
}

import { useCallback, useMemo, useState } from 'react'
import type { UIMessage } from 'ai'
import { toast } from 'sonner'
import { ArrowDown, Upload } from 'lucide-react'
import { approvalsApi } from '@/api/approvals'
import { ApiError } from '@/api/client'
import type { Conversation, FileItem } from '@/api/types'
import { useConfig } from '@/queries/useConfig'
import { usePendingApprovals } from '@/queries/useApprovals'
import { useAutoScroll } from '@/hooks/useAutoScroll'
import { useChatSession } from '@/hooks/useChatSession'
import type { ApprovalDecision } from './ApprovalCard'
import { MessageList } from './MessageList'
import { Deliverables } from './Deliverables'
import { EmptyState } from './EmptyState'
import { Composer } from './Composer'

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

export function ChatView({
  conversation,
  files,
  initialMessages,
  models,
  model,
  modelUpdating,
  onChangeModel,
  uploading,
  onUpload,
  onOpenFile,
}: {
  conversation: Conversation
  files: FileItem[]
  initialMessages: UIMessage[]
  models: string[]
  model: string
  modelUpdating: boolean
  onChangeModel: (model: string) => void
  uploading: boolean
  onUpload: (file: File) => void
  onOpenFile: (fileId: string) => void
}) {
  const [input, setInput] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const { data: config = null } = useConfig()
  const {
    messages,
    sendMessage,
    stop,
    error,
    clearError,
    regenerate,
    addToolApprovalResponse,
    busy,
    reload,
  } = useChatSession(conversation.id, initialMessages)
  const { scrollRef, stick, setStick, onScroll, pinToBottom } = useAutoScroll(messages)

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

  const handleStop = () => {
    stop()
    setStick(true)
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const dropped = Array.from(e.dataTransfer.files ?? [])
    for (const file of dropped) onUpload(file)
  }

  const outputs = files.filter((f) => f.kind === 'output')
  const inputs = files.filter((f) => f.kind === 'input')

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
      <div ref={scrollRef} onScroll={onScroll} className="min-h-0 flex-1 overflow-y-auto">
        {messages.length === 0 && !busy ? (
          <EmptyState onPick={(prompt) => setInput(prompt)} />
        ) : (
          <div className="mx-auto w-full max-w-[760px] px-6 pb-4 pt-8">
            <MessageList
              messages={messages}
              busy={busy}
              error={error}
              onRetry={handleRetry}
              onRegenerate={handleRegenerate}
              onApproval={handleApproval}
              approvalMeta={approvalMeta}
              approvalMetaStatus={approvalMetaStatus}
              onReloadConversation={() => void reload()}
            />
            {outputs.length > 0 && !busy && <Deliverables outputs={outputs} onOpenFile={onOpenFile} />}
          </div>
        )}
      </div>

      {!stick && messages.length > 0 && (
        <button
          type="button"
          onClick={pinToBottom}
          className="absolute bottom-[132px] left-1/2 z-10 flex h-8 -translate-x-1/2 items-center gap-1.5 rounded-full border border-border bg-bg px-3 text-[12px] text-text-2 shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-colors duration-150 hover:bg-surface-2 hover:text-text"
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
          className="absolute inset-0 z-20 m-3 flex items-center justify-center rounded-2xl border-2 border-dashed border-accent bg-accent-soft/80"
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

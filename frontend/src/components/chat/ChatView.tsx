import { useCallback, useState } from 'react'
import type { UIMessage } from 'ai'
import { ArrowDown, Upload } from 'lucide-react'
import type { Conversation, FileItem } from '@/api/types'
import { useConfig } from '@/queries/useConfig'
import { useAutoScroll } from '@/hooks/useAutoScroll'
import { useChatSession } from '@/hooks/useChatSession'
import { MessageList } from './MessageList'
import { Deliverables } from './Deliverables'
import { EmptyState } from './EmptyState'
import { Composer } from './Composer'

export function ChatView({
  conversation,
  files,
  initialMessages,
  uploading,
  onUpload,
  onOpenFile,
}: {
  conversation: Conversation
  files: FileItem[]
  initialMessages: UIMessage[]
  uploading: boolean
  onUpload: (file: File) => void
  onOpenFile: (fileId: string) => void
}) {
  const [input, setInput] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const { data: config = null } = useConfig()
  const { messages, sendMessage, stop, error, clearError, regenerate, addToolApprovalResponse, busy } =
    useChatSession(conversation.id, initialMessages)
  const { scrollRef, stick, setStick, onScroll, pinToBottom } = useAutoScroll(messages)

  const submit = () => {
    const text = input.trim()
    if (!text || busy) return
    setInput('')
    setStick(true)
    void sendMessage({ text })
  }

  const handleApproval = useCallback(
    (id: string, approved: boolean) => {
      addToolApprovalResponse({ id, approved })
    },
    [addToolApprovalResponse],
  )

  const handleRetry = () => {
    clearError()
    void regenerate()
  }

  const handleStop = () => {
    stop()
    setStick(true)
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) onUpload(file)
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
        if (e.currentTarget === e.target) setDragOver(false)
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
              onApproval={handleApproval}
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
        uploading={uploading}
        config={config}
        inputFiles={inputs}
      />

      {dragOver && (
        <div
          className="absolute inset-0 z-20 m-3 flex items-center justify-center rounded-2xl border-2 border-dashed border-accent bg-accent-soft/80"
          onDragLeave={() => setDragOver(false)}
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

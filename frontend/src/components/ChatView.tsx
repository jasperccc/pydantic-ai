import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useChat } from '@ai-sdk/react'
import { DefaultChatTransport, lastAssistantMessageIsCompleteWithApprovalResponses, type UIMessage } from 'ai'
import { ArrowDown, CircleAlert, Download, FileText, RotateCcw, Upload } from 'lucide-react'
import type { AppConfig, Conversation, FileItem } from '../lib/types'
import { formatBytes } from '../lib/utils'
import { fileContentUrl } from '../lib/api'
import { MessageItem } from './MessageItem'
import { EmptyState } from './EmptyState'
import { Composer } from './Composer'

export function ChatView({
  conversation,
  config,
  files,
  initialMessages,
  onChanged,
  onFilesChanged,
  onOpenFile,
  uploading,
  onUpload,
}: {
  conversation: Conversation
  config: AppConfig | null
  files: FileItem[]
  initialMessages: UIMessage[]
  onChanged: () => void
  onFilesChanged: () => void | Promise<void>
  onOpenFile: (fileId: string) => void
  uploading: boolean
  onUpload: (file: File) => void
}) {
  const [input, setInput] = useState('')
  const [stick, setStick] = useState(true)
  const [dragOver, setDragOver] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  const transport = useMemo(
    () => new DefaultChatTransport({ api: `/api/conversations/${conversation.id}/chat` }),
    [conversation.id],
  )

  const { messages, sendMessage, status, stop, error, clearError, regenerate, addToolApprovalResponse } =
    useChat<UIMessage>({
      id: conversation.id,
      messages: initialMessages,
      transport,
      experimental_throttle: 50,
      sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithApprovalResponses,
      onFinish: () => {
        onChanged()
        void onFilesChanged()
      },
    })

  const busy = status === 'submitted' || status === 'streaming'

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'auto') => {
    const el = scrollRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior })
  }, [])

  useEffect(() => {
    if (stick) scrollToBottom()
  }, [messages, stick, scrollToBottom])

  const handleScroll = () => {
    const el = scrollRef.current
    if (!el) return
    const near = el.scrollHeight - el.scrollTop - el.clientHeight < 80
    setStick(near)
  }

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

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) onUpload(file)
  }

  const outputs = files.filter((f) => f.kind === 'output')
  const inputs = files.filter((f) => f.kind === 'input')
  const lastIndex = messages.length - 1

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
      <div ref={scrollRef} onScroll={handleScroll} className="min-h-0 flex-1 overflow-y-auto">
        {messages.length === 0 && !busy ? (
          <EmptyState onPick={(prompt) => setInput(prompt)} />
        ) : (
          <div className="mx-auto w-full max-w-[760px] px-6 pb-4 pt-8">
            {messages.map((m, i) => (
              <MessageItem
                key={m.id}
                message={m}
                isLast={i === lastIndex}
                busy={busy}
                onApproval={handleApproval}
              />
            ))}

            {error && (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-danger/30 bg-danger/5 px-3.5 py-2.5 text-[13px] text-danger">
                <CircleAlert size={15} className="shrink-0" />
                <span className="min-w-0 flex-1 break-words">{error.message || '连接断开，请重试'}</span>
                <button
                  type="button"
                  onClick={() => {
                    clearError()
                    void regenerate()
                  }}
                  className="inline-flex shrink-0 items-center gap-1 rounded-md px-2 py-1 text-[12.5px] font-medium text-text transition-colors duration-150 hover:bg-surface-2"
                >
                  <RotateCcw size={13} />
                  重试
                </button>
              </div>
            )}

            {outputs.length > 0 && !busy && (
              <div className="mb-6">
                <div className="mb-2 text-[12px] text-text-3">交付物</div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {outputs.map((f) => (
                    <div
                      key={f.id}
                      className="flex items-center gap-2.5 rounded-xl border border-border bg-bg px-3 py-2.5 transition-colors duration-150 hover:bg-surface"
                    >
                      <FileText size={15} className="shrink-0 text-text-3" />
                      <button type="button" onClick={() => onOpenFile(f.id)} className="min-w-0 flex-1 text-left">
                        <div className="truncate text-[13px] font-medium text-text">{f.filename}</div>
                        <div className="text-[12px] text-text-3">{formatBytes(f.size_bytes)}</div>
                      </button>
                      <a
                        href={fileContentUrl(f.id, true)}
                        aria-label={`下载 ${f.filename}`}
                        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
                      >
                        <Download size={14} />
                      </a>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {!stick && messages.length > 0 && (
        <button
          type="button"
          onClick={() => {
            setStick(true)
            scrollToBottom('smooth')
          }}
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
        onStop={() => {
          stop()
          setStick(true)
        }}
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

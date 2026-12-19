import { useEffect, useRef } from 'react'
import { ArrowUp, FileText, Paperclip, ShieldCheck, Square, X } from 'lucide-react'
import type { AppConfig, FileItem } from '@/api/types'
import { formatBytes } from '@/lib/format'
import { Spinner } from '@/components/ui/Spinner'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/Select'

function modelLabel(model: string) {
  return model.replace(/^deepseek:/, '')
}

export function Composer({
  value,
  onChange,
  onSubmit,
  onStop,
  onUpload,
  onRemoveFile,
  busy,
  blocked,
  uploading,
  config,
  inputFiles,
  models,
  model,
  modelUpdating,
  onChangeModel,
}: {
  value: string
  onChange: (v: string) => void
  onSubmit: () => void
  onStop: () => void
  onUpload: (file: File) => void
  onRemoveFile: (file: FileItem) => void
  busy: boolean
  blocked: boolean
  uploading: boolean
  config: AppConfig | null
  inputFiles: FileItem[]
  models: string[]
  model: string
  modelUpdating: boolean
  onChangeModel: (model: string) => void
}) {
  const taRef = useRef<HTMLTextAreaElement>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const el = taRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`
  }, [value])

  const canSend = value.trim().length > 0 && !busy && !blocked
  const options = models.includes(model) ? models : [model, ...models]

  return (
    <div
      className="mx-auto w-full max-w-[800px] shrink-0 px-3 pb-3 sm:px-6 sm:pb-5"
      style={{ paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))' }}
    >
      {inputFiles.length > 0 && (
        <div className="mb-2 flex flex-wrap gap-1.5">
          {inputFiles.map((f) => (
            <span
              key={f.id}
              className="inline-flex max-w-[260px] items-center gap-1.5 rounded-full border border-border bg-surface py-0.5 pl-2.5 pr-0.5 text-[12px] text-text-2"
            >
              <FileText size={12} className="shrink-0 text-text-3" />
              <span className="truncate">{f.filename}</span>
              <span className="shrink-0 text-text-3">{formatBytes(f.size_bytes)}</span>
              <button
                type="button"
                onClick={() => onRemoveFile(f)}
                disabled={busy}
                aria-label={`移除 ${f.filename}`}
                title="移除这个文件"
                className="ml-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-text-3 transition-colors duration-150 hover:bg-surface-2 hover:text-danger disabled:opacity-40 sm:h-5 sm:w-5"
              >
                <X size={12} />
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="rounded-2xl border border-border-strong bg-bg px-3 pb-2.5 pt-3 shadow-[0_1px_2px_rgba(0,0,0,0.04)] transition-[border-color,box-shadow] duration-150 focus-within:border-accent focus-within:shadow-[0_0_0_3px_var(--accent-soft)] sm:px-4">
        <textarea
          ref={taRef}
          id="composer-input"
          rows={1}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              if (canSend) onSubmit()
            }
          }}
          placeholder="描述你的任务，或先上传文件…"
          aria-label="输入消息"
          aria-describedby="composer-hint"
          className="max-h-[160px] min-h-[24px] w-full resize-none bg-transparent text-[16px] leading-6 text-text outline-none placeholder:text-text-3 sm:text-[14px]"
        />
        <div className="mt-2 flex items-center justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1">
            <input
              ref={fileRef}
              type="file"
              className="hidden"
              accept={config?.allowed_extensions.join(',')}
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) onUpload(f)
                e.target.value = ''
              }}
            />
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={uploading || busy}
              aria-label="上传文件"
              title={config ? `上传文件（单个 ≤ ${config.max_upload_mb}MB）` : '上传文件'}
              className="flex h-10 w-10 items-center justify-center rounded-lg text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-40 sm:h-8 sm:w-8"
            >
              {uploading ? <Spinner size={16} /> : <Paperclip size={16} />}
            </button>
            <span className="ml-1 hidden truncate text-[12px] text-text-3 sm:inline">
              {blocked ? '有操作等待确认，处理后可继续发送' : 'Enter 发送 · Shift+Enter 换行'}
            </span>
          </div>

          <div className="flex min-w-0 shrink-0 items-center gap-1.5">
            <Select value={model} onValueChange={onChangeModel} disabled={modelUpdating || options.length <= 1}>
              <SelectTrigger
                aria-label="选择模型"
                title="选择模型"
                className="h-10 max-w-[152px] whitespace-nowrap border-transparent bg-surface font-mono sm:h-8 sm:max-w-[190px]"
              >
                {modelUpdating ? (
                  <span className="flex items-center gap-1.5 truncate">
                    <Spinner size={12} />
                    {modelLabel(model)}
                  </span>
                ) : (
                  <SelectValue className="truncate" />
                )}
              </SelectTrigger>
              <SelectContent>
                {options.map((m) => (
                  <SelectItem key={m} value={m} className="font-mono">
                    {modelLabel(m)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            {busy ? (
              <button
                type="button"
                onClick={onStop}
                aria-label="停止生成"
                className="flex h-10 w-10 items-center justify-center rounded-full border border-border bg-bg text-text transition-colors duration-150 hover:bg-surface-2 sm:h-8 sm:w-8"
              >
                <Square size={12} className="fill-current" />
              </button>
            ) : (
              <button
                type="button"
                onClick={onSubmit}
                disabled={!canSend}
                aria-label="发送"
                className="flex h-10 w-10 items-center justify-center rounded-full bg-text text-bg transition-opacity duration-150 hover:opacity-90 disabled:opacity-25 sm:h-8 sm:w-8"
              >
                <ArrowUp size={16} />
              </button>
            )}
          </div>
        </div>
      </div>
      <p id="composer-hint" className="mt-2 hidden items-center justify-center gap-1.5 text-center text-[12px] leading-5 text-text-3 sm:flex">
        <ShieldCheck size={13} className="shrink-0" />
        Agent 会实际读写工作区文件并执行命令；危险操作会先请你确认。
      </p>
    </div>
  )
}

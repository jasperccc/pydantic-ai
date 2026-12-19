import { useMemo } from 'react'
import { toast } from 'sonner'
import { Download, File, FileImage, FileSpreadsheet, FileText, FolderOpen, X } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { downloadUrl, outputsZipUrl } from '@/api/files'
import type { FileItem } from '@/api/types'
import { cn } from '@/lib/utils'
import { fileExt, formatBytes } from '@/lib/format'

function FileIcon({ name }: { name: string }) {
  const ext = fileExt(name)
  if (['png', 'jpg', 'jpeg', 'svg'].includes(ext)) {
    return <FileImage size={15} className="shrink-0 text-text-3" />
  }
  if (['csv', 'xlsx'].includes(ext)) {
    return <FileSpreadsheet size={15} className="shrink-0 text-text-3" />
  }
  if (['md', 'txt', 'pdf'].includes(ext)) {
    return <FileText size={15} className="shrink-0 text-text-3" />
  }
  return <File size={15} className="shrink-0 text-text-3" />
}

export function FileList({
  conversationId,
  files,
  tab,
  onTabChange,
  onSelectFile,
  onClose,
}: {
  conversationId: string
  files: FileItem[]
  tab: 'output' | 'input'
  onTabChange: (tab: 'output' | 'input') => void
  onSelectFile: (id: string) => void
  onClose?: () => void
}) {
  const outputs = useMemo(() => files.filter((f) => f.kind === 'output'), [files])
  const inputs = useMemo(() => files.filter((f) => f.kind === 'input'), [files])
  const list = tab === 'output' ? outputs : inputs

  const handleDownloadZip = () => {
    void downloadUrl(outputsZipUrl(conversationId), `outputs-${conversationId}.zip`).catch((e) =>
      toast.error(errorMessage(e, '下载失败')),
    )
  }

  return (
    <>
      <div className="shrink-0 border-b border-border px-2 py-2.5 sm:px-3">
        <div className="mb-2 flex items-center gap-2">
          <span className="text-[13px] font-medium text-text">工作区</span>
          <span className="text-[11px] text-text-3">输入文件和交付物</span>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="关闭工作区"
              className="ml-auto flex h-8 w-8 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7 sm:w-7"
            >
              <X size={15} />
            </button>
          )}
        </div>
        <div className="flex items-center gap-1" role="tablist" aria-label="工作区文件类型">
          {(['output', 'input'] as const).map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => onTabChange(t)}
              role="tab"
              aria-selected={tab === t}
              className={cn(
                'h-8 rounded-md px-3 text-[12.5px] transition-[background-color,color] duration-150 sm:h-7',
                tab === t
                  ? 'bg-text font-medium text-bg'
                  : 'text-text-2 hover:text-text',
              )}
            >
              {t === 'output' ? `产物 ${outputs.length}` : `输入 ${inputs.length}`}
            </button>
          ))}
        </div>
        {outputs.length > 0 && (
          <button
            type="button"
            onClick={handleDownloadZip}
            className="ml-auto flex h-9 shrink-0 items-center gap-1.5 rounded-md px-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7"
          >
            <Download size={14} />
            全部下载
          </button>
        )}
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-2">
        {list.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center px-6 text-center">
            <FolderOpen size={20} className="text-text-3" />
            <p className="mt-2 text-[13px] text-text-2">{tab === 'output' ? '还没有产物' : '还没有上传文件'}</p>
            <p className="mt-1 text-[12px] leading-relaxed text-text-3">
              {tab === 'output'
                ? 'Agent 完成后，写到 outputs/ 的文件会出现在这里，可预览、可下载。'
                : '在输入框左下角点回形针上传文件，文件会放到工作区的 inputs/ 目录。'}
            </p>
          </div>
        ) : (
          <ul className="space-y-0.5">
            {list.map((f) => (
              <li key={f.id}>
                <button
                  type="button"
                  onClick={() => onSelectFile(f.id)}
                  className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 sm:py-2"
                >
                  <FileIcon name={f.filename} />
                  <span className="min-w-0 flex-1 truncate text-[13px] text-text">{f.filename}</span>
                  <span className="shrink-0 text-[12px] tabular-nums text-text-3">
                    {formatBytes(f.size_bytes)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}

import { lazy, Suspense, useState } from 'react'
import { toast } from 'sonner'
import { ArrowLeft, Download, X } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { downloadUrl, fileContentUrl } from '@/api/files'
import type { FileItem } from '@/api/types'
import { FileList } from './FileList'

const FilePreview = lazy(() => import('./FilePreview').then((module) => ({ default: module.FilePreview })))

export function WorkspacePanel({
  conversationId,
  files,
  selectedFileId,
  onSelectFile,
  onClose,
  embedded = false,
}: {
  conversationId: string
  files: FileItem[]
  selectedFileId: string | null
  onSelectFile: (id: string | null) => void
  onClose?: () => void
  embedded?: boolean
}) {
  const [tab, setTab] = useState<'output' | 'input'>('output')
  const selected = files.find((f) => f.id === selectedFileId) ?? null

  const handleDownload = () => {
    if (!selected) return
    void downloadUrl(fileContentUrl(selected.id, true), selected.filename).catch((e) =>
      toast.error(errorMessage(e, '下载失败')),
    )
  }

  return (
    <aside
      className={
        embedded
          ? 'flex h-full min-h-0 w-full flex-col bg-surface'
          : 'flex h-full w-[380px] shrink-0 flex-col border-l border-border bg-surface'
      }
    >
      {selected ? (
        <>
          <div className="flex h-12 shrink-0 items-center gap-1 border-b border-border px-2 sm:gap-2 sm:px-3">
            <button
              type="button"
              onClick={() => onSelectFile(null)}
              aria-label="返回文件列表"
              className="flex h-9 w-9 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7 sm:w-7"
            >
              <ArrowLeft size={15} />
            </button>
            <span className="min-w-0 flex-1 truncate text-[13px] font-medium">{selected.filename}</span>
            <button
              type="button"
              onClick={handleDownload}
              className="flex h-9 shrink-0 items-center gap-1.5 rounded-md px-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7"
            >
              <Download size={14} />
              下载
            </button>
            {onClose && (
              <button
                type="button"
                onClick={onClose}
                aria-label="关闭工作区"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7 sm:w-7"
              >
                <X size={15} />
              </button>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <Suspense
              fallback={
                <div className="flex items-center gap-2 p-4 text-[13px] text-text-3">
                  <span className="h-3 w-3 animate-spin rounded-full border-2 border-border-strong border-t-text-2" />
                  正在打开预览…
                </div>
              }
            >
              <FilePreview file={selected} />
            </Suspense>
          </div>
        </>
      ) : (
        <FileList
          conversationId={conversationId}
          files={files}
          tab={tab}
          onTabChange={setTab}
          onSelectFile={onSelectFile}
          onClose={onClose}
        />
      )}
    </aside>
  )
}

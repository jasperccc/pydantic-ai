import { useState } from 'react'
import { toast } from 'sonner'
import { ArrowLeft, Download } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { downloadUrl, fileContentUrl } from '@/api/files'
import type { FileItem } from '@/api/types'
import { FileList } from './FileList'
import { FilePreview } from './FilePreview'

export function WorkspacePanel({
  conversationId,
  files,
  selectedFileId,
  onSelectFile,
}: {
  conversationId: string
  files: FileItem[]
  selectedFileId: string | null
  onSelectFile: (id: string | null) => void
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
    <aside className="flex h-full w-[380px] shrink-0 flex-col border-l border-border bg-surface">
      {selected ? (
        <>
          <div className="flex h-12 shrink-0 items-center gap-2 border-b border-border px-3">
            <button
              type="button"
              onClick={() => onSelectFile(null)}
              aria-label="返回文件列表"
              className="flex h-7 w-7 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
            >
              <ArrowLeft size={15} />
            </button>
            <span className="min-w-0 flex-1 truncate text-[13px] font-medium">{selected.filename}</span>
            <button
              type="button"
              onClick={handleDownload}
              className="flex h-7 items-center gap-1.5 rounded-md px-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
            >
              <Download size={14} />
              下载
            </button>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <FilePreview file={selected} />
          </div>
        </>
      ) : (
        <FileList
          conversationId={conversationId}
          files={files}
          tab={tab}
          onTabChange={setTab}
          onSelectFile={onSelectFile}
        />
      )}
    </aside>
  )
}

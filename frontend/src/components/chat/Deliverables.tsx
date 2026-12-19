import { toast } from 'sonner'
import { Download, FileText } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { downloadUrl, fileContentUrl } from '@/api/files'
import type { FileItem } from '@/api/types'
import { formatBytes } from '@/lib/format'

export function Deliverables({
  outputs,
  onOpenFile,
}: {
  outputs: FileItem[]
  onOpenFile: (fileId: string) => void
}) {
  if (outputs.length === 0) return null

  return (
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
            <button
              type="button"
              aria-label={`下载 ${f.filename}`}
              title={`下载 ${f.filename}`}
              onClick={() => {
                void downloadUrl(fileContentUrl(f.id, true), f.filename).catch((e) =>
                  toast.error(errorMessage(e, '下载失败')),
                )
              }}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-7 sm:w-7"
            >
              <Download size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}

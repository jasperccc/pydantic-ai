import { Download, FileText } from 'lucide-react'
import type { FileItem } from '@/api/types'
import { fileContentUrl } from '@/api/files'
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
  )
}

import { errorMessage } from '@/api/client'
import { fileContentUrl } from '@/api/files'
import type { FileItem } from '@/api/types'
import { useFileBlobUrl } from '@/hooks/useFileBlobUrl'
import { fileExt } from '@/lib/format'
import { useFileText } from '@/queries/useFileText'
import { Spinner } from '@/components/ui/Spinner'
import { Markdown } from '@/components/chat/Markdown'
import { CsvTable } from './CsvTable'

function TextPreview({ file }: { file: FileItem }) {
  const { data: text, isPending, isError, error } = useFileText(file.id)

  if (isError) {
    return <div className="p-4 text-[13px] text-danger">{errorMessage(error, '文件读取失败')}</div>
  }
  if (isPending) {
    return (
      <div className="flex items-center gap-2 p-4 text-[13px] text-text-3">
        <Spinner />
        加载中…
      </div>
    )
  }

  const ext = fileExt(file.filename)
  if (ext === 'md') {
    return (
      <div className="p-3 sm:p-4">
        <Markdown>{text}</Markdown>
      </div>
    )
  }
  if (ext === 'csv') return <CsvTable text={text} />
  return (
    <pre className="overflow-x-auto whitespace-pre-wrap break-words p-3 font-mono text-[12px] leading-relaxed text-text sm:p-4 sm:text-[12.5px]">
      {text}
    </pre>
  )
}

function BlobPreview({ file, kind }: { file: FileItem; kind: 'image' | 'pdf' }) {
  const { url, loading, error } = useFileBlobUrl(fileContentUrl(file.id))
  if (loading) {
    return (
      <div className="flex items-center gap-2 p-4 text-[13px] text-text-3">
        <Spinner />
        加载中…
      </div>
    )
  }
  if (error || !url) {
    return <div className="p-4 text-[13px] text-danger">{errorMessage(error, '文件加载失败')}</div>
  }
  if (kind === 'image') {
    return (
      <div className="p-3 sm:p-4">
        <img src={url} alt={file.filename} className="max-w-full rounded-lg border border-border" />
      </div>
    )
  }
  return (
    <iframe
      src={url}
      title={file.filename}
      className="h-[70dvh] w-full rounded-lg border border-border bg-bg sm:h-[60vh]"
    />
  )
}

export function FilePreview({ file }: { file: FileItem }) {
  const ext = fileExt(file.filename)

  if (['md', 'txt', 'csv'].includes(ext)) return <TextPreview file={file} />
  if (['png', 'jpg', 'jpeg', 'svg'].includes(ext)) return <BlobPreview file={file} kind="image" />
  if (ext === 'pdf') return <BlobPreview file={file} kind="pdf" />
  return <div className="p-4 text-[13px] text-text-2">该格式不支持预览，请下载查看。</div>
}

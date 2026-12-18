import { useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft,
  Download,
  File,
  FileImage,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Loader2,
} from 'lucide-react'
import type { FileItem } from '../lib/types'
import { cn, fileExt, formatBytes } from '../lib/utils'
import { fileContentUrl, outputsZipUrl } from '../lib/api'
import { Markdown } from './Markdown'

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

function parseCsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cur = ''
  let inQuotes = false
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') {
          cur += '"'
          i++
        } else {
          inQuotes = false
        }
      } else {
        cur += ch
      }
    } else if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      row.push(cur)
      cur = ''
    } else if (ch === '\n') {
      row.push(cur)
      rows.push(row)
      row = []
      cur = ''
    } else if (ch !== '\r') {
      cur += ch
    }
  }
  if (cur.length > 0 || row.length > 0) {
    row.push(cur)
    rows.push(row)
  }
  return rows.slice(0, 200).map((r) => r.slice(0, 20))
}

function CsvTable({ text }: { text: string }) {
  const rows = useMemo(() => parseCsv(text), [text])
  if (rows.length === 0) return <div className="p-4 text-[13px] text-text-3">空文件</div>
  const [head, ...body] = rows
  return (
    <div className="overflow-auto p-4">
      <table className="w-full border-collapse text-[12.5px]">
        <thead>
          <tr>
            {head.map((cell, i) => (
              <th key={i} className="whitespace-nowrap border-b border-border px-2.5 py-1.5 text-left font-medium text-text">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {body.map((r, i) => (
            <tr key={i}>
              {r.map((cell, j) => (
                <td key={j} className="whitespace-nowrap border-b border-border px-2.5 py-1.5 text-text-2">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function TextPreview({ file }: { file: FileItem }) {
  const [text, setText] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let alive = true
    setText(null)
    setFailed(false)
    fetch(fileContentUrl(file.id))
      .then((r) => {
        if (!r.ok) throw new Error('read failed')
        return r.text()
      })
      .then((t) => {
        if (alive) setText(t)
      })
      .catch(() => {
        if (alive) setFailed(true)
      })
    return () => {
      alive = false
    }
  }, [file.id])

  if (failed) return <div className="p-4 text-[13px] text-danger">文件读取失败</div>
  if (text === null) {
    return (
      <div className="flex items-center gap-2 p-4 text-[13px] text-text-3">
        <Loader2 size={14} className="animate-spin" />
        加载中…
      </div>
    )
  }

  const ext = fileExt(file.filename)
  if (ext === 'md') {
    return (
      <div className="p-4">
        <Markdown>{text}</Markdown>
      </div>
    )
  }
  if (ext === 'csv') return <CsvTable text={text} />
  return (
    <pre className="whitespace-pre-wrap break-words p-4 font-mono text-[12.5px] leading-relaxed text-text">{text}</pre>
  )
}

export function FilePreview({ file }: { file: FileItem }) {
  const ext = fileExt(file.filename)
  const url = fileContentUrl(file.id)

  if (['md', 'txt', 'csv'].includes(ext)) return <TextPreview file={file} />
  if (['png', 'jpg', 'jpeg', 'svg'].includes(ext)) {
    return (
      <div className="p-4">
        <img src={url} alt={file.filename} className="max-w-full rounded-lg border border-border" />
      </div>
    )
  }
  if (ext === 'pdf') {
    return <iframe src={url} title={file.filename} className="h-[60vh] w-full rounded-lg border border-border bg-bg" />
  }
  return <div className="p-4 text-[13px] text-text-2">该格式不支持预览，请下载查看。</div>
}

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
  const outputs = useMemo(() => files.filter((f) => f.kind === 'output'), [files])
  const inputs = useMemo(() => files.filter((f) => f.kind === 'input'), [files])
  const list = tab === 'output' ? outputs : inputs
  const selected = files.find((f) => f.id === selectedFileId) ?? null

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
            <a
              href={fileContentUrl(selected.id, true)}
              className="flex h-7 items-center gap-1.5 rounded-md px-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
            >
              <Download size={14} />
              下载
            </a>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <FilePreview file={selected} />
          </div>
        </>
      ) : (
        <>
          <div className="flex h-12 shrink-0 items-center gap-1 border-b border-border px-3">
            <div className="flex rounded-lg bg-surface-2 p-0.5">
              {(['output', 'input'] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTab(t)}
                  className={cn(
                    'h-7 rounded-md px-3 text-[12.5px] transition-colors duration-150',
                    tab === t
                      ? 'bg-bg font-medium text-text shadow-[0_1px_2px_rgba(0,0,0,0.04)]'
                      : 'text-text-2 hover:text-text',
                  )}
                >
                  {t === 'output' ? `产物 ${outputs.length}` : `输入 ${inputs.length}`}
                </button>
              ))}
            </div>
            {outputs.length > 0 && (
              <a
                href={outputsZipUrl(conversationId)}
                className="ml-auto flex h-7 items-center gap-1.5 rounded-md px-2 text-[12px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
              >
                <Download size={14} />
                全部下载
              </a>
            )}
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-2">
            {list.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center px-6 text-center">
                <FolderOpen size={20} className="text-text-3" />
                <p className="mt-2 text-[13px] text-text-2">
                  {tab === 'output' ? '还没有产物' : '还没有上传文件'}
                </p>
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
                      className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-left transition-colors duration-150 hover:bg-surface-2"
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
      )}
    </aside>
  )
}

import {
  Code2,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  Globe,
  Table2,
  Upload,
} from 'lucide-react'
import type { TaskTemplate } from '@/api/types'
import { cn } from '@/lib/utils'
import { useTemplates } from '@/queries/usePhase4'
import { Logo } from '@/components/ui/Logo'

const FALLBACK: TaskTemplate[] = [
  {
    id: 'data-report',
    title: '分析表格出报告',
    category: '数据分析',
    description: '上传一份 CSV，让它分析数据并产出带图表的报告',
    needs_upload: true,
    sample_file: null,
    prompt:
      '请先查看 inputs/ 里我上传的文件，分析数据并产出一份带图表的报告，写到 outputs/ 目录。',
  },
  {
    id: 'research-report',
    title: '调研并写报告',
    category: '调研',
    description: '给一个主题，让它联网查资料并输出带来源的报告',
    needs_upload: false,
    sample_file: null,
    prompt:
      '请联网调研「2026 年 AI Agent 的发展趋势」，输出一份带来源链接的 Markdown 报告到 outputs/ 目录。',
  },
  {
    id: 'small-tool',
    title: '写个小工具',
    category: '编程',
    description: '描述一个小脚本需求，让它写代码并自测',
    needs_upload: false,
    sample_file: null,
    prompt:
      '请帮我写一个 Python 小工具：把 CSV 文件转成 JSON，并写一个简单测试验证它能用，代码放到 outputs/ 目录。',
  },
]

const ICON_BY_ID: Record<string, typeof FileText> = {
  'data-report': FileSpreadsheet,
  'research-report': Globe,
  'data-cleaning': Table2,
  'small-tool': Code2,
  'file-organize': FolderOpen,
}

function uploadHint(template: TaskTemplate): string {
  if (!template.sample_file) return '需要先上传输入文件'
  return `需要上传 ${template.sample_file}`
}

export function EmptyState({
  onPick,
}: {
  onPick: (prompt: string, template?: TaskTemplate) => void
}) {
  const { data } = useTemplates()
  const templates = data && data.length > 0 ? data : FALLBACK
  const total = templates.length

  return (
    <div className="mx-auto flex min-h-full w-full max-w-[760px] flex-col items-center justify-center px-4 py-5 sm:px-6 sm:py-6">
      <Logo size={36} />
      <h1 className="mt-3 text-[19px] font-medium tracking-[-0.01em] sm:mt-3.5 sm:text-[20px]">
        今天想做点什么？
      </h1>
      <p className="mt-1.5 max-w-[460px] text-center text-[13.5px] text-text-2 sm:text-[14px]">
        选一个模板快速开始，或直接描述任务。Agent 会在工作区里动手完成，并把产物放到右侧。
      </p>
      <div className="mt-4 grid w-full grid-cols-1 gap-2 sm:mt-5 sm:grid-cols-4 sm:gap-2.5 lg:grid-cols-6">
        {templates.map((template, index) => {
          const Icon = ICON_BY_ID[template.id] ?? FileText
          // 奇数个模板时在 2 列（sm）下把最后一张居中；3 列（lg）下余 2 张时把它们居中排成一行
          const smCenter = total % 2 === 1 && index === total - 1
          const lgCol =
            total % 3 === 2 ? (index === total - 2 ? 2 : index === total - 1 ? 4 : null) : null
          const hint = template.needs_upload ? uploadHint(template) : null
          return (
            <button
              key={template.id}
              type="button"
              onClick={() => onPick(template.prompt, template)}
              title={
                template.needs_upload
                  ? template.sample_file
                    ? `需要上传 inputs/${template.sample_file} 或你自己的数据文件`
                    : '需要先上传输入文件，也可以上传你自己的数据文件'
                  : undefined
              }
              className={cn(
                'group flex h-full w-full flex-col rounded-xl border border-border bg-bg p-3 text-left transition-colors duration-150 hover:border-border-strong hover:bg-surface sm:col-span-2 sm:p-3.5',
                smCenter && 'sm:col-start-2',
                lgCol === 2 && 'lg:col-start-2',
                lgCol === 4 && 'lg:col-start-4',
              )}
            >
              <div className="flex min-w-0 items-start gap-2.5">
                <Icon size={16} className="mt-0.5 shrink-0 text-text-2" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5">
                    <span className="min-w-0 truncate text-[13px] font-medium text-text">
                      {template.title}
                    </span>
                    <span className="ml-auto shrink-0 rounded-full bg-surface-2 px-2 py-0.5 text-[11px] leading-none text-text-3">
                      {template.category}
                    </span>
                  </div>
                  <div className="mt-1 text-[12px] leading-[1.55] text-text-3">
                    {template.description}
                  </div>
                </div>
              </div>
              {hint && (
                <div className="mt-auto pt-2.5">
                  <span className="inline-flex max-w-full items-center gap-1 rounded-md bg-surface-2/70 px-2 py-1 text-[11px] leading-4 text-text-2">
                    <Upload size={11} className="shrink-0 text-text-3" />
                    <span className="min-w-0 truncate">{hint}</span>
                  </span>
                </div>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

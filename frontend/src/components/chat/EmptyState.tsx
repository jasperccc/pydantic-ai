import { Code2, FileSpreadsheet, Globe, Upload } from 'lucide-react'
import type { TaskTemplate } from '@/api/types'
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

const ICONS = [FileSpreadsheet, Globe, Code2]

export function EmptyState({
  onPick,
}: {
  onPick: (prompt: string, template?: TaskTemplate) => void
}) {
  const { data } = useTemplates()
  const templates = data && data.length > 0 ? data : FALLBACK

  return (
    <div className="mx-auto flex h-full w-full max-w-[760px] flex-col items-center justify-center px-4 pb-6 sm:px-6 sm:pb-10">
      <Logo size={36} />
      <h1 className="mt-3 text-[19px] font-medium tracking-[-0.01em] sm:mt-4 sm:text-[20px]">
        今天想做点什么？
      </h1>
      <p className="mt-1.5 max-w-[460px] text-center text-[13.5px] text-text-2 sm:text-[14px]">
        选一个模板快速开始，或直接描述任务。Agent 会在工作区里动手完成，并把产物放到右侧。
      </p>
      <div className="mt-5 grid w-full grid-cols-1 gap-2.5 sm:mt-7 sm:grid-cols-2 sm:gap-3">
        {templates.map((template, index) => {
          const Icon = ICONS[index % ICONS.length]
          return (
            <button
              key={template.id}
              type="button"
              onClick={() => onPick(template.prompt, template)}
              className="rounded-xl border border-border bg-bg p-3 text-left transition-colors duration-150 hover:bg-surface sm:p-3.5"
            >
              <div className="flex items-center gap-2">
                <Icon size={16} className="shrink-0 text-text-2" />
                <span className="text-[13px] font-medium text-text">{template.title}</span>
                <span className="ml-auto rounded-full bg-surface-2 px-2 py-0.5 text-[11px] text-text-3">
                  {template.category}
                </span>
              </div>
              <div className="mt-1.5 text-[12px] leading-relaxed text-text-3">
                {template.description}
              </div>
              {template.needs_upload && (
                <div className="mt-2 inline-flex items-center gap-1 text-[11.5px] text-text-3">
                  <Upload size={11} />
                  {template.sample_file
                    ? `需要上传 inputs/${template.sample_file} 或你的数据文件`
                    : '需要先上传输入文件'}
                </div>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

import { Code2, FileSpreadsheet, Globe } from 'lucide-react'

const SUGGESTIONS = [
  {
    icon: FileSpreadsheet,
    title: '分析表格出报告',
    desc: '上传一份 CSV，让它分析数据并产出带图表的报告',
    prompt: '请先查看 inputs/ 里我上传的文件，分析数据并产出一份带图表的报告，写到 outputs/ 目录。',
  },
  {
    icon: Globe,
    title: '调研并写报告',
    desc: '给一个主题，让它联网查资料并输出带来源的报告',
    prompt: '请联网调研「2026 年 AI Agent 的发展趋势」，输出一份带来源链接的 Markdown 报告到 outputs/ 目录。',
  },
  {
    icon: Code2,
    title: '写个小工具',
    desc: '描述一个小脚本需求，让它写代码并自测',
    prompt: '请帮我写一个 Python 小工具：把 CSV 文件转成 JSON，并写一个简单测试验证它能用，代码放到 outputs/ 目录。',
  },
]

export function EmptyState({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <div className="mx-auto flex h-full w-full max-w-[720px] flex-col items-center justify-center px-6 pb-10">
      <div className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-text text-[15px] font-medium text-bg">
        工
      </div>
      <h1 className="mt-4 text-[20px] font-medium tracking-[-0.01em]">今天想做点什么？</h1>
      <p className="mt-1.5 max-w-[440px] text-center text-[14px] text-text-2">
        上传文件或直接描述任务，Agent 会在工作区里动手完成，并把产物放到右侧。
      </p>
      <div className="mt-7 grid w-full grid-cols-1 gap-3 sm:grid-cols-3">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.title}
            type="button"
            onClick={() => onPick(s.prompt)}
            className="rounded-xl border border-border bg-bg p-3.5 text-left transition-colors duration-150 hover:bg-surface"
          >
            <s.icon size={16} className="text-text-2" />
            <div className="mt-2.5 text-[13px] font-medium text-text">{s.title}</div>
            <div className="mt-1 text-[12px] leading-relaxed text-text-3">{s.desc}</div>
          </button>
        ))}
      </div>
    </div>
  )
}

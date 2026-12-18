import { useState } from 'react'
import { Brain, ChevronRight } from 'lucide-react'
import { cn } from '../lib/utils'

export function ReasoningBlock({ text, streaming }: { text: string; streaming?: boolean }) {
  const [open, setOpen] = useState(false)

  return (
    <div className="my-2">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="-ml-1.5 flex h-7 items-center gap-1.5 rounded-md px-1.5 text-[13px] text-text-2 transition-colors duration-150 hover:bg-surface hover:text-text"
      >
        <ChevronRight
          size={14}
          className={cn('text-text-3 transition-transform duration-150', open && 'rotate-90')}
        />
        <Brain size={14} className="text-text-3" />
        {streaming ? <span className="animate-shimmer">正在思考…</span> : <span>思考过程</span>}
      </button>
      {open && (
        <div className="mt-1.5 ml-[6px] max-h-80 overflow-y-auto whitespace-pre-wrap break-words border-l-2 border-border pl-3.5 text-[13px] leading-relaxed text-text-2">
          {text}
        </div>
      )}
    </div>
  )
}

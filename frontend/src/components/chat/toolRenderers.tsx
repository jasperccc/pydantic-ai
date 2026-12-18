import type { ReactNode } from 'react'
import { getToolName, type AnyPart } from '@/lib/parts'
import { DiffView } from './DiffView'

export function stringify(value: unknown): string {
  if (value === undefined || value === null) return ''
  if (typeof value === 'string') return value
  try {
    return JSON.stringify(value, null, 2)
  } catch {
    return String(value)
  }
}

type Renderer = (tool: AnyPart, input: AnyPart | undefined, state: string) => ReactNode

/**
 * 按工具名渲染展开后的内容；未列出的工具走 default。
 * 新增需要专门展示的工具时，在这里加一个分支即可。
 */
const RENDERERS: Record<string, Renderer> = {
  shell: (tool, input, state) => (
    <>
      <div className="text-text-2">$ {String(input?.command ?? '')}</div>
      {tool.output !== undefined && (
        <div className="mt-2 whitespace-pre-wrap break-words">{stringify(tool.output).slice(0, 16000)}</div>
      )}
      {state === 'input-available' && <div className="mt-2 text-text-3">执行中…</div>}
    </>
  ),
  edit_file: (_tool, input) => <DiffView input={input ?? {}} />,
  write_file: (_tool, input) => (
    <>
      <div className="text-text-2">{String(input?.path ?? '')}</div>
      {typeof input?.content === 'string' && (
        <div className="mt-2 whitespace-pre-wrap break-words">{input.content.slice(0, 8000)}</div>
      )}
    </>
  ),
  default: (tool, _input, state) => {
    if (tool.output !== undefined) {
      return <div className="whitespace-pre-wrap break-words">{stringify(tool.output).slice(0, 16000)}</div>
    }
    return <div className="text-text-3">{state === 'input-available' ? '执行中…' : '暂无输出'}</div>
  },
}

export function ToolBody({ tool }: { tool: AnyPart }) {
  const name = getToolName(tool)
  const input = tool.input as AnyPart | undefined
  const state = String(tool.state || '')
  const errorText = tool.errorText as string | undefined

  if (state === 'input-streaming') {
    return (
      <div className="mb-2 mt-1 rounded-lg border border-border bg-code-bg px-3 py-2.5 font-mono text-[12px] text-text-3">
        正在生成参数…
      </div>
    )
  }

  const render = RENDERERS[name] ?? RENDERERS.default

  return (
    <div className="mb-2 mt-1 max-h-72 overflow-auto rounded-lg border border-border bg-code-bg px-3 py-2.5 font-mono text-[12px] leading-relaxed text-text">
      {render(tool, input, state)}
      {errorText && <div className="mt-1.5 text-danger">{errorText}</div>}
    </div>
  )
}

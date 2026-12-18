export type AnyPart = Record<string, any>

export function isToolPart(part: AnyPart): boolean {
  return part?.type === 'dynamic-tool' || (typeof part?.type === 'string' && part.type.startsWith('tool-'))
}

export function getToolName(part: AnyPart): string {
  if (part.type === 'dynamic-tool') return String(part.toolName || 'tool')
  return String(part.type || '').replace(/^tool-/, '')
}

export function summarizeTool(name: string, input: unknown): string {
  if (!input || typeof input !== 'object') return ''
  const obj = input as Record<string, unknown>
  const pick = (k: string) => (typeof obj[k] === 'string' ? (obj[k] as string) : '')
  switch (name) {
    case 'shell':
      return pick('command')
    case 'read_file':
    case 'write_file':
    case 'edit_file':
    case 'list_files':
      return pick('path') || '.'
    case 'grep':
      return pick('pattern')
    case 'web_search':
      return pick('query')
    case 'web_fetch':
      return pick('url')
    case 'delegate_task':
      return pick('task')
    default: {
      const firstString = Object.values(obj).find((v) => typeof v === 'string') as string | undefined
      return firstString || ''
    }
  }
}

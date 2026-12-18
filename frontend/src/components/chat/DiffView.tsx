import type { AnyPart } from '@/lib/parts'

export function DiffView({ input }: { input: AnyPart }) {
  const pairs: Array<{ oldText: string; newText: string }> = Array.isArray(input?.replacements)
    ? input.replacements.map((r: AnyPart) => ({
        oldText: String(r.old_text ?? r.oldText ?? ''),
        newText: String(r.new_text ?? r.newText ?? ''),
      }))
    : [
        {
          oldText: String(input?.old_text ?? input?.oldText ?? ''),
          newText: String(input?.new_text ?? input?.newText ?? ''),
        },
      ]

  return (
    <div className="space-y-2">
      {input?.path && <div className="text-text-2">{String(input.path)}</div>}
      {pairs.map((pair, i) => (
        <div key={i} className="overflow-hidden rounded-md border border-border">
          {pair.oldText.split('\n').map((line, j) => (
            <div
              key={`o-${j}`}
              className="whitespace-pre-wrap break-words px-2 py-0.5 text-danger"
              style={{ background: 'color-mix(in srgb, var(--danger) 9%, transparent)' }}
            >
              <span className="mr-1.5 select-none opacity-70">-</span>
              {line}
            </div>
          ))}
          {pair.newText.split('\n').map((line, j) => (
            <div
              key={`n-${j}`}
              className="whitespace-pre-wrap break-words px-2 py-0.5 text-success"
              style={{ background: 'color-mix(in srgb, var(--success) 9%, transparent)' }}
            >
              <span className="mr-1.5 select-none opacity-70">+</span>
              {line}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}

import { useMemo } from 'react'
import { parseCsv } from '@/lib/csv'

export function CsvTable({ text }: { text: string }) {
  const rows = useMemo(() => parseCsv(text), [text])
  if (rows.length === 0) return <div className="p-4 text-[13px] text-text-3">空文件</div>
  const [head, ...body] = rows
  return (
    <div className="overflow-auto p-3 sm:p-4">
      <table className="w-full border-collapse text-[12.5px]">
        <thead>
          <tr>
            {head.map((cell, i) => (
              <th
                key={i}
                className="whitespace-nowrap border-b border-border px-2.5 py-1.5 text-left font-medium text-text"
              >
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

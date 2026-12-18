import { useMemo } from 'react'
import { PanelLeftClose, Plus, Trash2 } from 'lucide-react'
import type { Conversation } from '../lib/types'
import { cn, dayGroup } from '../lib/utils'

const GROUPS = ['今天', '昨天', '更早'] as const

export function Sidebar({
  conversations,
  activeId,
  creating,
  onSelect,
  onNew,
  onDelete,
  onCollapse,
}: {
  conversations: Conversation[]
  activeId: string | null
  creating: boolean
  onSelect: (id: string) => void
  onNew: () => void
  onDelete: (conversation: Conversation) => void
  onCollapse: () => void
}) {
  const grouped = useMemo(() => {
    const map: Record<string, Conversation[]> = { 今天: [], 昨天: [], 更早: [] }
    for (const c of conversations) map[dayGroup(c.updated_at)].push(c)
    return map
  }, [conversations])

  return (
    <aside className="flex h-full w-[260px] shrink-0 flex-col border-r border-border bg-surface">
      <div className="flex h-12 items-center gap-2 px-3">
        <div className="flex h-6 w-6 items-center justify-center rounded-md bg-text text-[12px] font-medium text-bg">
          工
        </div>
        <span className="text-[14px] font-medium tracking-[-0.01em]">工作台</span>
        <button
          type="button"
          onClick={onCollapse}
          aria-label="收起会话列表"
          className="ml-auto flex h-7 w-7 items-center justify-center rounded-md text-text-3 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
        >
          <PanelLeftClose size={16} />
        </button>
      </div>

      <div className="px-3 pb-1 pt-1">
        <button
          type="button"
          onClick={onNew}
          disabled={creating}
          className="flex h-9 w-full items-center gap-2 rounded-lg border border-border bg-bg px-3 text-[13px] font-medium text-text transition-colors duration-150 hover:bg-surface-2 disabled:opacity-60"
        >
          <Plus size={15} />
          新建会话
        </button>
      </div>

      <nav className="mt-2 flex-1 overflow-y-auto px-2 pb-3" aria-label="会话列表">
        {conversations.length === 0 && (
          <div className="px-2.5 pt-4 text-[12.5px] text-text-3">还没有会话，点上面新建一个。</div>
        )}
        {GROUPS.map(
          (g) =>
            grouped[g].length > 0 && (
              <div key={g} className="mb-1">
                <div className="px-2.5 pb-1 pt-2 text-[12px] text-text-3">{g}</div>
                <ul className="space-y-0.5">
                  {grouped[g].map((c) => (
                    <li key={c.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => onSelect(c.id)}
                        aria-current={c.id === activeId ? 'true' : undefined}
                        className={cn(
                          'flex h-8 w-full items-center rounded-md px-2.5 pr-8 text-left text-[13px] transition-colors duration-150',
                          c.id === activeId
                            ? 'bg-surface-2 font-medium text-text'
                            : 'text-text-2 hover:bg-surface-2/70 hover:text-text',
                        )}
                      >
                        <span className="truncate">{c.title}</span>
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation()
                          onDelete(c)
                        }}
                        aria-label={`删除会话 ${c.title}`}
                        className="absolute right-1.5 top-1/2 flex h-6 w-6 -translate-y-1/2 items-center justify-center rounded-md text-text-3 opacity-0 transition-[opacity,background-color,color] duration-150 hover:bg-bg hover:text-danger focus-visible:opacity-100 group-hover:opacity-100"
                      >
                        <Trash2 size={13} />
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ),
        )}
      </nav>

      <div className="border-t border-border px-3.5 py-3">
        <div className="flex items-center gap-2 text-[13px] text-text-2">
          <span className="h-1.5 w-1.5 rounded-full bg-success" />
          本地模式
        </div>
        <div className="mt-0.5 text-[12px] text-text-3">单用户 · 数据存在本机</div>
      </div>
    </aside>
  )
}

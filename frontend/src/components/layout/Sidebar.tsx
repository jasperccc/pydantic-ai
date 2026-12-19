import { useMemo } from 'react'
import { Brain, BarChart3, FolderKanban, LogOut, PanelLeftClose, Plus, Search, Trash2 } from 'lucide-react'
import type { Conversation, User } from '@/api/types'
import { cn } from '@/lib/utils'
import { APP_NAME } from '@/lib/brand'
import { dayGroup } from '@/lib/format'
import { IconButton } from '@/components/ui/IconButton'
import { Logo } from '@/components/ui/Logo'
import type { PanelKind } from './AccountPanels'

const GROUPS = ['今天', '昨天', '更早'] as const

export function Sidebar({
  conversations,
  activeId,
  creating,
  user,
  loggingOut,
  onSelect,
  onNew,
  onDelete,
  onCollapse,
  onLogout,
  onOpenPanel,
  onOpenCommand,
  embedded = false,
}: {
  conversations: Conversation[]
  activeId: string | null
  creating: boolean
  user: User
  loggingOut: boolean
  onSelect: (id: string) => void
  onNew: () => void
  onDelete: (conversation: Conversation) => void
  onCollapse: () => void
  onLogout: () => void
  onOpenPanel?: (kind: PanelKind) => void
  onOpenCommand?: () => void
  embedded?: boolean
}) {
  const grouped = useMemo(() => {
    const map: Record<string, Conversation[]> = { 今天: [], 昨天: [], 更早: [] }
    for (const c of conversations) map[dayGroup(c.updated_at)].push(c)
    return map
  }, [conversations])

  return (
    <aside
      className={
        embedded
          ? 'flex h-full min-h-0 w-full flex-col bg-surface'
          : 'flex h-full w-[260px] shrink-0 flex-col border-r border-border bg-surface'
      }
    >
      <div
        className="flex h-12 items-center gap-2 px-3"
        style={{ paddingTop: 'env(safe-area-inset-top)' }}
      >
        <Logo size={24} />
        <span className="text-[14px] font-medium tracking-[-0.01em]">{APP_NAME}</span>
        <IconButton
          label={embedded ? '关闭会话列表' : '收起会话列表'}
          onClick={onCollapse}
          className="ml-auto rounded-md text-text-3"
        >
          <PanelLeftClose size={16} />
        </IconButton>
      </div>

      <div className="space-y-0.5 px-2 pb-1 pt-1">
        <button
          type="button"
          disabled={creating}
          onClick={onNew}
          className="flex h-10 w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13.5px] font-medium text-text transition-colors duration-150 hover:bg-surface-2 disabled:opacity-50 sm:h-8 sm:text-[13px]"
        >
          <Plus size={15} className="shrink-0 text-text-2" />
          新建任务
        </button>
        {onOpenCommand && (
          <button
            type="button"
            onClick={onOpenCommand}
            className="flex h-10 w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13.5px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-8 sm:text-[13px]"
          >
            <Search size={15} className="shrink-0 text-text-3" />
            <span className="flex-1">搜索会话</span>
            <kbd className="hidden rounded border border-border px-1 py-0.5 font-mono text-[10px] text-text-3 sm:inline-flex">
              ⌘K
            </kbd>
          </button>
        )}
      </div>

      {onOpenPanel && (
        <div className="flex flex-col gap-0.5 px-2 pb-1">
          {(
            [
              ['projects', '项目', FolderKanban],
              ['memory', '记忆', Brain],
              ['usage', '用量', BarChart3],
            ] as const
          ).map(([kind, label, Icon]) => (
            <button
              key={kind}
              type="button"
              onClick={() => onOpenPanel(kind)}
              className="flex h-10 w-full items-center gap-2 rounded-lg px-2.5 text-left text-[13.5px] text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text sm:h-8 sm:text-[13px]"
            >
              <Icon size={15} className="shrink-0 text-text-3" />
              {label}
            </button>
          ))}
        </div>
      )}

      <div className="mx-3 my-1.5 border-t border-border" />

      <nav className="flex-1 overflow-y-auto px-2 pb-3" aria-label="会话列表">
        {conversations.length === 0 && (
          <div className="px-2.5 pt-3 text-[12.5px] text-text-3">还没有会话，点上面新建一个。</div>
        )}
        {GROUPS.map(
          (g) =>
            grouped[g].length > 0 && (
              <div key={g} className="mb-1">
                <div className="px-2.5 pb-1 pt-2.5 text-[11.5px] font-medium text-text-3">{g}</div>
                <ul className="space-y-0.5">
                  {grouped[g].map((c) => (
                    <li key={c.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => onSelect(c.id)}
                        aria-current={c.id === activeId ? 'true' : undefined}
                        className={cn(
                          'flex h-10 w-full items-center rounded-md px-2.5 pr-9 text-left text-[13.5px] transition-colors duration-150 sm:h-8 sm:pr-8 sm:text-[13px]',
                          c.id === activeId
                            ? 'bg-surface-2 font-medium text-text'
                            : 'text-text-2 hover:bg-surface-2/70 hover:text-text',
                        )}
                      >
                        <span className="truncate">{c.title}</span>
                      </button>
                      <IconButton
                        label={`删除会话 ${c.title}`}
                        onClick={(e) => {
                          e.stopPropagation()
                          onDelete(c)
                        }}
                        className="absolute right-1 top-1/2 -translate-y-1/2 rounded-md text-text-3 opacity-100 transition-[opacity,background-color,color] duration-150 hover:bg-bg hover:text-danger focus-visible:opacity-100 md:right-1.5 md:h-6 md:w-6 md:opacity-0 md:group-hover:opacity-100 md:focus-visible:opacity-100"
                      >
                        <Trash2 size={13} />
                      </IconButton>
                    </li>
                  ))}
                </ul>
              </div>
            ),
        )}
      </nav>

      <div
        className="border-t border-border px-3 py-3"
        style={{ paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))' }}
      >
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-surface-2 text-[12px] font-medium text-text-2">
            {(user.display_name || user.email || '?').slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-[13px] text-text">{user.display_name}</div>
            <div className="truncate text-[12px] text-text-3">{user.email}</div>
          </div>
          <IconButton
            label="退出登录"
            disabled={loggingOut}
            onClick={onLogout}
            className="rounded-md text-text-3"
          >
            <LogOut size={14} />
          </IconButton>
        </div>
      </div>
    </aside>
  )
}

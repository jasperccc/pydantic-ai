import { useEffect, useMemo, useRef, useState } from 'react'
import { Command, FolderKanban, MessageSquarePlus, Moon, PanelRight, Search, Sun } from 'lucide-react'
import type { Conversation } from '@/api/types'
import { cn } from '@/lib/utils'

type Action = {
  id: string
  label: string
  hint: string
  icon: typeof Command
  run: () => void
}

export function CommandPalette({
  open,
  conversations,
  workspaceOpen,
  theme,
  onClose,
  onNew,
  onSelectConversation,
  onToggleWorkspace,
  onToggleTheme,
}: {
  open: boolean
  conversations: Conversation[]
  workspaceOpen: boolean
  theme: 'light' | 'dark'
  onClose: () => void
  onNew: () => void
  onSelectConversation: (id: string) => void
  onToggleWorkspace: () => void
  onToggleTheme: () => void
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    if (!open) return
    setQuery('')
    setActiveIndex(0)
    const frame = window.requestAnimationFrame(() => inputRef.current?.focus())
    return () => window.cancelAnimationFrame(frame)
  }, [open])

  useEffect(() => {
    if (!open) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [open, onClose])

  const actions = useMemo<Action[]>(
    () => [
      {
        id: 'new',
        label: '新建任务',
        hint: '开始一个新的任务',
        icon: MessageSquarePlus,
        run: () => {
          onNew()
          onClose()
        },
      },
      {
        id: 'workspace',
        label: workspaceOpen ? '收起工作区' : '打开工作区',
        hint: '查看输入文件和交付物',
        icon: PanelRight,
        run: () => {
          onToggleWorkspace()
          onClose()
        },
      },
      {
        id: 'theme',
        label: theme === 'dark' ? '切换到亮色主题' : '切换到暗色主题',
        hint: '调整界面显示方式',
        icon: theme === 'dark' ? Sun : Moon,
        run: () => {
          onToggleTheme()
          onClose()
        },
      },
    ],
    [onClose, onNew, onToggleTheme, onToggleWorkspace, theme, workspaceOpen],
  )

  const normalizedQuery = query.trim().toLocaleLowerCase()
  const filteredActions = actions.filter((action) =>
    `${action.label} ${action.hint}`.toLocaleLowerCase().includes(normalizedQuery),
  )
  const filteredConversations = conversations.filter((conversation) =>
    conversation.title.toLocaleLowerCase().includes(normalizedQuery),
  )

  const runAction = (action: Action) => {
    action.run()
  }

  const runActiveItem = () => {
    const action = filteredActions[activeIndex]
    if (action) {
      runAction(action)
      return
    }
    const conversation = filteredConversations[activeIndex - filteredActions.length]
    if (conversation) {
      onSelectConversation(conversation.id)
      onClose()
    }
  }

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/20 px-3 pt-[12vh] backdrop-blur-[2px]"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <div
        className="w-full max-w-[560px] overflow-hidden rounded-xl border border-border bg-bg shadow-[0_18px_60px_rgba(0,0,0,0.16)]"
        role="dialog"
        aria-modal="true"
        aria-label="命令面板"
      >
        <div className="flex items-center gap-2 border-b border-border px-3">
          <Search size={16} className="shrink-0 text-text-3" aria-hidden="true" />
          <input
            ref={inputRef}
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setActiveIndex(0)
            }}
            onKeyDown={(event) => {
              const itemCount = filteredActions.length + filteredConversations.length
              if (event.key === 'ArrowDown' && itemCount > 0) {
                event.preventDefault()
                setActiveIndex((index) => (index + 1) % itemCount)
              }
              if (event.key === 'ArrowUp' && itemCount > 0) {
                event.preventDefault()
                setActiveIndex((index) => (index - 1 + itemCount) % itemCount)
              }
              if (event.key === 'Enter' && itemCount > 0) {
                event.preventDefault()
                runActiveItem()
              }
            }}
            placeholder="搜索会话或操作…"
            aria-label="搜索会话或操作"
            className="h-12 min-w-0 flex-1 bg-transparent text-[14px] text-text outline-none placeholder:text-text-3"
          />
          <kbd className="hidden rounded-md border border-border bg-surface px-1.5 py-0.5 font-mono text-[11px] text-text-3 sm:inline-flex">
            Esc
          </kbd>
        </div>

        <div className="max-h-[min(60vh,520px)] overflow-y-auto p-2">
          {filteredActions.length > 0 && (
            <section aria-label="快速操作">
              <div className="px-2.5 pb-1 pt-1 text-[11px] font-medium text-text-3">快速操作</div>
              <div className="space-y-0.5">
                {filteredActions.map((action, index) => {
                  const Icon = action.icon
                  return (
                    <button
                      key={action.id}
                      type="button"
                      onClick={() => runAction(action)}
                      onMouseEnter={() => setActiveIndex(index)}
                      className={cn(
                        'flex w-full items-center gap-3 rounded-lg px-2.5 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 focus-visible:bg-surface-2',
                        activeIndex === index && 'bg-surface-2',
                      )}
                    >
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-surface text-text-2">
                        <Icon size={15} aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[13px] font-medium text-text">{action.label}</span>
                        <span className="block truncate text-[12px] text-text-3">{action.hint}</span>
                      </span>
                      <Command size={13} className="shrink-0 text-text-3" aria-hidden="true" />
                    </button>
                  )
                })}
              </div>
            </section>
          )}

          {filteredConversations.length > 0 && (
            <section className={cn(filteredActions.length > 0 && 'mt-3')} aria-label="最近会话">
              <div className="px-2.5 pb-1 pt-1 text-[11px] font-medium text-text-3">最近会话</div>
              <div className="space-y-0.5">
                {filteredConversations.slice(0, 8).map((conversation, index) => (
                  <button
                    key={conversation.id}
                    type="button"
                    onClick={() => {
                      onSelectConversation(conversation.id)
                      onClose()
                    }}
                    onMouseEnter={() => setActiveIndex(filteredActions.length + index)}
                    className={cn(
                      'flex w-full items-center gap-3 rounded-lg px-2.5 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 focus-visible:bg-surface-2',
                      activeIndex === filteredActions.length + index && 'bg-surface-2',
                    )}
                  >
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-surface text-text-2">
                      <FolderKanban size={15} aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1 truncate text-[13px] text-text">
                      {conversation.title}
                    </span>
                    <span className="text-[11px] text-text-3">打开</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          {filteredActions.length === 0 && filteredConversations.length === 0 && (
            <div className="px-3 py-10 text-center text-[13px] text-text-3">没有找到匹配的操作或会话</div>
          )}
        </div>
      </div>
    </div>
  )
}

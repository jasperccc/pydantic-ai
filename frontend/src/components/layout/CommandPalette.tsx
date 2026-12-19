import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Command, FolderKanban, MessageSquarePlus, Moon, PanelRight, Search, Sun } from 'lucide-react'
import type { Conversation } from '@/api/types'
import { moveSelection, paletteResults } from '@/lib/commandPalette'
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
  const activeRef = useRef<HTMLButtonElement>(null)
  const [query, setQuery] = useState('')
  const [selectedIndex, setActiveIndex] = useState(0)

  useLayoutEffect(() => {
    if (!open) return
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setQuery('')
    setActiveIndex(0)
    inputRef.current?.focus()
    return () => previous?.focus({ preventScroll: true })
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

  const { commands, recent, items } = paletteResults(actions, conversations, query)
  const activeIndex = Math.min(selectedIndex, items.length - 1)
  const active = items[activeIndex]

  useLayoutEffect(() => {
    if (open) activeRef.current?.scrollIntoView?.({ block: 'nearest' })
  }, [open, activeIndex, query])

  const selectConversation = (id: string) => {
    onSelectConversation(id)
    onClose()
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
        <div className="flex items-center gap-2 border-b border-border px-3 focus-within:border-accent">
          <Search size={16} className="shrink-0 text-text-3" aria-hidden="true" />
          <input
            ref={inputRef}
            name="command"
            autoComplete="off"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              setActiveIndex(0)
            }}
            onKeyDown={(event) => {
              if (event.nativeEvent.isComposing || !active) return
              if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault()
                setActiveIndex(moveSelection(activeIndex, event.key === 'ArrowDown' ? 1 : -1, items.length))
              }
              if (event.key === 'Enter') {
                event.preventDefault()
                if ('run' in active) active.run()
                else selectConversation(active.id)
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

        <div className="max-h-[min(60vh,520px)] overflow-y-auto overscroll-contain p-2">
          {commands.length > 0 && (
            <section aria-label="快速操作">
              <div className="px-2.5 pb-1 pt-1 text-[11px] font-medium text-text-3">快速操作</div>
              <div className="space-y-0.5">
                {commands.map((action, index) => {
                  const Icon = action.icon
                  return (
                    <button
                      key={action.id}
                      ref={active === action ? activeRef : undefined}
                      type="button"
                      onClick={action.run}
                      onFocus={() => setActiveIndex(index)}
                      onMouseMove={() => setActiveIndex(index)}
                      className={cn(
                        'flex w-full items-center gap-3 rounded-lg px-2.5 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 focus-visible:bg-surface-2',
                        active === action && 'bg-surface-2',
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

          {recent.length > 0 && (
            <section className={cn(commands.length > 0 && 'mt-3')} aria-label="最近会话">
              <div className="px-2.5 pb-1 pt-1 text-[11px] font-medium text-text-3">最近会话</div>
              <div className="space-y-0.5">
                {recent.map((conversation, index) => (
                  <button
                    key={conversation.id}
                    ref={active === conversation ? activeRef : undefined}
                    type="button"
                    onClick={() => selectConversation(conversation.id)}
                    onFocus={() => setActiveIndex(commands.length + index)}
                    onMouseMove={() => setActiveIndex(commands.length + index)}
                    className={cn(
                      'flex w-full items-center gap-3 rounded-lg px-2.5 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 focus-visible:bg-surface-2',
                      active === conversation && 'bg-surface-2',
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

          {items.length === 0 && (
            <div role="status" className="px-3 py-10 text-center text-[13px] text-text-3">没有找到匹配的操作或会话</div>
          )}
        </div>
      </div>
    </div>
  )
}

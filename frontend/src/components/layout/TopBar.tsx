import { Loader2, Moon, PanelLeft, PanelRight, Sun } from 'lucide-react'
import type { Conversation, RunState } from '@/api/types'
import { formatCost, formatTokens } from '@/lib/format'
import { IconButton } from '@/components/ui/IconButton'
import { NotificationBell } from './NotificationBell'
import { RunHistoryPanel } from './RunHistoryPanel'

export function TopBar({
  conversation,
  theme,
  runState,
  onToggleTheme,
  sidebarOpen,
  workspaceOpen,
  onOpenSidebar,
  onToggleWorkspace,
  onOpenConversation,
}: {
  conversation: Conversation
  theme: 'light' | 'dark'
  runState?: RunState
  onToggleTheme: () => void
  sidebarOpen: boolean
  workspaceOpen: boolean
  onOpenSidebar: () => void
  onToggleWorkspace: () => void
  onOpenConversation: (conversationId: string) => void
}) {
  const usage = conversation.usage
  const tokens = (usage?.input_tokens ?? 0) + (usage?.output_tokens ?? 0)

  return (
    <header
      className="flex h-12 shrink-0 items-center gap-1 border-b border-border bg-bg px-2 sm:gap-2 sm:px-3"
      style={{ paddingTop: 'env(safe-area-inset-top)' }}
    >
      {!sidebarOpen && (
        <IconButton label="展开会话列表" onClick={onOpenSidebar}>
          <PanelLeft size={16} />
        </IconButton>
      )}
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-[14px] font-medium tracking-[-0.01em] text-text">
          {conversation.title}
        </h1>
        {runState?.active && (
          <span className="hidden text-[11px] leading-none text-text-3 sm:block" aria-live="polite">
            {runState.status === 'queued' ? '等待执行' : '正在执行任务'}
          </span>
        )}
      </div>
      {runState?.active && (
        <>
          <span
            className="inline-flex items-center rounded-full bg-surface-2 px-2 py-1 text-[12px] text-text-2 sm:hidden"
            aria-label={runState.status === 'queued' ? '排队中' : '运行中'}
          >
            <Loader2 size={12} className="animate-spin" />
          </span>
          <span className="hidden items-center gap-1.5 rounded-full border border-border bg-surface px-2.5 py-1 text-[12px] text-text-2 sm:inline-flex" aria-live="polite">
            <Loader2 size={12} className="animate-spin" />
            {runState.status === 'queued'
              ? runState.queue_position && runState.queue_position > 0
                ? `排队中 · 第 ${runState.queue_position} 位`
                : '排队中'
              : '运行中'}
          </span>
        </>
      )}
      {usage && usage.runs > 0 && (
        <span className="hidden items-center gap-1.5 border-l border-border pl-2 text-[12px] tabular-nums text-text-3 lg:inline-flex">
          <span>{formatTokens(tokens)} tokens</span>
          <span>·</span>
          <span>{formatCost(usage.cost_usd)}</span>
        </span>
      )}
      <RunHistoryPanel
        conversationId={conversation.id}
        runState={runState}
        onOpenConversation={onOpenConversation}
      />
      <NotificationBell onOpenConversation={onOpenConversation} />
      <IconButton
        label={theme === 'dark' ? '切换到亮色主题' : '切换到暗色主题'}
        onClick={onToggleTheme}
      >
        {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
      </IconButton>
      <IconButton
        label={workspaceOpen ? '收起工作区' : '展开工作区'}
        aria-pressed={workspaceOpen}
        active={workspaceOpen}
        onClick={onToggleWorkspace}
      >
        <PanelRight size={16} />
      </IconButton>
    </header>
  )
}

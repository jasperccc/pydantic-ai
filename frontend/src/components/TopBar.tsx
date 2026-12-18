import { PanelLeft, PanelRight } from 'lucide-react'
import type { Conversation } from '../lib/types'
import { cn, formatCost, formatTokens } from '../lib/utils'

export function TopBar({
  conversation,
  sidebarOpen,
  workspaceOpen,
  onOpenSidebar,
  onToggleWorkspace,
}: {
  conversation: Conversation
  sidebarOpen: boolean
  workspaceOpen: boolean
  onOpenSidebar: () => void
  onToggleWorkspace: () => void
}) {
  const usage = conversation.usage
  const tokens = (usage?.input_tokens ?? 0) + (usage?.output_tokens ?? 0)

  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b border-border bg-bg px-3">
      {!sidebarOpen && (
        <button
          type="button"
          onClick={onOpenSidebar}
          aria-label="展开会话列表"
          className="flex h-8 w-8 items-center justify-center rounded-lg text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text"
        >
          <PanelLeft size={16} />
        </button>
      )}
      <h1 className="min-w-0 flex-1 truncate text-[14px] font-medium tracking-[-0.01em]">{conversation.title}</h1>
      <span className="hidden items-center rounded-full border border-border bg-surface px-2.5 py-0.5 font-mono text-[12px] text-text-2 sm:inline-flex">
        {conversation.model.replace(/^deepseek:/, '')}
      </span>
      {usage && usage.runs > 0 && (
        <span className="hidden items-center gap-1.5 text-[12px] tabular-nums text-text-3 md:inline-flex">
          <span>{formatTokens(tokens)} tokens</span>
          <span>·</span>
          <span>{formatCost(usage.cost_usd)}</span>
        </span>
      )}
      <button
        type="button"
        onClick={onToggleWorkspace}
        aria-label={workspaceOpen ? '收起工作区' : '展开工作区'}
        aria-pressed={workspaceOpen}
        className={cn(
          'flex h-8 w-8 items-center justify-center rounded-lg transition-colors duration-150',
          workspaceOpen ? 'bg-surface-2 text-text' : 'text-text-2 hover:bg-surface-2 hover:text-text',
        )}
      >
        <PanelRight size={16} />
      </button>
    </header>
  )
}

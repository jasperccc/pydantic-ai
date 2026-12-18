import { Moon, PanelLeft, PanelRight, Sun } from 'lucide-react'
import type { Conversation } from '@/api/types'
import { formatCost, formatTokens } from '@/lib/format'
import { IconButton } from '@/components/ui/IconButton'

export function TopBar({
  conversation,
  theme,
  onToggleTheme,
  sidebarOpen,
  workspaceOpen,
  onOpenSidebar,
  onToggleWorkspace,
}: {
  conversation: Conversation
  theme: 'light' | 'dark'
  onToggleTheme: () => void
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
        <IconButton label="展开会话列表" onClick={onOpenSidebar}>
          <PanelLeft size={16} />
        </IconButton>
      )}
      <h1 className="min-w-0 flex-1 truncate text-[14px] font-medium tracking-[-0.01em]">{conversation.title}</h1>
      {usage && usage.runs > 0 && (
        <span className="hidden items-center gap-1.5 text-[12px] tabular-nums text-text-3 md:inline-flex">
          <span>{formatTokens(tokens)} tokens</span>
          <span>·</span>
          <span>{formatCost(usage.cost_usd)}</span>
        </span>
      )}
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

import { useEffect, useRef, useState } from 'react'
import { Bell, CheckCheck } from 'lucide-react'
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotifications,
} from '@/queries/useNotifications'
import { IconButton } from '@/components/ui/IconButton'

function formatTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  const now = new Date()
  const sameDay = d.toDateString() === now.toDateString()
  return sameDay
    ? d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' })
}

/** 顶栏通知铃铛：展示长任务完成/失败提醒，点击跳转到对应会话并标记已读。 */
export function NotificationBell({
  onOpenConversation,
}: {
  onOpenConversation: (conversationId: string) => void
}) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const { data } = useNotifications()
  const markRead = useMarkNotificationRead()
  const markAllRead = useMarkAllNotificationsRead()
  const items = data?.items ?? []
  const unread = data?.unread ?? 0

  useEffect(() => {
    if (!open) return
    const onPointerDown = (event: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false)
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  return (
    <div ref={rootRef} className="relative">
      <IconButton
        label={unread > 0 ? `通知（${unread} 条未读）` : '通知'}
        aria-expanded={open}
        active={open}
        onClick={() => setOpen((v) => !v)}
        className="relative"
      >
        <Bell size={16} />
        {unread > 0 && (
          <span className="absolute right-1 top-1 flex h-3.5 min-w-3.5 items-center justify-center rounded-full bg-accent px-0.5 text-[9px] font-medium leading-none text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </IconButton>

      {open && (
        <div className="fixed left-2 right-2 top-[calc(3.25rem+env(safe-area-inset-top))] z-40 overflow-hidden rounded-xl border border-border bg-bg shadow-[0_8px_30px_rgba(0,0,0,0.12)] sm:absolute sm:left-auto sm:right-0 sm:top-10 sm:w-[320px]">
          <div className="flex items-center justify-between border-b border-border px-3 py-2">
            <span className="text-[13px] font-medium text-text">通知</span>
            <button
              type="button"
              disabled={unread === 0 || markAllRead.isPending}
              onClick={() => markAllRead.mutate()}
              className="inline-flex items-center gap-1 rounded-md px-1.5 py-1 text-[12px] text-text-3 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-40"
            >
              <CheckCheck size={13} />
              全部已读
            </button>
          </div>
          {items.length === 0 ? (
            <div className="px-3 py-8 text-center text-[12.5px] text-text-3">暂无通知</div>
          ) : (
            <ul className="max-h-[60dvh] overflow-y-auto py-1 sm:max-h-[360px]">
              {items.map((n) => (
                <li key={n.id}>
                  <button
                    type="button"
                    onClick={() => {
                      if (!n.read_at) markRead.mutate(n.id)
                      if (n.conversation_id) onOpenConversation(n.conversation_id)
                      setOpen(false)
                    }}
                    className="flex w-full items-start gap-2 px-3 py-2.5 text-left transition-colors duration-150 hover:bg-surface-2 sm:py-2"
                  >
                    <span
                      className={
                        n.read_at
                          ? 'mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-transparent'
                          : 'mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent'
                      }
                    />
                    <span className="min-w-0 flex-1">
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-[13px] text-text">{n.title}</span>
                        <span className="shrink-0 text-[11px] text-text-3">
                          {formatTime(n.created_at)}
                        </span>
                      </span>
                      {n.body && (
                        <span className="mt-0.5 line-clamp-2 block text-[12px] text-text-2">
                          {n.body}
                        </span>
                      )}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

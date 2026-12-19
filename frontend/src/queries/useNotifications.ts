import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { notificationsApi } from '@/api/notifications'
import type { NotificationList } from '@/api/types'
import { queryKeys } from './keys'

export function useNotifications() {
  return useQuery({
    queryKey: queryKeys.notifications,
    queryFn: () => notificationsApi.list(),
    refetchInterval: 15_000,
    refetchOnWindowFocus: true,
  })
}

export function useMarkNotificationRead() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: (_data, id) => {
      queryClient.setQueryData<NotificationList>(queryKeys.notifications, (prev) => {
        if (!prev) return prev
        const target = prev.items.find((n) => n.id === id)
        if (!target || target.read_at) return prev
        return {
          items: prev.items.map((n) =>
            n.id === id ? { ...n, read_at: new Date().toISOString() } : n,
          ),
          unread: Math.max(0, prev.unread - 1),
        }
      })
    },
  })
}

export function useMarkAllNotificationsRead() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      queryClient.setQueryData<NotificationList>(queryKeys.notifications, (prev) =>
        prev
          ? {
              items: prev.items.map((n) =>
                n.read_at ? n : { ...n, read_at: new Date().toISOString() },
              ),
              unread: 0,
            }
          : prev,
      )
    },
  })
}

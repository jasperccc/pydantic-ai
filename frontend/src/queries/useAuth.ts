import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { authApi } from '@/api/auth'
import type { User } from '@/api/types'
import { dropAllChats } from '@/hooks/chatRegistry'
import { queryKeys } from './keys'

/**
 * 切换登录态时重置前端缓存。
 * 关键顺序：先把 me 写成最新值，让正在观察 me 的 AuthGate 立刻收到通知并切换界面，
 * 再移除其余缓存。不能反过来用 queryClient.clear()：clear() 会把 me 的 query 销毁，
 * 之后 setQueryData 建的是新 query，旧 observer 收不到通知，界面会停在原页面直到刷新。
 */
export function resetSessionCache(queryClient: QueryClient, user: User | null) {
  dropAllChats()
  queryClient.setQueryData<User | null>(queryKeys.me, user)
  const meHash = queryClient.defaultQueryOptions({ queryKey: queryKeys.me }).queryHash
  queryClient.removeQueries({ predicate: (query) => query.queryHash !== meHash })
}

export function useMe() {
  return useQuery({
    queryKey: queryKeys.me,
    queryFn: authApi.me,
    retry: false,
    staleTime: 60_000,
  })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ email, password }: { email: string; password: string }) =>
      authApi.login(email, password),
    onSuccess: (user) => resetSessionCache(queryClient, user),
  })
}

export function useRegister() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      email,
      password,
      displayName,
    }: {
      email: string
      password: string
      displayName?: string
    }) => authApi.register(email, password, displayName),
    onSuccess: (user) => resetSessionCache(queryClient, user),
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => authApi.logout(),
    onSuccess: () => resetSessionCache(queryClient, null),
  })
}

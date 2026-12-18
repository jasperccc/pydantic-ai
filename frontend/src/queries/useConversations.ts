import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import type { Conversation } from '@/api/types'
import { queryKeys } from './keys'

async function fetchConversations(): Promise<Conversation[]> {
  const list = await conversationsApi.list()
  if (list.length > 0) return list
  return [await conversationsApi.create()]
}

export function useConversations() {
  return useQuery({
    queryKey: queryKeys.conversations,
    queryFn: fetchConversations,
  })
}

export function useCreateConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: conversationsApi.create,
    onSuccess: (created) => {
      queryClient.setQueryData<Conversation[]>(queryKeys.conversations, (prev = []) => [
        created,
        ...prev.filter((c) => c.id !== created.id),
      ])
    },
  })
}

export function useDeleteConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => conversationsApi.remove(id),
    onSuccess: async (_data, id) => {
      const rest = (queryClient.getQueryData<Conversation[]>(queryKeys.conversations) ?? []).filter(
        (c) => c.id !== id,
      )
      queryClient.setQueryData(queryKeys.conversations, rest)
      queryClient.removeQueries({ queryKey: queryKeys.conversation(id) })
      queryClient.removeQueries({ queryKey: queryKeys.messages(id) })
      queryClient.removeQueries({ queryKey: queryKeys.files(id) })
      if (rest.length === 0) {
        const created = await conversationsApi.create()
        queryClient.setQueryData<Conversation[]>(queryKeys.conversations, [created])
      }
    },
  })
}

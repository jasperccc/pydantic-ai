import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import { errorMessage } from '@/api/client'
import type { Conversation } from '@/api/types'
import { dropChat } from '@/hooks/chatStore'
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

export function useUpdateConversationModel() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, model }: { id: string; model: string }) =>
      conversationsApi.updateModel(id, model),
    onSuccess: (updated) => {
      queryClient.setQueryData<Conversation>(queryKeys.conversation(updated.id), (prev) =>
        prev ? { ...prev, ...updated } : updated,
      )
      queryClient.setQueryData<Conversation[]>(queryKeys.conversations, (prev = []) =>
        prev.map((c) => (c.id === updated.id ? { ...c, ...updated } : c)),
      )
      void queryClient.invalidateQueries({ queryKey: queryKeys.conversation(updated.id) })
    },
  })
}

export function useDeleteConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => conversationsApi.remove(id),
    onSuccess: async (_data, id) => {
      dropChat(id)
      const rest = (queryClient.getQueryData<Conversation[]>(queryKeys.conversations) ?? []).filter(
        (c) => c.id !== id,
      )
      queryClient.setQueryData(queryKeys.conversations, rest)
      queryClient.removeQueries({ queryKey: queryKeys.conversation(id) })
      queryClient.removeQueries({ queryKey: queryKeys.messages(id) })
      queryClient.removeQueries({ queryKey: queryKeys.files(id) })
      queryClient.removeQueries({ queryKey: queryKeys.approvals(id) })
      if (rest.length === 0) {
        // 删掉了最后一个会话：补一个空会话，避免界面停在空列表
        try {
          const created = await conversationsApi.create()
          queryClient.setQueryData<Conversation[]>(queryKeys.conversations, [created])
        } catch (e) {
          throw new Error(`会话已删除，但新建会话失败：${errorMessage(e, '请稍后重试')}`)
        }
      }
    },
  })
}

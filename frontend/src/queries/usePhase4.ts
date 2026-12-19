import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import {
  evalsApi,
  feedbackApi,
  memoryApi,
  projectsApi,
  templatesApi,
  usageApi,
} from '@/api/phase4'
import type { Conversation, Project } from '@/api/types'
import { queryKeys } from './keys'

export function useProjects(archived: boolean) {
  return useQuery({
    queryKey: [...queryKeys.projects, archived],
    queryFn: () => projectsApi.list(archived),
  })
}

export function useArchiveProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, archived }: { id: string; archived: boolean }) =>
      projectsApi.setArchived(id, archived),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.projects }),
  })
}

export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ name, description }: { name: string; description?: string }) =>
      projectsApi.create(name, description),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.projects })
    },
  })
}

export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => projectsApi.remove(id),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: queryKeys.projectConversations(id) })
      queryClient.removeQueries({ queryKey: ['fileText'] })
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.projects }),
        queryClient.invalidateQueries({ queryKey: queryKeys.conversations }),
        queryClient.invalidateQueries({ queryKey: ['conversation'] }),
        queryClient.invalidateQueries({ queryKey: ['files'] }),
      ])
    },
  })
}

export function useProjectConversations(projectId: string | null) {
  return useQuery({
    queryKey: queryKeys.projectConversations(projectId ?? ''),
    queryFn: () => projectsApi.conversations(projectId as string),
    enabled: !!projectId,
  })
}

export function useCreateProjectConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (projectId: string) => conversationsApi.create(projectId),
    onSuccess: (created: Conversation) => {
      queryClient.setQueryData<Conversation[]>(queryKeys.conversations, (prev = []) => [
        created,
        ...prev.filter((c) => c.id !== created.id),
      ])
      void queryClient.invalidateQueries({ queryKey: queryKeys.projects })
    },
  })
}

export function useTemplates() {
  return useQuery({
    queryKey: queryKeys.templates,
    queryFn: templatesApi.list,
    staleTime: 5 * 60_000,
  })
}

export function useMemory() {
  return useQuery({ queryKey: queryKeys.memory, queryFn: memoryApi.list })
}

export function useDeleteMemory() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (path: string) => memoryApi.remove(path),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.memory })
    },
  })
}

export function useSubmitFeedback(conversationId: string) {
  return useMutation({
    mutationFn: ({
      messageId,
      rating,
    }: {
      messageId: string
      rating: 1 | -1
    }) => feedbackApi.submit(conversationId, messageId, rating),
  })
}

export function useMyUsage(days: number) {
  return useQuery({ queryKey: queryKeys.usageMe(days), queryFn: () => usageApi.me(days) })
}

export function useAdminOverview(days: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.adminOverview(days),
    queryFn: () => usageApi.overview(days),
    enabled,
  })
}

export function useEvals(enabled: boolean) {
  return useQuery({ queryKey: queryKeys.evals, queryFn: evalsApi.list, enabled })
}

export type { Project }

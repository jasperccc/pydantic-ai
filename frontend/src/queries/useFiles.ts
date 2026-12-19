import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { filesApi } from '@/api/files'
import { queryKeys } from './keys'

export function useFiles(conversationId: string | null) {
  return useQuery({
    queryKey: queryKeys.files(conversationId ?? 'none'),
    queryFn: () => filesApi.list(conversationId as string),
    enabled: Boolean(conversationId),
  })
}

export function useUploadFile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ conversationId, file }: { conversationId: string; file: File }) =>
      filesApi.upload(conversationId, file),
    onSuccess: (_row, { conversationId }) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.files(conversationId) })
    },
  })
}

export function useDeleteFile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ fileId }: { fileId: string; conversationId: string }) =>
      filesApi.remove(fileId),
    onSuccess: (_data, { conversationId }) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.files(conversationId) })
    },
  })
}

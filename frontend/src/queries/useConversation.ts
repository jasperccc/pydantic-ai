import { useQuery } from '@tanstack/react-query'
import { conversationsApi } from '@/api/conversations'
import { queryKeys } from './keys'

export function useConversation(id: string | null) {
  return useQuery({
    queryKey: queryKeys.conversation(id ?? 'none'),
    queryFn: () => conversationsApi.get(id as string),
    enabled: Boolean(id),
  })
}

import { useQuery } from '@tanstack/react-query'
import { approvalsApi } from '@/api/approvals'
import { queryKeys } from './keys'

export function usePendingApprovals(conversationId: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.approvals(conversationId),
    queryFn: () => approvalsApi.list(conversationId),
    enabled: enabled && !!conversationId,
    refetchInterval: enabled ? 10_000 : false,
    staleTime: 0,
  })
}

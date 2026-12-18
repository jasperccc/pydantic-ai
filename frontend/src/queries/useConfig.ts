import { useQuery } from '@tanstack/react-query'
import { configApi } from '@/api/config'
import { queryKeys } from './keys'

export function useConfig() {
  return useQuery({
    queryKey: queryKeys.config,
    queryFn: configApi.get,
    staleTime: Infinity,
  })
}

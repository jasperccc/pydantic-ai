import { useQuery } from '@tanstack/react-query'
import { fetchResource } from '@/api/client'
import { fileContentUrl } from '@/api/files'
import { queryKeys } from './keys'

export function useFileText(fileId: string) {
  return useQuery({
    queryKey: queryKeys.fileText(fileId),
    queryFn: async () => {
      const res = await fetchResource(fileContentUrl(fileId))
      return res.text()
    },
    staleTime: 30_000,
  })
}

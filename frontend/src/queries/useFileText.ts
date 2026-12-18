import { useQuery } from '@tanstack/react-query'
import { fileContentUrl } from '@/api/files'
import { queryKeys } from './keys'

export function useFileText(fileId: string) {
  return useQuery({
    queryKey: queryKeys.fileText(fileId),
    queryFn: async () => {
      const res = await fetch(fileContentUrl(fileId))
      if (!res.ok) throw new Error('文件读取失败')
      return res.text()
    },
    staleTime: 30_000,
  })
}

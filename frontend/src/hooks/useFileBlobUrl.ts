import { useEffect, useState } from 'react'
import { fetchResource } from '@/api/client'

type BlobState = {
  url: string | null
  loading: boolean
  error: Error | null
}

/**
 * 图片 / PDF 预览走这里拿 blob 地址：和普通接口一样经过 401 处理，会话过期时能切回登录页。
 */
export function useFileBlobUrl(url: string | null): BlobState {
  const [state, setState] = useState<BlobState>({
    url: null,
    loading: Boolean(url),
    error: null,
  })

  useEffect(() => {
    if (!url) {
      setState({ url: null, loading: false, error: null })
      return
    }
    let cancelled = false
    let objectUrl: string | null = null
    setState({ url: null, loading: true, error: null })
    fetchResource(url)
      .then((res) => res.blob())
      .then((blob) => {
        if (cancelled) return
        objectUrl = URL.createObjectURL(blob)
        setState({ url: objectUrl, loading: false, error: null })
      })
      .catch((e: unknown) => {
        if (cancelled) return
        setState({
          url: null,
          loading: false,
          error: e instanceof Error ? e : new Error('文件加载失败'),
        })
      })
    return () => {
      cancelled = true
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [url])

  return state
}

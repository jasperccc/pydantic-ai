import { useEffect, useState } from 'react'

/** 订阅媒体查询结果；SSR/首帧安全，窗口尺寸变化时自动更新。 */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return false
    return window.matchMedia(query).matches
  })

  useEffect(() => {
    if (!window.matchMedia) return
    const mql = window.matchMedia(query)
    const onChange = () => setMatches(mql.matches)
    onChange()
    mql.addEventListener('change', onChange)
    return () => mql.removeEventListener('change', onChange)
  }, [query])

  return matches
}

/** ≥1024px：桌面三栏布局 */
export function useIsDesktop(): boolean {
  return useMediaQuery('(min-width: 1024px)')
}

/** <768px：手机单列布局 */
export function useIsMobile(): boolean {
  return useMediaQuery('(max-width: 767px)')
}

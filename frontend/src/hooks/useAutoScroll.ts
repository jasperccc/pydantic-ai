import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * 消息列表的贴底滚动：用户手动往上翻（离底部超过 threshold）时停止自动跟随。
 */
export function useAutoScroll(dep: unknown, threshold = 80) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const [stick, setStick] = useState(true)

  const scrollToBottom = useCallback((behavior: ScrollBehavior = 'auto') => {
    const el = scrollRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior })
  }, [])

  useEffect(() => {
    if (stick) scrollToBottom()
  }, [dep, stick, scrollToBottom])

  const onScroll = useCallback(() => {
    const el = scrollRef.current
    if (!el) return
    setStick(el.scrollHeight - el.scrollTop - el.clientHeight < threshold)
  }, [threshold])

  const pinToBottom = useCallback(() => {
    setStick(true)
    scrollToBottom('smooth')
  }, [scrollToBottom])

  return { scrollRef, stick, setStick, onScroll, scrollToBottom, pinToBottom }
}

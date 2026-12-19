import { useEffect, useRef, useState } from 'react'
import { cn } from '@/lib/utils'

/** 与 CSS 中的滑出时长保持一致，用于退场动画结束后卸载 */
const EXIT_MS = 240

/**
 * 移动端/平板抽屉：遮罩 + 侧滑面板。
 * 桌面端不使用（由调用方按断点决定渲染内联栏还是抽屉）。
 *
 * 动效：打开时遮罩淡入、面板滑入；关闭时先播完退场动画再卸载，
 * 用 CSS transition 驱动（而非 keyframes），中途反向操作也能从当前位置平滑折返。
 */
export function Drawer({
  open,
  onClose,
  side = 'left',
  label,
  className,
  children,
}: {
  open: boolean
  onClose: () => void
  side?: 'left' | 'right'
  label: string
  className?: string
  children: React.ReactNode
}) {
  const onCloseRef = useRef(onClose)
  onCloseRef.current = onClose

  // mounted：是否还在 DOM 中；shown：是否处于「打开」视觉态（驱动 transition）
  const [mounted, setMounted] = useState(open)
  const [shown, setShown] = useState(false)

  useEffect(() => {
    if (open) {
      setMounted(true)
      return
    }
    if (!mounted) return
    setShown(false)
    const timer = window.setTimeout(() => setMounted(false), EXIT_MS)
    return () => window.clearTimeout(timer)
  }, [open, mounted])

  useEffect(() => {
    if (!mounted || !open) return
    let raf2 = 0
    const raf1 = window.requestAnimationFrame(() => {
      raf2 = window.requestAnimationFrame(() => setShown(true))
    })
    return () => {
      window.cancelAnimationFrame(raf1)
      window.cancelAnimationFrame(raf2)
    }
  }, [mounted, open])

  useEffect(() => {
    if (!open) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCloseRef.current()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.body.style.overflow = previousOverflow
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  if (!mounted) return null

  return (
    <div
      className="fixed inset-0 z-50"
      role="dialog"
      aria-modal="true"
      aria-label={label}
      aria-hidden={!open}
      inert={!open}
    >
      <div
        className={cn(
          'absolute inset-0 bg-black/35 transition-opacity duration-200 ease-out',
          shown ? 'opacity-100' : 'opacity-0',
        )}
        onClick={onClose}
        aria-hidden
      />
      <div
        className={cn(
          'absolute inset-y-0 flex flex-col bg-surface shadow-xl will-change-transform',
          'transition-transform duration-[240ms] ease-[cubic-bezier(0.2,0,0,1)]',
          side === 'left'
            ? cn('left-0 w-[86vw] max-w-[300px]', shown ? 'translate-x-0' : '-translate-x-full')
            : cn(
                'right-0 w-full sm:w-[420px] sm:max-w-[90vw]',
                shown ? 'translate-x-0' : 'translate-x-full',
              ),
          className,
        )}
        style={{
          paddingTop: 'env(safe-area-inset-top)',
          paddingBottom: 'env(safe-area-inset-bottom)',
        }}
      >
        {children}
      </div>
    </div>
  )
}

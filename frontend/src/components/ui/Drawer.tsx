import { useEffect, useRef } from 'react'
import { cn } from '@/lib/utils'

/**
 * 移动端/平板抽屉：遮罩 + 侧滑面板。
 * 桌面端不使用（由调用方按断点决定渲染内联栏还是抽屉）。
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

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label={label}>
      <div
        className="animate-fade-in absolute inset-0 bg-black/35"
        onClick={onClose}
        aria-hidden
      />
      <div
        className={cn(
          'absolute inset-y-0 flex flex-col bg-surface shadow-xl',
          side === 'left'
            ? 'animate-slide-in-left left-0 w-[86vw] max-w-[300px]'
            : 'animate-slide-in-right right-0 w-full sm:w-[420px] sm:max-w-[90vw]',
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

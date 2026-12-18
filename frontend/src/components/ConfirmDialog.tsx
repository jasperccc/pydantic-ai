import { useEffect } from 'react'

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = '删除',
  onConfirm,
  onCancel,
}: {
  open: boolean
  title: string
  description: string
  confirmLabel?: string
  onConfirm: () => void
  onCancel: () => void
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onCancel()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onCancel])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-black/25" onClick={onCancel} aria-hidden />
      <div className="relative w-full max-w-[360px] rounded-2xl border border-border bg-bg p-5 shadow-[0_12px_40px_rgba(0,0,0,0.12)]">
        <h2 className="text-[15px] font-medium">{title}</h2>
        <p className="mt-1.5 text-[13px] leading-relaxed text-text-2">{description}</p>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="h-8 rounded-lg border border-border bg-bg px-3 text-[13px] transition-colors duration-150 hover:bg-surface-2"
          >
            取消
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="h-8 rounded-lg bg-danger px-3.5 text-[13px] font-medium text-white transition-opacity duration-150 hover:opacity-90"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}

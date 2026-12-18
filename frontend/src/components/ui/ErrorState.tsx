import { Button } from './Button'

export function ErrorState({
  title,
  message,
  onRetry,
  retryLabel = '重试',
}: {
  title: string
  message: string
  onRetry?: () => void
  retryLabel?: string
}) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-2 px-6 text-center">
      <div className="text-[14px] font-medium">{title}</div>
      <div className="max-w-[420px] text-[13px] text-text-2">{message}</div>
      {onRetry && (
        <Button className="mt-2" onClick={onRetry}>
          {retryLabel}
        </Button>
      )}
    </div>
  )
}

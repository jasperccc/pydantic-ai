import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

export function IconButton({
  label,
  active = false,
  type = 'button',
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; active?: boolean }) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={cn(
        'flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text disabled:opacity-40 md:h-8 md:w-8',
        active && 'bg-surface-2 text-text',
        className,
      )}
      {...props}
    />
  )
}

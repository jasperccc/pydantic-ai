import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger'
type Size = 'sm' | 'md'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-text text-bg font-medium transition-opacity duration-150 hover:opacity-90',
  secondary: 'border border-border bg-bg text-text transition-colors duration-150 hover:bg-surface-2',
  ghost: 'text-text-2 transition-colors duration-150 hover:bg-surface-2 hover:text-text',
  danger: 'bg-danger text-white font-medium transition-opacity duration-150 hover:opacity-90',
}

const SIZES: Record<Size, string> = {
  sm: 'h-9 px-3 text-[12.5px] sm:h-7 sm:px-2.5 sm:text-[12px]',
  md: 'h-10 px-3.5 text-[13.5px] sm:h-8 sm:px-3 sm:text-[13px]',
}

export function Button({
  variant = 'secondary',
  size = 'md',
  type = 'button',
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }) {
  return (
    <button
      type={type}
      className={cn(
        'inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg disabled:opacity-50',
        VARIANTS[variant],
        SIZES[size],
        className,
      )}
      {...props}
    />
  )
}

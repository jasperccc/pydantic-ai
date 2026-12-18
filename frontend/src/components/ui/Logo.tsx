import { cn } from '@/lib/utils'

/**
 * 纸鸢的品牌标记：一只风筝，左翼（折面）用主色，右翼随文字颜色，尾巴是一根线。
 * 与 public/favicon.svg 同一套形状；favicon 额外垫了深色圆角底便于在标签页上辨认。
 */
export function Logo({ size = 28, className }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={cn('shrink-0', className)}
    >
      <path d="M19.5 1.8 L27.6 11.2 L19.5 20.6 Z" fill="currentColor" />
      <path d="M19.5 1.8 L11.4 11.2 L19.5 20.6 Z" fill="#2F6BFF" />
      <path
        d="M19.5 20.6 C19.2 23.4 15.4 23.8 15.2 26.4 C15 28.6 17.6 29 15.8 31.2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  )
}

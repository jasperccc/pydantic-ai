import { cn } from '@/lib/utils'

/**
 * Throughline's mark is an open route with a line passing through it. The
 * open contour suggests a workspace the agent can enter, while the accent
 * line keeps the idea of continuous progress at the center.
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
      <path
        d="M9 6.5 H20.5 C24.64 6.5 28 9.86 28 14 V18 C28 22.14 24.64 25.5 20.5 25.5 H9"
        fill="none"
        stroke="currentColor"
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M4 16 H28"
        fill="none"
        stroke="var(--accent)"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
    </svg>
  )
}

import { Streamdown } from 'streamdown/core'
import { cn } from '@/lib/utils'

export function Markdown({
  children,
  streaming,
  className,
}: {
  children: string
  streaming?: boolean
  className?: string
}) {
  return (
    <div className={cn('wb-markdown', className)}>
      <Streamdown mode={streaming ? 'streaming' : 'static'} parseIncompleteMarkdown>
        {children}
      </Streamdown>
    </div>
  )
}

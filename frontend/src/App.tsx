import { useEffect } from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Toaster } from 'sonner'
import { ApiError, errorMessage } from '@/api/client'
import { resetSessionCache, useMe } from '@/queries/useAuth'
import { useTheme } from '@/hooks/useTheme'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { AppShell } from '@/components/layout/AppShell'
import { AuthPage } from '@/components/auth/AuthPage'
import { ErrorState } from '@/components/ui/ErrorState'
import { Spinner } from '@/components/ui/Spinner'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => {
        if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false
        return failureCount < 1
      },
      refetchOnWindowFocus: false,
    },
  },
})

function AuthGate({ theme, onToggleTheme }: { theme: 'light' | 'dark'; onToggleTheme: () => void }) {
  const meQuery = useMe()

  useEffect(() => {
    const handleUnauthorized = () => resetSessionCache(queryClient, null)
    window.addEventListener('wb:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('wb:unauthorized', handleUnauthorized)
  }, [])

  if (meQuery.isPending) {
    return (
      <div className="flex h-full items-center justify-center gap-2 text-[13px] text-text-3">
        <Spinner />
        正在检查登录状态…
      </div>
    )
  }

  if (meQuery.isError) {
    return (
      <div className="h-full bg-bg text-text">
        <ErrorState
          title="无法连接服务"
          message={errorMessage(meQuery.error, '请确认后端已启动')}
          onRetry={() => void meQuery.refetch()}
        />
      </div>
    )
  }

  if (!meQuery.data) return <AuthPage theme={theme} onToggleTheme={onToggleTheme} />
  return <AppShell user={meQuery.data} theme={theme} onToggleTheme={onToggleTheme} />
}

export default function App() {
  const { theme, toggleTheme } = useTheme()
  return (
    <QueryClientProvider client={queryClient}>
      <ErrorBoundary>
        <AuthGate theme={theme} onToggleTheme={toggleTheme} />
      </ErrorBoundary>
      <Toaster position="top-center" toastOptions={{ style: { fontSize: '13px' } }} />
    </QueryClientProvider>
  )
}

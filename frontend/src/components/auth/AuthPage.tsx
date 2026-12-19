import { useState, type FormEvent } from 'react'
import { CircleAlert, Eye, EyeOff, Moon, Sun } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { APP_NAME, APP_TAGLINE } from '@/lib/brand'
import { useLogin, useRegister } from '@/queries/useAuth'
import { Button } from '@/components/ui/Button'
import { IconButton } from '@/components/ui/IconButton'
import { Logo } from '@/components/ui/Logo'
import { Spinner } from '@/components/ui/Spinner'

type Mode = 'login' | 'register'

const INPUT_CLASS =
  'h-11 w-full rounded-lg border border-border bg-bg px-3 text-[16px] text-text placeholder:text-text-3 transition-colors duration-150 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15 sm:h-9 sm:text-[13px]'

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function AuthPage({
  theme,
  onToggleTheme,
}: {
  theme: 'light' | 'dark'
  onToggleTheme: () => void
}) {
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const login = useLogin()
  const register = useRegister()
  const pending = login.isPending || register.isPending
  const isRegister = mode === 'register'

  const clearError = () => {
    if (error) setError(null)
  }

  const switchMode = () => {
    if (pending) return
    setMode((m) => (m === 'login' ? 'register' : 'login'))
    setPassword('')
    setShowPassword(false)
    setError(null)
  }

  const validate = (): string | null => {
    const trimmedEmail = email.trim()
    if (!trimmedEmail) return '请输入邮箱'
    if (!EMAIL_PATTERN.test(trimmedEmail)) return '邮箱格式不正确，例如 you@example.com'
    if (!password) return '请输入密码'
    if (isRegister && password.length < 8) return '密码至少需要 8 位'
    if (isRegister && displayName.trim().length > 50) return '显示名称最多 50 个字'
    return null
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (pending) return
    const problem = validate()
    if (problem) {
      setError(problem)
      return
    }
    setError(null)
    const onError = (e: unknown) => setError(errorMessage(e, '操作失败，请稍后重试'))
    if (isRegister) {
      register.mutate(
        { email: email.trim(), password, displayName: displayName.trim() || undefined },
        { onError },
      )
    } else {
      login.mutate({ email: email.trim(), password }, { onError })
    }
  }

  return (
    <div className="relative flex min-h-dvh items-center justify-center bg-surface px-4 py-8 sm:px-6 sm:py-10">
      <div
        className="absolute right-3 top-3 sm:right-4 sm:top-4"
        style={{ paddingTop: 'env(safe-area-inset-top)' }}
      >
        <IconButton
          label={theme === 'dark' ? '切换到亮色主题' : '切换到暗色主题'}
          onClick={onToggleTheme}
          className="text-text-3"
        >
          {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
        </IconButton>
      </div>

      <div className="w-full max-w-[380px]">
        <div className="mb-5 flex items-center gap-2.5 sm:mb-6">
          <Logo size={36} />
          <div>
            <div className="text-[15px] font-medium tracking-[-0.01em]">{APP_NAME}</div>
            <div className="text-[12px] text-text-3">{APP_TAGLINE}</div>
          </div>
        </div>

        <div className="rounded-xl border border-border bg-bg p-4 sm:p-6">
          <h1 className="text-[18px] font-medium tracking-[-0.01em]">
            {isRegister ? '创建账号' : '登录'}
          </h1>
          <p className="mt-1 text-[13px] text-text-2">
            {isRegister ? '注册后即可开始使用，账号之间的会话与文件相互隔离。' : '登录后继续你的会话与产物。'}
          </p>

          <form className="mt-5 space-y-3.5" onSubmit={handleSubmit} noValidate>
            {isRegister && (
              <label className="block">
                <span className="mb-1.5 block text-[12.5px] text-text-2">
                  显示名称 <span className="text-text-3">（选填）</span>
                </span>
                <input
                  className={INPUT_CLASS}
                  name="displayName"
                  autoComplete="nickname"
                  maxLength={50}
                  value={displayName}
                  onChange={(e) => {
                    setDisplayName(e.target.value)
                    clearError()
                  }}
                  placeholder="怎么称呼你"
                />
              </label>
            )}

            <label className="block">
              <span className="mb-1.5 block text-[12.5px] text-text-2">邮箱</span>
              <input
                className={INPUT_CLASS}
                type="email"
                name="email"
                autoComplete="email"
                autoFocus
                required
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value)
                  clearError()
                }}
                placeholder="you@example.com"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-[12.5px] text-text-2">密码</span>
              <div className="relative">
                <input
                  className={`${INPUT_CLASS} pr-11 sm:pr-10`}
                  type={showPassword ? 'text' : 'password'}
                  name="password"
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  required
                  minLength={isRegister ? 8 : 1}
                  value={password}
                  onChange={(e) => {
                    setPassword(e.target.value)
                    clearError()
                  }}
                  placeholder={isRegister ? '至少 8 位' : '输入密码'}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? '隐藏密码' : '显示密码'}
                  title={showPassword ? '隐藏密码' : '显示密码'}
                  className="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-md text-text-3 transition-colors duration-150 hover:bg-surface-2 hover:text-text-2 sm:right-2 sm:h-6 sm:w-6"
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </label>

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[12.5px] text-danger"
              >
                <CircleAlert size={14} className="mt-0.5 shrink-0" />
                <span className="min-w-0 flex-1 break-words">{error}</span>
              </div>
            )}

            <Button type="submit" variant="primary" disabled={pending} className="h-11 w-full gap-2 sm:h-9">
              {pending && <Spinner size={14} />}
              {isRegister ? '注册并登录' : '登录'}
            </Button>
          </form>

          <div className="mt-4 text-center text-[13px] text-text-2">
            {isRegister ? '已经有账号？' : '还没有账号？'}
            <button
              type="button"
              onClick={switchMode}
              disabled={pending}
              className="ml-1 font-medium text-accent hover:underline disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isRegister ? '去登录' : '注册一个'}
            </button>
          </div>
        </div>

        <p className="mt-4 text-center text-[12px] text-text-3">
          每个账号的会话、文件与产物仅自己可见
        </p>
      </div>
    </div>
  )
}

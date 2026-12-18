import { useState, type FormEvent } from 'react'
import { CircleAlert } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { useLogin, useRegister } from '@/queries/useAuth'
import { Button } from '@/components/ui/Button'
import { Spinner } from '@/components/ui/Spinner'

type Mode = 'login' | 'register'

const INPUT_CLASS =
  'h-9 w-full rounded-lg border border-border bg-bg px-3 text-[13px] text-text placeholder:text-text-3 transition-colors duration-150 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15'

export function AuthPage() {
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [error, setError] = useState<string | null>(null)

  const login = useLogin()
  const register = useRegister()
  const pending = login.isPending || register.isPending

  const switchMode = () => {
    setMode((m) => (m === 'login' ? 'register' : 'login'))
    setError(null)
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (pending) return
    setError(null)
    const onError = (e: unknown) => setError(errorMessage(e, '操作失败，请稍后重试'))
    if (mode === 'login') {
      login.mutate({ email: email.trim(), password }, { onError })
    } else {
      register.mutate(
        { email: email.trim(), password, displayName: displayName.trim() || undefined },
        { onError },
      )
    }
  }

  const isRegister = mode === 'register'

  return (
    <div className="flex min-h-full items-center justify-center bg-surface px-6 py-10">
      <div className="w-full max-w-[380px]">
        <div className="mb-6 flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-text text-[14px] font-medium text-bg">
            工
          </div>
          <div>
            <div className="text-[15px] font-medium tracking-[-0.01em]">工作台</div>
            <div className="text-[12px] text-text-3">对话式通用任务工作台</div>
          </div>
        </div>

        <div className="rounded-xl border border-border bg-bg p-6">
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
                  onChange={(e) => setDisplayName(e.target.value)}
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
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
              />
            </label>

            <label className="block">
              <span className="mb-1.5 block text-[12.5px] text-text-2">密码</span>
              <input
                className={INPUT_CLASS}
                type="password"
                name="password"
                autoComplete={isRegister ? 'new-password' : 'current-password'}
                required
                minLength={isRegister ? 8 : 1}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder={isRegister ? '至少 8 位' : '输入密码'}
              />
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

            <Button
              type="submit"
              variant="primary"
              disabled={pending}
              className="h-9 w-full gap-2"
            >
              {pending && <Spinner size={14} />}
              {isRegister ? '注册并登录' : '登录'}
            </Button>
          </form>

          <div className="mt-4 text-center text-[13px] text-text-2">
            {isRegister ? '已经有账号？' : '还没有账号？'}
            <button
              type="button"
              onClick={switchMode}
              className="ml-1 font-medium text-accent hover:underline"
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

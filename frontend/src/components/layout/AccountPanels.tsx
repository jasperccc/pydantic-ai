import { useEffect, useState } from 'react'
import { FolderPlus, Loader2, Trash2, X } from 'lucide-react'
import { toast } from 'sonner'
import { errorMessage } from '@/api/client'
import type { Project, User } from '@/api/types'
import { formatCost, formatDuration, formatTokens } from '@/lib/format'
import {
  useAdminOverview,
  useArchiveProject,
  useCreateProject,
  useCreateProjectConversation,
  useDeleteMemory,
  useDeleteProject,
  useEvals,
  useMemory,
  useMyUsage,
  useProjectConversations,
  useProjects,
} from '@/queries/usePhase4'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { IconButton } from '@/components/ui/IconButton'
import { Spinner } from '@/components/ui/Spinner'

export type PanelKind = 'projects' | 'memory' | 'usage'

const TITLES: Record<PanelKind, string> = {
  projects: '项目',
  memory: '记忆',
  usage: '用量',
}

function PanelShell({
  title,
  onClose,
  children,
}: {
  title: string
  onClose: () => void
  children: React.ReactNode
}) {
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/30 sm:items-center sm:p-4"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="flex max-h-[92dvh] w-full flex-col overflow-hidden rounded-t-2xl border border-border bg-bg shadow-xl sm:h-auto sm:max-h-[82vh] sm:max-w-[720px] sm:rounded-2xl"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}
      >
        <div className="flex h-12 shrink-0 items-center justify-between border-b border-border px-3 sm:px-4">
          <h2 className="min-w-0 truncate text-[14px] font-medium">{title}</h2>
          <IconButton label="关闭" onClick={onClose}>
            <X size={16} />
          </IconButton>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-3 sm:p-4">
          {children}
        </div>
      </div>
    </div>
  )
}

function ProjectsPanel({
  onOpenConversation,
  onClose,
}: {
  onOpenConversation: (id: string) => void
  onClose: () => void
}) {
  const [archived, setArchived] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<Project | null>(null)
  const { data: projects = [], isPending, isError, refetch } = useProjects(archived)
  const archiveProject = useArchiveProject()
  const createProject = useCreateProject()
  const deleteProject = useDeleteProject()
  const createConversation = useCreateProjectConversation()
  const [name, setName] = useState('')
  const [expanded, setExpanded] = useState<string | null>(null)
  const conversations = useProjectConversations(expanded)
  const busy = archiveProject.isPending || deleteProject.isPending || createConversation.isPending

  const toggleArchive = (project: Project) => {
    archiveProject.mutate(
      { id: project.id, archived: !archived },
      {
        onSuccess: () => {
          setExpanded(null)
          toast.success(archived ? '项目已恢复' : '项目已归档，可在「已归档」中恢复')
        },
        onError: (e) => toast.error(errorMessage(e, '更新项目失败，请重试')),
      },
    )
  }

  const confirmDelete = () => {
    if (!pendingDelete || busy) return
    deleteProject.mutate(pendingDelete.id, {
      onSuccess: () => {
        setExpanded(null)
        toast.success('项目与共享文件已删除，聊天记录已保留')
      },
      onError: (e) => toast.error(errorMessage(e, '删除项目失败，请重试')),
    })
    setPendingDelete(null)
  }

  const submit = () => {
    const clean = name.trim()
    if (!clean || createProject.isPending) return
    createProject.mutate(
      { name: clean },
      {
        onSuccess: () => {
          setName('')
          toast.success('项目已创建')
        },
        onError: (e) => toast.error(errorMessage(e, '创建项目失败')),
      },
    )
  }

  return (
    <PanelShell title={TITLES.projects} onClose={onClose}>
      <div className="mb-3 flex gap-1" role="group" aria-label="项目状态">
        {[false, true].map((value) => (
          <Button
            key={String(value)}
            size="sm"
            variant="ghost"
            aria-pressed={archived === value}
            className="aria-pressed:bg-surface-2 aria-pressed:font-medium aria-pressed:text-text"
            onClick={() => {
              setExpanded(null)
              setArchived(value)
            }}
          >
            {value ? '已归档' : '使用中'}
          </Button>
        ))}
      </div>
      <p className="mb-3 text-[13px] leading-relaxed text-text-2">
        {archived
          ? '会话和共享文件仍可使用。恢复项目后可以新建会话。'
          : '同一项目内的会话共享输入文件和产物。归档会保留会话和文件。'}
      </p>
      {!archived && (
        <form
          className="mb-4 flex gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            submit()
          }}
        >
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            name="projectName"
            aria-label="新项目名称"
            autoComplete="off"
            maxLength={80}
            placeholder="项目名称，例如 Q4 销售分析…"
            className="h-11 min-w-0 flex-1 rounded-lg border border-border bg-bg px-2.5 text-[16px] outline-none focus:border-accent focus:ring-2 focus:ring-accent/15 sm:h-8 sm:text-[13px]"
          />
          <Button type="submit" variant="primary" disabled={!name.trim() || createProject.isPending}>
            <FolderPlus size={14} aria-hidden="true" />
            创建
          </Button>
        </form>
      )}

      {isError ? (
        <Button variant="ghost" onClick={() => void refetch()}>项目加载失败，点击重试</Button>
      ) : isPending ? (
        <div className="flex items-center gap-2 py-6 text-[13px] text-text-3">
          <Spinner size={14} /> 加载中…
        </div>
      ) : projects.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border px-4 py-8 text-center text-[13px] text-text-3">
          {archived ? '还没有已归档的项目。' : '还没有项目。输入名称即可创建。'}
        </div>
      ) : (
        <ul className="space-y-2">
          {projects.map((project) => (
            <li key={project.id} className="rounded-xl border border-border">
              <div className="flex items-center gap-1.5 px-3 py-2.5 sm:gap-2">
                <button
                  type="button"
                  aria-expanded={expanded === project.id}
                  onClick={() => setExpanded(expanded === project.id ? null : project.id)}
                  className="min-w-0 flex-1 text-left"
                >
                  <div className="truncate text-[13px] font-medium text-text">{project.name}</div>
                  <div className="mt-0.5 text-[12px] text-text-3">
                    {project.conversation_count ?? 0} 个会话
                    {project.description ? ` · ${project.description}` : ''}
                  </div>
                </button>
                {!archived && (
                  <Button
                    size="sm"
                    disabled={busy}
                    onClick={() =>
                      createConversation.mutate(project.id, {
                        onSuccess: (created) => {
                          onOpenConversation(created.id)
                          onClose()
                        },
                        onError: (e) => toast.error(errorMessage(e, '新建项目会话失败')),
                      })
                    }
                  >
                    新建会话
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="ghost"
                  disabled={busy}
                  onClick={() => toggleArchive(project)}
                >
                  {archived ? '恢复' : '归档'}
                </Button>
                {archived && (
                  <IconButton
                    label={`永久删除项目 ${project.name}`}
                    className="hover:text-danger"
                    disabled={busy}
                    onClick={() => setPendingDelete(project)}
                  >
                    <Trash2 size={15} aria-hidden="true" />
                  </IconButton>
                )}
              </div>
              {expanded === project.id && (
                <div className="border-t border-border px-3 py-2">
                  {conversations.isPending ? (
                    <Spinner size={14} />
                  ) : conversations.isError ? (
                    <Button variant="ghost" onClick={() => void conversations.refetch()}>
                      会话加载失败，点击重试
                    </Button>
                  ) : conversations.data.length === 0 ? (
                    <div className="text-[12px] text-text-3">项目里还没有会话。</div>
                  ) : (
                    <ul className="space-y-0.5">
                      {conversations.data.map((c) => (
                        <li key={c.id}>
                          <button
                            type="button"
                            onClick={() => {
                              onOpenConversation(c.id)
                              onClose()
                            }}
                            className="w-full truncate rounded-md px-2 py-1.5 text-left text-[12.5px] text-text-2 hover:bg-surface-2 hover:text-text"
                          >
                            {c.title}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={pendingDelete !== null}
        title="永久删除项目和共享文件？"
        description={`「${pendingDelete?.name}」的所有输入文件、产物和其他工作区文件都会永久删除，无法恢复。聊天记录和账号记忆会保留。请先备份重要文件。`}
        confirmLabel="永久删除"
        onCancel={() => setPendingDelete(null)}
        onConfirm={confirmDelete}
      />
    </PanelShell>
  )
}

function MemoryPanel({ onClose }: { onClose: () => void }) {
  const { data: files = [], isPending } = useMemory()
  const deleteMemory = useDeleteMemory()
  const [pending, setPending] = useState<string | null>(null)

  return (
    <PanelShell title="记忆（Agent 跨会话记住的偏好）" onClose={onClose}>
      <p className="mb-3 text-[12.5px] leading-relaxed text-text-3">
        对话中你明确说过的偏好（例如称呼、输出风格、常做的工作）会被记住，下次新会话自动生效。删除会话不会清除账号记忆，可以在这里逐条删除。
      </p>
      {isPending ? (
        <div className="flex items-center gap-2 py-6 text-[13px] text-text-3">
          <Spinner size={14} /> 加载中…
        </div>
      ) : files.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border px-4 py-8 text-center text-[13px] text-text-3">
          还没有记住任何内容。可以在对话里说「记住：以后回答先给结论」试试。
        </div>
      ) : (
        <ul className="space-y-2">
          {files.map((file) => (
            <li key={file.path} className="rounded-xl border border-border p-3">
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <span className="truncate text-[12.5px] font-medium text-text-2">{file.name}</span>
                <button
                  type="button"
                  disabled={deleteMemory.isPending}
                  onClick={() => setPending(file.path)}
                  className="inline-flex items-center gap-1 rounded-md px-2.5 py-2 text-[12px] text-text-3 hover:bg-surface-2 hover:text-danger sm:py-1"
                >
                  <Trash2 size={12} /> 删除
                </button>
              </div>
              <pre className="max-h-[220px] overflow-auto whitespace-pre-wrap break-words font-sans text-[12.5px] leading-relaxed text-text-2">
                {file.content}
              </pre>
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={pending !== null}
        title="删除这条账号记忆？"
        description="删除后，新会话将不再使用这条记忆。已有聊天记录会保留。"
        onCancel={() => setPending(null)}
        onConfirm={() => {
          if (!pending) return
          deleteMemory.mutate(pending, {
            onSuccess: () => toast.success('已删除这条记忆'),
            onError: (e) => toast.error(errorMessage(e, '删除失败，请重试')),
          })
          setPending(null)
        }}
      />
    </PanelShell>
  )
}

function StatCard({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-border bg-surface px-3 py-2.5">
      <div className="text-[12px] text-text-3">{label}</div>
      <div className="mt-0.5 text-[16px] font-medium tabular-nums text-text">{value}</div>
      {hint && <div className="mt-0.5 text-[11.5px] text-text-3">{hint}</div>}
    </div>
  )
}

function UsagePanel({ user, onClose }: { user: User; onClose: () => void }) {
  const [days, setDays] = useState(30)
  const isAdmin = !!user.is_admin
  const { data: me, isPending } = useMyUsage(days)
  const { data: overview } = useAdminOverview(days, isAdmin)
  const { data: evals = [] } = useEvals(isAdmin)

  const totals = me?.totals
  const successRate = totals && totals.runs > 0 ? totals.succeeded / totals.runs : 0

  return (
    <PanelShell title={TITLES.usage} onClose={onClose}>
      <div className="mb-4 flex items-center gap-2">
        {[7, 30, 90].map((d) => (
          <button
            key={d}
            type="button"
            onClick={() => setDays(d)}
            className={`rounded-md px-3 py-2 text-[12px] transition-colors sm:px-2.5 sm:py-1 ${
              days === d ? 'bg-surface-2 font-medium text-text' : 'text-text-3 hover:text-text'
            }`}
          >
            近 {d} 天
          </button>
        ))}
        {me && (
          <span className="ml-auto text-[12px] text-text-3">
            每日预算 {formatCost(me.daily_budget_usd)}
          </span>
        )}
      </div>

      {isPending || !me ? (
        <div className="flex items-center gap-2 py-6 text-[13px] text-text-3">
          <Spinner size={14} /> 加载中…
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <StatCard label="运行次数" value={String(me.totals.runs)} hint={`成功 ${me.totals.succeeded}`} />
            <StatCard label="总费用" value={formatCost(me.totals.cost_usd)} />
            <StatCard
              label="Tokens"
              value={formatTokens(me.totals.input_tokens + me.totals.output_tokens)}
              hint={`入 ${formatTokens(me.totals.input_tokens)} / 出 ${formatTokens(me.totals.output_tokens)}`}
            />
            <StatCard
              label="平均耗时"
              value={formatDuration(Math.round(me.totals.avg_duration_ms))}
              hint={`成功率 ${(successRate * 100).toFixed(0)}%`}
            />
          </div>

          {me.breakdown.length > 0 && (
            <div className="mt-5">
              <h3 className="mb-2 text-[13px] font-medium">按模型 / 提示词版本</h3>
              <div className="overflow-x-auto rounded-xl border border-border">
                <table className="w-full min-w-[480px] text-left text-[12.5px]">
                  <thead className="bg-surface text-text-3">
                    <tr>
                      <th className="px-3 py-2 font-normal">模型</th>
                      <th className="px-3 py-2 font-normal">提示词</th>
                      <th className="px-3 py-2 font-normal">次数</th>
                      <th className="px-3 py-2 font-normal">平均成本</th>
                      <th className="px-3 py-2 font-normal">平均耗时</th>
                    </tr>
                  </thead>
                  <tbody>
                    {me.breakdown.map((row) => (
                      <tr key={`${row.model}-${row.prompt_version}`} className="border-t border-border">
                        <td className="px-3 py-2">{row.model}</td>
                        <td className="px-3 py-2">{row.prompt_version}</td>
                        <td className="px-3 py-2 tabular-nums">
                          {row.runs}（成功 {row.succeeded}）
                        </td>
                        <td className="px-3 py-2 tabular-nums">{formatCost(row.avg_cost_usd)}</td>
                        <td className="px-3 py-2 tabular-nums">
                          {formatDuration(Math.round(row.avg_duration_ms))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {me.daily.length > 0 && (
            <div className="mt-5">
              <h3 className="mb-2 text-[13px] font-medium">每日用量</h3>
              <ul className="space-y-1">
                {me.daily.map((d) => (
                  <li
                    key={d.day}
                    className="flex items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] odd:bg-surface"
                  >
                    <span className="text-text-2">{d.day}</span>
                    <span className="tabular-nums text-text-3">
                      {d.runs} 次 · {formatTokens(d.tokens)} tokens · {formatCost(d.cost_usd)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}

      {isAdmin && overview && (
        <div className="mt-7 border-t border-border pt-5">
          <h3 className="mb-2 text-[13px] font-medium">平台总览（管理员）</h3>
          {overview.alerts.length > 0 && (
            <ul className="mb-3 space-y-1">
              {overview.alerts.map((alert) => (
                <li
                  key={alert}
                  className="rounded-lg border border-danger/30 bg-danger/5 px-3 py-2 text-[12.5px] text-danger"
                >
                  {alert}
                </li>
              ))}
            </ul>
          )}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <StatCard label="活跃用户" value={`${overview.totals.active_users} / ${overview.totals.users}`} />
            <StatCard label="总运行" value={String(overview.totals.runs)} hint={`成功 ${overview.totals.succeeded}`} />
            <StatCard label="平台费用" value={formatCost(overview.totals.cost_usd)} />
            <StatCard
              label="平均耗时"
              value={formatDuration(Math.round(overview.totals.avg_duration_ms))}
            />
          </div>
          {overview.top_users.length > 0 && (
            <div className="mt-4">
              <h4 className="mb-1.5 text-[12.5px] font-medium text-text-2">花费最高的用户</h4>
              <ul className="space-y-1">
                {overview.top_users.map((u) => (
                  <li
                    key={u.user_id}
                    className="flex items-center justify-between rounded-lg px-2 py-1.5 text-[12.5px] odd:bg-surface"
                  >
                    <span className="truncate text-text-2">{u.display_name || u.email || u.user_id}</span>
                    <span className="shrink-0 tabular-nums text-text-3">
                      {u.runs} 次 · {formatCost(u.cost_usd)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {evals.length > 0 && (
            <div className="mt-4">
              <h4 className="mb-1.5 text-[12.5px] font-medium text-text-2">评测回归记录</h4>
              <div className="overflow-x-auto rounded-xl border border-border">
                <table className="w-full min-w-[520px] text-left text-[12.5px]">
                  <thead className="bg-surface text-text-3">
                    <tr>
                      <th className="px-3 py-2 font-normal">标签</th>
                      <th className="px-3 py-2 font-normal">模型 / 提示词</th>
                      <th className="px-3 py-2 font-normal">通过</th>
                      <th className="px-3 py-2 font-normal">平均成本</th>
                      <th className="px-3 py-2 font-normal">平均耗时</th>
                    </tr>
                  </thead>
                  <tbody>
                    {evals.map((e) => (
                      <tr key={e.id} className="border-t border-border">
                        <td className="px-3 py-2">{e.label}</td>
                        <td className="px-3 py-2">
                          {e.model ?? '—'} / {e.prompt_version ?? '—'}
                        </td>
                        <td className="px-3 py-2 tabular-nums">
                          {e.passed}/{e.cases}（{(e.score * 100).toFixed(0)}%）
                        </td>
                        <td className="px-3 py-2 tabular-nums">{formatCost(e.avg_cost_usd)}</td>
                        <td className="px-3 py-2 tabular-nums">
                          {formatDuration(Math.round(e.avg_duration_ms))}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
      {isAdmin && !overview && (
        <div className="mt-4 flex items-center gap-2 text-[12px] text-text-3">
          <Loader2 size={12} className="animate-spin" /> 加载平台总览…
        </div>
      )}
    </PanelShell>
  )
}

export function AccountPanel({
  kind,
  user,
  onClose,
  onOpenConversation,
}: {
  kind: PanelKind
  user: User
  onClose: () => void
  onOpenConversation: (id: string) => void
}) {
  if (kind === 'projects') {
    return <ProjectsPanel onClose={onClose} onOpenConversation={onOpenConversation} />
  }
  if (kind === 'memory') return <MemoryPanel onClose={onClose} />
  return <UsagePanel user={user} onClose={onClose} />
}

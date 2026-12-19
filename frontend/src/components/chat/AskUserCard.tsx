import { useEffect, useMemo, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { MessageCircleQuestion } from 'lucide-react'
import { errorMessage } from '@/api/client'
import { conversationsApi } from '@/api/conversations'
import type { PendingQuestion } from '@/api/types'
import { cn } from '@/lib/utils'
import { queryKeys } from '@/queries/keys'
import { Button } from '@/components/ui/Button'

/** Agent 用 AskUser 发起的选择题卡片：选好后提交，等待中的 run 会带着答案继续执行。 */
export function AskUserCard({
  conversationId,
  question,
}: {
  conversationId: string
  question: PendingQuestion
}) {
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<Record<string, string[]>>({})
  const [custom, setCustom] = useState<Record<string, string>>({})
  const [submitting, setSubmitting] = useState<'answer' | 'skip' | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setSelected({})
    setCustom({})
    setError(null)
    setSubmitting(null)
  }, [question.request_id])

  const answers = useMemo(
    () =>
      question.questions.map((q) => {
        const text = (custom[q.header] ?? '').trim()
        if (text) return { header: q.header, selected: [], custom_answer: text }
        return { header: q.header, selected: selected[q.header] ?? [], custom_answer: null }
      }),
    [question.questions, selected, custom],
  )
  const complete = answers.every((a) => (a.custom_answer && a.custom_answer.length > 0) || a.selected.length > 0)

  const submit = async (cancelled: boolean) => {
    if (submitting) return
    if (!cancelled && !complete) return
    setSubmitting(cancelled ? 'skip' : 'answer')
    setError(null)
    try {
      await conversationsApi.answerQuestion(conversationId, {
        request_id: question.request_id,
        answers: cancelled ? [] : answers,
        cancelled,
      })
      void queryClient.invalidateQueries({ queryKey: queryKeys.runState(conversationId) })
    } catch (e) {
      setError(errorMessage(e, '提交回答失败'))
    } finally {
      setSubmitting(null)
    }
  }

  const toggle = (qHeader: string, label: string, multi: boolean) => {
    setCustom((prev) => ({ ...prev, [qHeader]: '' }))
    setSelected((prev) => {
      const current = prev[qHeader] ?? []
      if (multi) {
        return {
          ...prev,
          [qHeader]: current.includes(label)
            ? current.filter((l) => l !== label)
            : [...current, label],
        }
      }
      return { ...prev, [qHeader]: [label] }
    })
  }

  return (
    <div className="mx-auto mb-2 w-full max-w-[760px] px-3 sm:mb-3 sm:px-6">
      <div className="rounded-xl border border-accent/30 bg-accent-soft/40 p-3 sm:p-3.5">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <MessageCircleQuestion size={16} className="shrink-0 text-accent" />
          <span className="text-[13.5px] font-medium">Agent 想请你做个选择</span>
          <span className="ml-auto text-[12px] text-text-3">回答后任务会继续</span>
        </div>

        <div className="mt-3 space-y-3.5">
          {question.questions.map((q) => (
            <div key={q.header}>
              <div className="text-[12px] font-medium text-text-3">{q.header}</div>
              <div className="mt-0.5 text-[13.5px] text-text">{q.question}</div>
              {q.multi_select && <div className="mt-0.5 text-[12px] text-text-3">可多选</div>}
              <div className="mt-2 flex flex-col gap-1.5">
                {q.options.map((opt) => {
                  const active = (selected[q.header] ?? []).includes(opt.label)
                  return (
                    <button
                      key={opt.label}
                      type="button"
                      disabled={submitting !== null}
                      aria-pressed={active}
                      onClick={() => toggle(q.header, opt.label, q.multi_select)}
                      className={cn(
                        'rounded-lg border px-3 py-2.5 text-left transition-colors duration-150 disabled:opacity-60 sm:py-2',
                        active
                          ? 'border-accent bg-accent-soft text-text'
                          : 'border-border bg-bg text-text hover:bg-surface-2',
                      )}
                    >
                      <div className="text-[13px] font-medium">{opt.label}</div>
                      {opt.description && (
                        <div className="mt-0.5 text-[12px] text-text-2">{opt.description}</div>
                      )}
                    </button>
                  )
                })}
              </div>
              <input
                type="text"
                value={custom[q.header] ?? ''}
                disabled={submitting !== null}
                onChange={(e) => {
                  const value = e.target.value
                  setCustom((prev) => ({ ...prev, [q.header]: value }))
                  if (value.trim()) setSelected((prev) => ({ ...prev, [q.header]: [] }))
                }}
                placeholder="也可以直接输入你的回答…"
                aria-label={`${q.header} 自定义回答`}
                className="mt-2 h-10 w-full rounded-lg border border-border bg-bg px-3 text-[16px] text-text outline-none transition-[border-color,box-shadow] duration-150 placeholder:text-text-3 focus:border-accent focus:ring-2 focus:ring-accent/15 sm:h-9 sm:text-[13px]"
              />
            </div>
          ))}
        </div>

        {error && <div className="mt-2 text-[12px] text-danger">{error}</div>}

        <div className="mt-3 flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end">
          <Button
            size="sm"
            variant="ghost"
            className="w-full sm:w-auto"
            disabled={submitting !== null}
            onClick={() => void submit(true)}
          >
            {submitting === 'skip' ? '跳过中…' : '跳过这个问题'}
          </Button>
          <Button
            size="sm"
            className="w-full sm:w-auto"
            disabled={!complete || submitting !== null}
            onClick={() => void submit(false)}
          >
            {submitting === 'answer' ? '提交中…' : '提交回答'}
          </Button>
        </div>
      </div>
    </div>
  )
}

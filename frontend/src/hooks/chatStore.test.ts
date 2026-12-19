import { QueryClient } from '@tanstack/react-query'
import type { UIMessage } from 'ai'
import { afterEach, expect, it, vi } from 'vitest'
import { resetSessionCache } from '@/queries/useAuth'
import { dropAllChats } from './chatRegistry'
import { dropChat, getOrCreateChat, hasChat } from './chatStore'

function message(id: string): UIMessage {
  return { id, role: 'user', parts: [{ type: 'text', text: id }] }
}

afterEach(() => {
  dropAllChats()
  vi.restoreAllMocks()
})

it('退出时停止所有聊天流，重新进入同一会话只使用新拉取的消息', () => {
  const client = new QueryClient()
  const first = getOrCreateChat('a', [message('old')], client)
  const other = getOrCreateChat('b', [], client)
  const stopFirst = vi.spyOn(first, 'stop')
  const stopOther = vi.spyOn(other, 'stop')
  expect(getOrCreateChat('a', [], client)).toBe(first)

  resetSessionCache(client, null)
  expect(stopFirst).toHaveBeenCalledOnce()
  expect(stopOther).toHaveBeenCalledOnce()
  expect(hasChat('a')).toBe(false)
  expect(hasChat('b')).toBe(false)

  const next = getOrCreateChat('a', [message('new')], client)
  expect(next).not.toBe(first)
  expect(next.messages).toEqual([message('new')])
  const stopNext = vi.spyOn(next, 'stop')
  resetSessionCache(client, null)
  expect(stopNext).toHaveBeenCalledOnce()
  expect(stopFirst).toHaveBeenCalledOnce()
})

it('单独丢弃一个会话时其余会话保持可用，退出时不会重复停止', () => {
  const client = new QueryClient()
  const stop = vi.spyOn(getOrCreateChat('a', [], client), 'stop')
  const other = getOrCreateChat('b', [], client)
  dropChat('a')
  expect(hasChat('a')).toBe(false)
  expect(getOrCreateChat('b', [], client)).toBe(other)
  resetSessionCache(client, null)
  expect(stop).toHaveBeenCalledOnce()
})

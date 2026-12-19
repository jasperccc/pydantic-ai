import { expect, it } from 'vitest'
import { moveSelection, paletteResults } from './commandPalette'

const actions = [{ label: '新建任务', hint: '开始' }]
const conversations = Array.from({ length: 9 }, (_, index) => ({
  id: String(index + 1),
  title: `Task ${index + 1}`,
}))

it('9 条会话只显示前 8 条，从第一条操作向上循环时停在第 8 条会话', () => {
  const { items, recent } = paletteResults(actions, conversations, '')
  expect(recent).toEqual(conversations.slice(0, 8))
  const last = moveSelection(0, -1, items.length)
  expect(items[last]).toBe(recent[7])
  expect(items[moveSelection(last, 1, items.length)]).toBe(actions[0])
})

it('搜索覆盖第 9 条会话，清空结果时方向键安全跳过', () => {
  const { items } = paletteResults(actions, conversations, ' TASK 9 ')
  expect(items).toEqual([conversations[8]])
  expect(paletteResults(actions, conversations, '开始').items).toEqual(actions)
  const empty = paletteResults(actions, conversations, 'missing')
  expect(empty.items).toEqual([])
  expect(moveSelection(0, -1, empty.items.length)).toBe(0)
})

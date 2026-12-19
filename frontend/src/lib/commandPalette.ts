import type { Conversation } from '@/api/types'

/** 渲染、方向键和回车共用同一组匹配结果，先搜索全部会话再截取。 */
export function paletteResults<T extends { label: string; hint: string }>(
  actions: T[],
  conversations: Pick<Conversation, 'id' | 'title'>[],
  query: string,
) {
  const term = query.trim().toLocaleLowerCase()
  const commands = actions.filter(({ label, hint }) =>
    `${label} ${hint}`.toLocaleLowerCase().includes(term),
  )
  const recent = conversations
    .filter(({ title }) => title.toLocaleLowerCase().includes(term))
    .slice(0, 8)
  return { commands, recent, items: [...commands, ...recent] }
}

export function moveSelection(index: number, direction: -1 | 1, count: number) {
  return count ? (index + direction + count) % count : 0
}

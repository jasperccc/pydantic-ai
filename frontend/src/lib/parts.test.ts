import { describe, expect, it } from 'vitest'
import { getToolName, isToolPart, summarizeTool } from './parts'

describe('parts', () => {
  it('识别 tool-* 与 dynamic-tool', () => {
    expect(isToolPart({ type: 'tool-shell' })).toBe(true)
    expect(isToolPart({ type: 'dynamic-tool', toolName: 'shell' })).toBe(true)
    expect(isToolPart({ type: 'text' })).toBe(false)
    expect(isToolPart({})).toBe(false)
  })

  it('提取工具名', () => {
    expect(getToolName({ type: 'tool-read_file' })).toBe('read_file')
    expect(getToolName({ type: 'dynamic-tool', toolName: 'shell' })).toBe('shell')
  })

  it('按工具提取摘要', () => {
    expect(summarizeTool('shell', { command: 'ls -la' })).toBe('ls -la')
    expect(summarizeTool('read_file', { path: 'inputs/a.csv' })).toBe('inputs/a.csv')
    expect(summarizeTool('list_files', {})).toBe('.')
    expect(summarizeTool('grep', { pattern: 'TODO' })).toBe('TODO')
    expect(summarizeTool('web_search', { query: 'agent' })).toBe('agent')
    expect(summarizeTool('web_fetch', { url: 'https://example.com' })).toBe('https://example.com')
    expect(summarizeTool('delegate_task', { task: '写报告' })).toBe('写报告')
  })

  it('未知工具取第一个字符串参数，非对象返回空串', () => {
    expect(summarizeTool('custom', { count: 3, name: 'demo' })).toBe('demo')
    expect(summarizeTool('custom', null)).toBe('')
  })
})

import { describe, expect, it } from 'vitest'
import { dayGroup, fileExt, formatBytes, formatCost, formatDuration, formatTokens } from './format'

describe('format', () => {
  it('formatBytes', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(1536)).toBe('1.5 KB')
    expect(formatBytes(10 * 1024 * 1024)).toBe('10 MB')
  })

  it('formatCost', () => {
    expect(formatCost(0)).toBe('$0.00')
    expect(formatCost(0.0023)).toBe('$0.0023')
    expect(formatCost(1.234)).toBe('$1.23')
  })

  it('formatDuration', () => {
    expect(formatDuration(null)).toBe('')
    expect(formatDuration(350)).toBe('350ms')
    expect(formatDuration(1500)).toBe('1.5s')
  })

  it('formatTokens', () => {
    expect(formatTokens(999)).toBe('999')
    expect(formatTokens(1234)).toBe('1.2k')
  })

  it('dayGroup 按本地日期分组', () => {
    const now = new Date(2026, 11, 18, 12, 0, 0)
    expect(dayGroup(new Date(2026, 11, 18, 0, 5, 0).toISOString(), now)).toBe('今天')
    expect(dayGroup(new Date(2026, 11, 17, 23, 59, 0).toISOString(), now)).toBe('昨天')
    expect(dayGroup(new Date(2026, 11, 15, 8, 0, 0).toISOString(), now)).toBe('更早')
  })

  it('fileExt', () => {
    expect(fileExt('report.MD')).toBe('md')
    expect(fileExt('archive.tar.gz')).toBe('gz')
    expect(fileExt('README')).toBe('')
  })
})

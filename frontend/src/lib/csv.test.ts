import { describe, expect, it } from 'vitest'
import { parseCsv } from './csv'

describe('parseCsv', () => {
  it('解析普通行', () => {
    expect(parseCsv('a,b\n1,2')).toEqual([
      ['a', 'b'],
      ['1', '2'],
    ])
  })

  it('支持带引号的字段与转义引号', () => {
    expect(parseCsv('name,note\n"Zhang, San","say ""hi"""')).toEqual([
      ['name', 'note'],
      ['Zhang, San', 'say "hi"'],
    ])
  })

  it('兼容 CRLF 且忽略末尾空行', () => {
    expect(parseCsv('a,b\r\n1,2\r\n')).toEqual([
      ['a', 'b'],
      ['1', '2'],
    ])
  })

  it('空字符串返回空数组', () => {
    expect(parseCsv('')).toEqual([])
  })

  it('限制行数与列数', () => {
    const rows = parseCsv('a,b,c\n1,2,3\n4,5,6', 2, 2)
    expect(rows).toEqual([
      ['a', 'b'],
      ['1', '2'],
    ])
  })
})

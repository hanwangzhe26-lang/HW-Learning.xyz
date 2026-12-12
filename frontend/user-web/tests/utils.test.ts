import { describe, expect, it } from 'vitest'
import {
  courseInitial,
  formatDuration,
  formatMoney,
  hasAnyRole,
  progressPercent,
  yuanToCents
} from '@hw/shared/utils'

describe('shared utils', () => {
  it('formats cents as yuan with two decimals', () => {
    expect(formatMoney(9990)).toBe('¥99.90')
    expect(formatMoney(0)).toBe('¥0.00')
  })

  it('converts yuan input to integer cents', () => {
    expect(yuanToCents(99.9)).toBe(9990)
    expect(yuanToCents('19.99')).toBe(1999)
    expect(yuanToCents('bad')).toBe(0)
  })

  it('calculates progress percentage safely', () => {
    expect(progressPercent(30, 120)).toBe(25)
    expect(progressPercent(0, 0)).toBe(0)
    expect(progressPercent(200, 100)).toBe(100)
  })

  it('formats durations for lesson metadata', () => {
    expect(formatDuration(0)).toBe('待更新')
    expect(formatDuration(90)).toBe('1 分 30 秒')
    expect(formatDuration(3660)).toBe('1 小时 1 分')
  })

  it('checks roles with superadmin bypass', () => {
    expect(hasAnyRole(['superadmin'], ['operator'])).toBe(true)
    expect(hasAnyRole(['auditor'], ['operator'])).toBe(false)
    expect(hasAnyRole([], ['operator'])).toBe(false)
  })

  it('uses the first character for CSS course covers', () => {
    expect(courseInitial('高效学习法')).toBe('高')
    expect(courseInitial('')).toBe('课')
  })
})

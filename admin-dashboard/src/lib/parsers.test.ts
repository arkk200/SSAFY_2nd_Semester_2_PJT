/** parsers 유틸리티 단위 테스트. */

import { describe, expect, it } from 'vitest'

import { parseNullableNumber } from './parsers'

describe('parseNullableNumber', () => {
  it('null 입력 시 null을 반환해야 한다', () => {
    expect(parseNullableNumber(null)).toBeNull()
  })

  it('유한한 숫자 입력 시 그대로 반환해야 한다', () => {
    expect(parseNullableNumber(42)).toBe(42)
    expect(parseNullableNumber(0)).toBe(0)
    expect(parseNullableNumber(-1.5)).toBe(-1.5)
    expect(parseNullableNumber(3.14)).toBe(3.14)
  })

  it('Infinity 입력 시 null을 반환해야 한다', () => {
    expect(parseNullableNumber(Infinity)).toBeNull()
    expect(parseNullableNumber(-Infinity)).toBeNull()
  })

  it('NaN 입력 시 null을 반환해야 한다', () => {
    expect(parseNullableNumber(NaN)).toBeNull()
  })

  it('유효한 숫자 문자열을 파싱해야 한다', () => {
    expect(parseNullableNumber('42')).toBe(42)
    expect(parseNullableNumber('3.14')).toBe(3.14)
    expect(parseNullableNumber('0')).toBe(0)
    expect(parseNullableNumber('-10')).toBe(-10)
  })

  it('Decimal 문자열 (백엔드 응답) 을 올바르게 파싱해야 한다', () => {
    expect(parseNullableNumber('29.500')).toBe(29.5)
    expect(parseNullableNumber('150.000')).toBe(150)
  })

  it('유효하지 않은 문자열 입력 시 null을 반환해야 한다', () => {
    expect(parseNullableNumber('abc')).toBeNull()
  })

  it('빈 문자열은 Number("")===0이므로 0을 반환해야 한다', () => {
    // JavaScript에서 Number('')은 0이며 유한한 값이므로 0을 반환한다
    expect(parseNullableNumber('')).toBe(0)
  })
})

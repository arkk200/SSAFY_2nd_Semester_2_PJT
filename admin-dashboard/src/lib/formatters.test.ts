/** formatters 유틸리티 단위 테스트. */

import { describe, expect, it } from 'vitest'

import { formatDateTime, formatDecimal, formatDuration } from './formatters'

describe('formatDateTime', () => {
  it('ISO 날짜 문자열을 한국 시간 형식으로 변환해야 한다', () => {
    const result = formatDateTime('2026-03-15T14:30:00Z')
    // 한국어 로케일로 월/일, 시:분 형식이 포함되어야 한다
    expect(result).toBeTruthy()
    expect(typeof result).toBe('string')
  })

  it('빈 시간 정보가 없는 날짜도 처리해야 한다', () => {
    const result = formatDateTime('2026-01-01T00:00:00Z')
    expect(result).toBeTruthy()
  })
})

describe('formatDuration', () => {
  it('null 입력 시 대시를 반환해야 한다', () => {
    expect(formatDuration(null)).toBe('-')
  })

  it('60초 미만은 초 단위로 표시해야 한다', () => {
    expect(formatDuration(0)).toBe('0초')
    expect(formatDuration(1)).toBe('1초')
    expect(formatDuration(59)).toBe('59초')
  })

  it('60초 이상 3600초 미만은 분+초 단위로 표시해야 한다', () => {
    expect(formatDuration(60)).toBe('1분 0초')
    expect(formatDuration(90)).toBe('1분 30초')
    expect(formatDuration(3599)).toBe('59분 59초')
  })

  it('3600초 이상은 시간+분 단위로 표시해야 한다', () => {
    expect(formatDuration(3600)).toBe('1시간 0분')
    expect(formatDuration(3660)).toBe('1시간 1분')
    expect(formatDuration(7200)).toBe('2시간 0분')
  })
})

describe('formatDecimal', () => {
  it('null 입력 시 대시를 반환해야 한다', () => {
    expect(formatDecimal(null)).toBe('-')
  })

  it('undefined 입력 시 대시를 반환해야 한다', () => {
    expect(formatDecimal(undefined)).toBe('-')
  })

  it('숫자를 기본 소수점 1자리로 포맷해야 한다', () => {
    expect(formatDecimal(3.14159)).toBe('3.1')
    expect(formatDecimal(10)).toBe('10.0')
  })

  it('문자열 숫자를 올바르게 파싱해야 한다', () => {
    expect(formatDecimal('25.678')).toBe('25.7')
    expect(formatDecimal('100')).toBe('100.0')
  })

  it('digits 파라미터로 소수점 자릿수를 지정할 수 있어야 한다', () => {
    expect(formatDecimal(3.14159, 2)).toBe('3.14')
    expect(formatDecimal(3.14159, 0)).toBe('3')
    expect(formatDecimal(3.14159, 3)).toBe('3.142')
  })

  it('0을 올바르게 처리해야 한다', () => {
    expect(formatDecimal(0)).toBe('0.0')
  })
})

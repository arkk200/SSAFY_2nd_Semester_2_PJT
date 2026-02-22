import { describe, expect, it } from 'vitest'

import { cn } from './utils'

describe('cn 유틸리티', () => {
  it('Tailwind 충돌 클래스는 마지막 값으로 병합해야 한다', () => {
    expect(cn('px-2', 'px-4')).toBe('px-4')
  })

  it('조건부 클래스와 일반 클래스를 함께 합쳐야 한다', () => {
    const optionalHiddenClass: string | undefined = undefined
    expect(cn('text-sm', optionalHiddenClass, 'font-bold')).toBe('text-sm font-bold')
  })
})

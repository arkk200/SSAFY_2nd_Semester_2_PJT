/** constants 모듈 단위 테스트. */

import { describe, expect, it } from 'vitest'

import {
  CATEGORY_LABELS,
  MATERIAL_GROUP_LABELS,
  QUALITY_GRADE_LABELS,
  STATUS_LABELS,
} from './constants'

describe('CATEGORY_LABELS', () => {
  it('모든 의류 카테고리에 대한 한국어 레이블이 정의되어야 한다', () => {
    const expectedCategories = ['tshirt', 'shirt', 'jacket', 'pants']
    for (const cat of expectedCategories) {
      expect(CATEGORY_LABELS[cat]).toBeDefined()
      expect(typeof CATEGORY_LABELS[cat]).toBe('string')
    }
  })

  it('4개의 카테고리가 정의되어야 한다', () => {
    expect(Object.keys(CATEGORY_LABELS)).toHaveLength(4)
  })
})

describe('STATUS_LABELS', () => {
  it('모든 의류 상태에 대한 한국어 레이블이 정의되어야 한다', () => {
    const expectedStatuses = ['draft', 'active', 'inactive']
    for (const status of expectedStatuses) {
      expect(STATUS_LABELS[status]).toBeDefined()
      expect(typeof STATUS_LABELS[status]).toBe('string')
    }
  })

  it('3개의 상태가 정의되어야 한다', () => {
    expect(Object.keys(STATUS_LABELS)).toHaveLength(3)
  })
})

describe('MATERIAL_GROUP_LABELS', () => {
  it('모든 재질 그룹에 대한 한국어 레이블이 정의되어야 한다', () => {
    const expectedGroups = ['knit', 'cotton_woven', 'stretch_blend', 'default']
    for (const group of expectedGroups) {
      expect(MATERIAL_GROUP_LABELS[group]).toBeDefined()
    }
  })

  it('4개의 재질 그룹이 정의되어야 한다', () => {
    expect(Object.keys(MATERIAL_GROUP_LABELS)).toHaveLength(4)
  })
})

describe('QUALITY_GRADE_LABELS', () => {
  it('A/B/C 등급에 대한 한국어 레이블이 정의되어야 한다', () => {
    expect(QUALITY_GRADE_LABELS['A']).toBeDefined()
    expect(QUALITY_GRADE_LABELS['B']).toBeDefined()
    expect(QUALITY_GRADE_LABELS['C']).toBeDefined()
  })

  it('3개의 등급이 정의되어야 한다', () => {
    expect(Object.keys(QUALITY_GRADE_LABELS)).toHaveLength(3)
  })
})

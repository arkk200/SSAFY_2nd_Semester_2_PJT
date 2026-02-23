/** garments API 모듈 단위 테스트. */

import type { AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { GarmentCreatePayload } from '@/types'

vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
    delete: vi.fn(),
  },
}))

import { apiClient } from '@/api/client'
import { createGarment, fetchGarmentBySku } from './garments'

function axiosResponse<T>(data: T): AxiosResponse<T> {
  return {
    data,
    status: 200,
    statusText: 'OK',
    headers: {},
    config: {} as AxiosResponse['config'],
  }
}

function buildGarmentDetailWire() {
  return {
    id: 'garment-1',
    sku_code: 'TS-001',
    brand: 'AUTOFIT',
    category: 'tshirt' as const,
    name: '베이직 티셔츠',
    description: null,
    texture_uri: null,
    mesh_uri: null,
    thumbnail_uri: null,
    status: 'active' as const,
    sizes: [
      {
        id: 'size-1',
        size_label: 'M' as const,
        chest_cm: '104.0',
        shoulder_cm: '46.0',
        waist_cm: '88.0',
        sleeve_cm: '62.0',
        length_cm: '72.0',
      },
    ],
    material: {
      id: 'material-1',
      material_group: 'cotton_woven' as const,
      stretch_warp: '0.0500',
      stretch_weft: '0.1200',
      bending_stiffness: '1.50000',
      shear_coeff: '0.80000',
      areal_density: '180.000',
      quality_grade: 'A' as const,
    },
    created_at: '2026-01-15T09:00:00Z',
    updated_at: '2026-01-20T14:30:00Z',
  }
}

describe('garments API', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('의류 상세 조회 시 Decimal 문자열을 숫자로 정규화해야 한다', async () => {
    const getSpy = vi.spyOn(apiClient, 'get')
    getSpy.mockResolvedValueOnce(axiosResponse(buildGarmentDetailWire()))

    const result = await fetchGarmentBySku('TS-001')

    expect(result.sizes[0]?.chest_cm).toBe(104)
    expect(result.sizes[0]?.length_cm).toBe(72)
    expect(result.material?.stretch_warp).toBe(0.05)
    expect(result.material?.areal_density).toBe(180)
  })

  it('의류 등록 응답도 Decimal 문자열을 숫자로 정규화해야 한다', async () => {
    const payload: GarmentCreatePayload = {
      sku_code: 'TS-002',
      brand: 'AUTOFIT',
      category: 'tshirt',
      name: '등록 테스트 의류',
      sizes: [
        {
          size_label: 'M',
          chest_cm: 104,
          shoulder_cm: 46,
          waist_cm: 88,
          sleeve_cm: 62,
          length_cm: 72,
        },
      ],
      material: {
        material_group: 'cotton_woven',
        stretch_warp: 0.05,
        stretch_weft: 0.12,
        bending_stiffness: 1.5,
        shear_coeff: 0.8,
        areal_density: 180,
        quality_grade: 'A',
      },
    }

    const postSpy = vi.spyOn(apiClient, 'post')
    postSpy.mockResolvedValueOnce(axiosResponse(buildGarmentDetailWire()))

    const result = await createGarment(payload)

    expect(postSpy).toHaveBeenCalledWith('/garments', payload)
    expect(result.sizes[0]?.shoulder_cm).toBe(46)
    expect(result.material?.bending_stiffness).toBe(1.5)
  })

  it('숫자 직렬화가 깨진 응답은 즉시 예외로 차단해야 한다', async () => {
    const malformedWire = buildGarmentDetailWire()
    malformedWire.material.stretch_warp = 'not-a-number'

    vi.spyOn(apiClient, 'get').mockResolvedValueOnce(axiosResponse(malformedWire))

    await expect(fetchGarmentBySku('TS-001')).rejects.toThrow(
      "응답 필드 'material.stretch_warp'가 숫자 형식이 아닙니다.",
    )
  })
})

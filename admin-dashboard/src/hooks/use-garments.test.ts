/** use-garments 훅 단위 테스트. */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import { type ReactNode, createElement } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { GarmentDetail, GarmentSummary, PaginatedResponse } from '@/types'

/** API 모듈 모킹 */
vi.mock('@/api/garments', () => ({
  fetchGarments: vi.fn(),
  fetchGarmentBySku: vi.fn(),
  createGarment: vi.fn(),
  deleteGarment: vi.fn(),
}))

import { fetchGarmentBySku, fetchGarments } from '@/api/garments'
import { useGarmentDetail, useGarments } from './use-garments'

/** 테스트용 QueryClient 래퍼 생성 */
function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0 },
    },
  })
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client: queryClient }, children)
  }
}

/** 테스트용 의류 목록 응답 */
const MOCK_GARMENTS_RESPONSE: PaginatedResponse<GarmentSummary> = {
  items: [
    {
      id: 'garment-1',
      sku_code: 'TSH-NK-001',
      brand: 'Nike',
      category: 'tshirt',
      name: '에어 맥스 티셔츠',
      thumbnail_uri: null,
      status: 'active',
      size_count: 4,
      material_group: 'knit',
      created_at: '2026-01-01T00:00:00Z',
    },
  ],
  total: 1,
  offset: 0,
  limit: 20,
  has_next: false,
}

/** 테스트용 의류 상세 응답 */
const MOCK_GARMENT_DETAIL: GarmentDetail = {
  id: 'garment-1',
  sku_code: 'TSH-NK-001',
  brand: 'Nike',
  category: 'tshirt',
  name: '에어 맥스 티셔츠',
  description: '테스트 설명',
  thumbnail_uri: null,
  texture_uri: null,
  mesh_uri: null,
  status: 'active',
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
  sizes: [
    {
      id: 'size-1',
      size_label: 'M',
      chest_cm: 100,
      shoulder_cm: 44,
      waist_cm: 90,
      sleeve_cm: 60,
      length_cm: 70,
    },
  ],
  material: null,
}

describe('useGarments', () => {
  it('의류 목록을 성공적으로 조회해야 한다', async () => {
    vi.mocked(fetchGarments).mockResolvedValueOnce(MOCK_GARMENTS_RESPONSE)

    const { result } = renderHook(() => useGarments(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(result.current.data?.items).toHaveLength(1)
    expect(result.current.data?.items[0]?.sku_code).toBe('TSH-NK-001')
    expect(result.current.data?.total).toBe(1)
  })

  it('파라미터를 전달하여 필터링된 목록을 조회해야 한다', async () => {
    vi.mocked(fetchGarments).mockResolvedValueOnce(MOCK_GARMENTS_RESPONSE)

    const params = { offset: 0, limit: 10, category: 'tshirt', status: 'active' }
    renderHook(() => useGarments(params), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(fetchGarments).toHaveBeenCalledWith(params)
    })
  })

  it('API 에러 시 isError가 true여야 한다', async () => {
    vi.mocked(fetchGarments).mockRejectedValueOnce(new Error('네트워크 오류'))

    const { result } = renderHook(() => useGarments(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })
  })
})

describe('useGarmentDetail', () => {
  it('SKU로 의류 상세를 조회해야 한다', async () => {
    vi.mocked(fetchGarmentBySku).mockResolvedValueOnce(MOCK_GARMENT_DETAIL)

    const { result } = renderHook(() => useGarmentDetail('TSH-NK-001'), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(result.current.data?.name).toBe('에어 맥스 티셔츠')
    expect(result.current.data?.sizes).toHaveLength(1)
  })

  it('빈 SKU 시 쿼리를 비활성화해야 한다', () => {
    const { result } = renderHook(() => useGarmentDetail(''), {
      wrapper: createWrapper(),
    })

    // enabled: false이므로 fetchStatus는 idle이어야 한다
    expect(result.current.fetchStatus).toBe('idle')
  })
})

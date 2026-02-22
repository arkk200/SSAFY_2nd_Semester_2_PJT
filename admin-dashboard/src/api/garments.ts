/** 의류 API 호출 함수 모듈. */

import { apiClient } from '@/api/client'
import type { GarmentCreatePayload, GarmentDetail, GarmentSummary, PaginatedResponse } from '@/types'

/** 의류 목록 조회 파라미터 */
interface FetchGarmentsParams {
  offset?: number
  limit?: number
  category?: string
  status?: string
}

/** 의류 목록을 조회한다. */
export async function fetchGarments(
  params: FetchGarmentsParams = {},
): Promise<PaginatedResponse<GarmentSummary>> {
  const { data } = await apiClient.get<PaginatedResponse<GarmentSummary>>('/garments', { params })
  return data
}

/** SKU로 의류 상세를 조회한다. */
export async function fetchGarmentBySku(sku: string): Promise<GarmentDetail> {
  const { data } = await apiClient.get<GarmentDetail>(`/garments/${sku}`)
  return data
}

/** 의류를 등록한다. */
export async function createGarment(payload: GarmentCreatePayload): Promise<GarmentDetail> {
  const { data } = await apiClient.post<GarmentDetail>('/garments', payload)
  return data
}

/** 의류를 삭제(비활성화)한다. */
export async function deleteGarment(id: string): Promise<{ id: string; status: string; message: string }> {
  const { data } = await apiClient.delete<{ id: string; status: string; message: string }>(`/garments/${id}`)
  return data
}

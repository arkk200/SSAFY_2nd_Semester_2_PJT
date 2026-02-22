/** 의류 데이터 TanStack Query 커스텀 훅. */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createGarment, deleteGarment, fetchGarmentBySku, fetchGarments } from '@/api/garments'
import type { GarmentCreatePayload } from '@/types'

/** 의류 목록 조회 훅. */
export function useGarments(params: {
  offset?: number
  limit?: number
  category?: string
  status?: string
} = {}) {
  return useQuery({
    queryKey: ['garments', params],
    queryFn: () => fetchGarments(params),
  })
}

/** SKU 기반 의류 상세 조회 훅. */
export function useGarmentDetail(sku: string) {
  return useQuery({
    queryKey: ['garment', sku],
    queryFn: () => fetchGarmentBySku(sku),
    enabled: !!sku,
  })
}

/** 의류 등록 뮤테이션 훅. */
export function useCreateGarment() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (payload: GarmentCreatePayload) => createGarment(payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['garments'] })
    },
  })
}

/** 의류 삭제 뮤테이션 훅. */
export function useDeleteGarment() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (id: string) => deleteGarment(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['garments'] })
    },
  })
}

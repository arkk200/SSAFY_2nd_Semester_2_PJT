/** 피팅 세션 TanStack Query 커스텀 훅. */

import { useQuery } from '@tanstack/react-query'
import { fetchSessionDetail, fetchSessions } from '@/api/sessions'
import type { SessionStatusFilter } from '@/api/sessions'

/** 세션 목록 조회 훅. */
export function useSessions(params: {
  offset?: number
  limit?: number
  store_id?: string
  device_id?: string
  status?: SessionStatusFilter
} = {}) {
  return useQuery({
    queryKey: ['sessions', params],
    queryFn: () => fetchSessions(params),
  })
}

/** 세션 상세 조회 훅. */
export function useSessionDetail(sessionId: string) {
  return useQuery({
    queryKey: ['session', sessionId],
    queryFn: () => fetchSessionDetail(sessionId),
    enabled: !!sessionId,
  })
}

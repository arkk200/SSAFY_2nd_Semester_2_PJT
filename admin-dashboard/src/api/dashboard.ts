/** 대시보드 통계 API 호출 함수 모듈. */

import { apiClient } from '@/api/client'
import type { PaginatedResponse, SessionSummary } from '@/types'

/** 대시보드에서 최근 세션 목록과 총 세션 수를 조회한다. */
export async function fetchRecentSessions(): Promise<PaginatedResponse<SessionSummary>> {
  const { data } = await apiClient.get<PaginatedResponse<SessionSummary>>(
    '/fitting/sessions',
    { params: { offset: 0, limit: 5 } },
  )
  return data
}

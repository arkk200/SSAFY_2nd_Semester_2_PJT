/** 대시보드 통계 API 호출 함수 모듈. */

import { fetchSessions } from '@/api/sessions'
import type { PaginatedResponse, SessionSummary } from '@/types'

/** 대시보드에서 최근 세션 목록과 총 세션 수를 조회한다.
 *
 * sessions.ts의 fetchSessions을 재사용하여 Wire 타입 정규화(Decimal→number)를 보장한다.
 */
export async function fetchRecentSessions(): Promise<PaginatedResponse<SessionSummary>> {
  return fetchSessions({ offset: 0, limit: 5 })
}

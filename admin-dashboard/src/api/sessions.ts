/** 피팅 세션 API 호출 함수 모듈. */

import { apiClient } from '@/api/client'
import type { PaginatedResponse, SessionDetail, SessionSummary } from '@/types'

/** 세션 목록 조회 파라미터 */
interface FetchSessionsParams {
  offset?: number
  limit?: number
  store_id?: string
  device_id?: string
}

type SessionSummaryWire = Omit<SessionSummary, 'avg_fps' | 'p95_latency_ms'> & {
  avg_fps: number | string | null
  p95_latency_ms: number | string | null
}

type SessionDetailWire = Omit<SessionDetail, 'avg_fps' | 'p95_latency_ms'> & {
  avg_fps: number | string | null
  p95_latency_ms: number | string | null
}

function parseNullableNumber(value: number | string | null): number | null {
  if (value === null) {
    return null
  }
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : null
  }
  const parsedValue = Number(value)
  return Number.isFinite(parsedValue) ? parsedValue : null
}

function normalizeSessionSummary(session: SessionSummaryWire): SessionSummary {
  return {
    ...session,
    avg_fps: parseNullableNumber(session.avg_fps),
    p95_latency_ms: parseNullableNumber(session.p95_latency_ms),
  }
}

function normalizeSessionDetail(session: SessionDetailWire): SessionDetail {
  return {
    ...session,
    avg_fps: parseNullableNumber(session.avg_fps),
    p95_latency_ms: parseNullableNumber(session.p95_latency_ms),
  }
}

/** 세션 목록을 조회한다. */
export async function fetchSessions(
  params: FetchSessionsParams = {},
): Promise<PaginatedResponse<SessionSummary>> {
  const { data } = await apiClient.get<PaginatedResponse<SessionSummaryWire>>(
    '/fitting/sessions',
    { params },
  )
  return {
    ...data,
    items: data.items.map(normalizeSessionSummary),
  }
}

/** 세션 상세를 조회한다. */
export async function fetchSessionDetail(sessionId: string): Promise<SessionDetail> {
  const { data } = await apiClient.get<SessionDetailWire>(`/fitting/sessions/${sessionId}`)
  return normalizeSessionDetail(data)
}

/** use-sessions 훅 단위 테스트. */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import { type ReactNode, createElement } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { PaginatedResponse, SessionDetail, SessionSummary } from '@/types'

/** API 모듈 모킹 */
vi.mock('@/api/sessions', () => ({
  fetchSessions: vi.fn(),
  fetchSessionDetail: vi.fn(),
}))

import { fetchSessionDetail, fetchSessions } from '@/api/sessions'
import { useSessionDetail, useSessions } from './use-sessions'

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

/** 테스트용 세션 목록 응답 */
const MOCK_SESSIONS_RESPONSE: PaginatedResponse<SessionSummary> = {
  items: [
    {
      id: 'session-1',
      store_id: 'store-1',
      store_name: '강남점',
      device_id: 'device-1',
      device_code: 'MR-001',
      started_at: '2026-02-20T10:00:00Z',
      ended_at: '2026-02-20T10:05:00Z',
      duration_seconds: 300,
      avg_fps: 29.5,
      p95_latency_ms: 45.2,
      error_count: 0,
      event_count: 3,
    },
  ],
  total: 1,
  offset: 0,
  limit: 20,
  has_next: false,
}

/** 테스트용 세션 상세 응답 (SessionDetail은 event_count를 제외한다) */
const MOCK_SESSION_DETAIL: SessionDetail = {
  id: 'session-1',
  store_id: 'store-1',
  store_name: '강남점',
  device_id: 'device-1',
  device_code: 'MR-001',
  started_at: '2026-02-20T10:00:00Z',
  ended_at: '2026-02-20T10:05:00Z',
  duration_seconds: 300,
  avg_fps: 29.5,
  p95_latency_ms: 45.2,
  error_count: 0,
  events: [
    {
      id: 'event-1',
      session_id: 'session-1',
      garment_id: 'garment-1',
      garment_name: '에어 맥스 티셔츠',
      garment_sku: 'TSH-NK-001',
      garment_brand: 'Nike',
      selected_size: 'M',
      fit_class: 'regular',
      fit_scores: { chest: 0.85, shoulder: 0.90, waist: 0.80, sleeve: 0.88 },
      body_measurements: null,
      confidence: 0.92,
      recommendation: 'M',
      timestamp: '2026-02-20T10:01:00Z',
    },
  ],
}

describe('useSessions', () => {
  it('세션 목록을 성공적으로 조회해야 한다', async () => {
    vi.mocked(fetchSessions).mockResolvedValueOnce(MOCK_SESSIONS_RESPONSE)

    const { result } = renderHook(() => useSessions(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(result.current.data?.items).toHaveLength(1)
    expect(result.current.data?.items[0]?.store_name).toBe('강남점')
  })

  it('파라미터를 전달하여 필터링된 세션을 조회해야 한다', async () => {
    vi.mocked(fetchSessions).mockResolvedValueOnce(MOCK_SESSIONS_RESPONSE)

    const params = { offset: 0, limit: 10, store_id: 'store-1', status: 'active' as const }
    renderHook(() => useSessions(params), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(fetchSessions).toHaveBeenCalledWith(params)
    })
  })

  it('API 에러 시 isError가 true여야 한다', async () => {
    vi.mocked(fetchSessions).mockRejectedValueOnce(new Error('서버 오류'))

    const { result } = renderHook(() => useSessions(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })
  })
})

describe('useSessionDetail', () => {
  it('세션 상세를 성공적으로 조회해야 한다', async () => {
    vi.mocked(fetchSessionDetail).mockResolvedValueOnce(MOCK_SESSION_DETAIL)

    const { result } = renderHook(() => useSessionDetail('session-1'), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(result.current.data?.events).toHaveLength(1)
    expect(result.current.data?.events[0]?.fit_class).toBe('regular')
  })

  it('빈 세션 ID 시 쿼리를 비활성화해야 한다', () => {
    const { result } = renderHook(() => useSessionDetail(''), {
      wrapper: createWrapper(),
    })

    expect(result.current.fetchStatus).toBe('idle')
  })
})

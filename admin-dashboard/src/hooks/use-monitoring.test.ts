/** use-monitoring 훅 단위 테스트. */

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook, waitFor } from '@testing-library/react'
import { type ReactNode, createElement } from 'react'
import { describe, expect, it, vi } from 'vitest'

import type { MonitoringMetrics } from '@/api/monitoring'

/** API 모듈 모킹 */
vi.mock('@/api/monitoring', () => ({
  fetchMonitoringMetrics: vi.fn(),
}))

import { fetchMonitoringMetrics } from '@/api/monitoring'
import { useMonitoring } from './use-monitoring'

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

/** 테스트용 모니터링 메트릭 */
const MOCK_METRICS: MonitoringMetrics = {
  devices: [
    {
      device_id: 'device-1',
      device_code: 'MR-001',
      store_id: 'store-1',
      store_name: '강남점',
      status: 'online',
      gpu_model: 'RTX 4060',
      last_heartbeat: '2026-02-20T10:00:00Z',
    },
  ],
  total_active_sessions: 2,
  avg_fps: 28.5,
  avg_latency_ms: 35.0,
  total_events_today: 15,
  fps_history: [
    { time: '2026-02-20T09:00:00Z', fps: 29.0, latency: 34.0 },
    { time: '2026-02-20T10:00:00Z', fps: 28.0, latency: 36.0 },
  ],
  qos_level: 0,
}

describe('useMonitoring', () => {
  it('모니터링 메트릭을 성공적으로 조회해야 한다', async () => {
    vi.mocked(fetchMonitoringMetrics).mockResolvedValue(MOCK_METRICS)

    const { result } = renderHook(() => useMonitoring(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isSuccess).toBe(true)
    })

    expect(result.current.data?.total_active_sessions).toBe(2)
    expect(result.current.data?.avg_fps).toBe(28.5)
    expect(result.current.data?.devices).toHaveLength(1)
    expect(result.current.data?.fps_history).toHaveLength(2)
  })

  it('API 에러 시 isError가 true여야 한다', async () => {
    vi.mocked(fetchMonitoringMetrics).mockRejectedValue(new Error('서버 오류'))

    const { result } = renderHook(() => useMonitoring(), {
      wrapper: createWrapper(),
    })

    await waitFor(() => {
      expect(result.current.isError).toBe(true)
    })
  })
})

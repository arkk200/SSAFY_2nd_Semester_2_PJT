/** monitoring API 모듈 단위 테스트.
 *
 * QOS_LEVELS 상수와 estimateQosLevel 로직을 검증한다.
 * fetchMonitoringMetrics는 여러 API를 조합하므로 통합 수준에서 검증한다.
 */

import type { AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { PaginatedResponse, SessionSummary } from '@/types'

vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn(),
  },
}))

import { apiClient } from '@/api/client'
import { QOS_LEVELS, fetchMonitoringMetrics } from './monitoring'

type SessionSummaryWire = Omit<SessionSummary, 'avg_fps' | 'p95_latency_ms'> & {
  avg_fps: number | string | null
  p95_latency_ms: number | string | null
}

function axiosResponse<T>(data: T): AxiosResponse<T> {
  return {
    data,
    status: 200,
    statusText: 'OK',
    headers: {},
    config: {} as AxiosResponse['config'],
  }
}

describe('QOS_LEVELS', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('5단계 QoS 레벨이 정의되어야 한다', () => {
    expect(QOS_LEVELS).toHaveLength(5)
  })

  it('레벨이 0부터 4까지 순서대로 정의되어야 한다', () => {
    QOS_LEVELS.forEach((qos, index) => {
      expect(qos.level).toBe(index)
    })
  })

  it('각 레벨에 label과 color가 정의되어야 한다', () => {
    for (const qos of QOS_LEVELS) {
      expect(qos.label).toBeTruthy()
      expect(qos.color).toBeTruthy()
      expect(qos.color).toMatch(/^bg-/)
    }
  })

  it('ULTRA(0)부터 MINIMAL(4)까지 올바른 레이블이어야 한다', () => {
    expect(QOS_LEVELS[0]?.label).toBe('ULTRA')
    expect(QOS_LEVELS[1]?.label).toBe('HIGH')
    expect(QOS_LEVELS[2]?.label).toBe('MEDIUM')
    expect(QOS_LEVELS[3]?.label).toBe('LOW')
    expect(QOS_LEVELS[4]?.label).toBe('MINIMAL')
  })
})

describe('fetchMonitoringMetrics', () => {
  it('오늘 이벤트 수는 전용 집계 API 값을 사용해야 한다', async () => {
    const sessionsPage: PaginatedResponse<SessionSummaryWire> = {
      items: [
        {
          id: 'session-1',
          store_id: 'store-1',
          store_name: '강남점',
          device_id: 'device-1',
          device_code: 'MR-001',
          started_at: '2026-02-20T09:00:00Z',
          ended_at: null,
          duration_seconds: null,
          avg_fps: 28.0,
          p95_latency_ms: 35.0,
          error_count: 0,
          event_count: 4,
        },
      ],
      total: 1,
      offset: 0,
      limit: 50,
      has_next: false,
    }

    const storesPage = {
      items: [
        {
          id: 'store-1',
          name: '강남점',
          location: '서울',
          status: 'active',
          device_count: 1,
          active_session_count: 2,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
      total: 1,
      offset: 0,
      limit: 50,
      has_next: false,
    }

    const storeDevices = [
      {
        id: 'device-1',
        store_id: 'store-1',
        device_code: 'MR-001',
        gpu_model: 'RTX 4060',
        status: 'online',
        last_heartbeat: '2026-02-20T10:00:00Z',
        created_at: '2026-01-01T00:00:00Z',
      },
    ]

    const getSpy = vi.spyOn(apiClient, 'get')
    getSpy.mockImplementation((...args) => {
      const [url] = args as [string, { params?: { offset?: number } } | undefined]

      if (url === '/fitting/sessions') {
        return Promise.resolve(axiosResponse(sessionsPage))
      }

      if (url === '/stores') {
        return Promise.resolve(axiosResponse(storesPage))
      }
      if (url === '/fitting/events/stats/today') {
        return Promise.resolve(axiosResponse({ total_events_today: 77 }))
      }
      if (url === '/stores/store-1/devices') {
        return Promise.resolve(axiosResponse(storeDevices))
      }

      throw new Error(`예상하지 못한 API 호출: ${url}`)
    })

    const metrics = await fetchMonitoringMetrics()

    expect(metrics.total_events_today).toBe(77)

    const fittingSessionCalls = getSpy.mock.calls.filter(
      ([url]) => url === '/fitting/sessions',
    )
    expect(fittingSessionCalls).toHaveLength(1)

    const todayEventsCalls = getSpy.mock.calls.filter(
      ([url]) => url === '/fitting/events/stats/today',
    )
    expect(todayEventsCalls).toHaveLength(1)

    const storeDeviceCalls = getSpy.mock.calls.filter(
      ([url]) => url === '/stores/store-1/devices',
    )
    expect(storeDeviceCalls).toHaveLength(1)
  })

  it('디바이스가 없는 매장은 디바이스 API를 호출하지 않아야 한다', async () => {
    const sessionsPage: PaginatedResponse<SessionSummaryWire> = {
      items: [],
      total: 0,
      offset: 0,
      limit: 50,
      has_next: false,
    }

    const storesPage = {
      items: [
        {
          id: 'store-empty',
          name: '빈매장',
          location: null,
          status: 'active',
          device_count: 0,
          active_session_count: 0,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
      total: 1,
      offset: 0,
      limit: 50,
      has_next: false,
    }

    const getSpy = vi.spyOn(apiClient, 'get')
    getSpy.mockImplementation((...args) => {
      const [url] = args as [string]

      if (url === '/fitting/sessions') {
        return Promise.resolve(axiosResponse(sessionsPage))
      }
      if (url === '/stores') {
        return Promise.resolve(axiosResponse(storesPage))
      }
      if (url === '/fitting/events/stats/today') {
        return Promise.resolve(axiosResponse({ total_events_today: 0 }))
      }

      throw new Error(`예상하지 못한 API 호출: ${url}`)
    })

    const metrics = await fetchMonitoringMetrics()

    expect(metrics.devices).toHaveLength(0)

    const deviceCalls = getSpy.mock.calls.filter(
      ([url]) => typeof url === 'string' && url.includes('/devices'),
    )
    expect(deviceCalls).toHaveLength(0)
  })

  it('페이지네이션이 존재하면 모든 페이지를 순회해 집계해야 한다', async () => {
    const sessionsPage1: PaginatedResponse<SessionSummaryWire> = {
      items: [
        {
          id: 'session-1',
          store_id: 'store-1',
          store_name: '강남점',
          device_id: 'device-1',
          device_code: 'MR-001',
          started_at: '2026-02-20T09:00:00Z',
          ended_at: null,
          duration_seconds: null,
          avg_fps: 30.0,
          p95_latency_ms: 30.0,
          error_count: 0,
          event_count: 5,
        },
      ],
      total: 2,
      offset: 0,
      limit: 1,
      has_next: true,
    }

    const sessionsPage2: PaginatedResponse<SessionSummaryWire> = {
      items: [
        {
          id: 'session-2',
          store_id: 'store-2',
          store_name: '해운대점',
          device_id: 'device-2',
          device_code: 'MR-002',
          started_at: '2026-02-20T09:10:00Z',
          ended_at: '2026-02-20T09:20:00Z',
          duration_seconds: 600,
          avg_fps: 20.0,
          p95_latency_ms: 50.0,
          error_count: 1,
          event_count: 2,
        },
      ],
      total: 2,
      offset: 1,
      limit: 1,
      has_next: false,
    }

    const storesPage1 = {
      items: [
        {
          id: 'store-1',
          name: '강남점',
          location: '서울',
          status: 'active',
          device_count: 0,
          active_session_count: 1,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
      total: 2,
      offset: 0,
      limit: 1,
      has_next: true,
    }

    const storesPage2 = {
      items: [
        {
          id: 'store-2',
          name: '해운대점',
          location: '부산',
          status: 'active',
          device_count: 1,
          active_session_count: 0,
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        },
      ],
      total: 2,
      offset: 1,
      limit: 1,
      has_next: false,
    }

    const store2Devices = [
      {
        id: 'device-2',
        store_id: 'store-2',
        device_code: 'MR-002',
        gpu_model: 'RTX 4070',
        status: 'online',
        last_heartbeat: '2026-02-20T10:00:00Z',
        created_at: '2026-01-01T00:00:00Z',
      },
    ]

    const getSpy = vi.spyOn(apiClient, 'get')
    getSpy.mockImplementation((...args) => {
      const [url, config] = args as [string, { params?: { offset?: number } } | undefined]
      const offset = config?.params?.offset ?? 0

      if (url === '/fitting/sessions') {
        return Promise.resolve(axiosResponse(offset === 0 ? sessionsPage1 : sessionsPage2))
      }
      if (url === '/stores') {
        return Promise.resolve(axiosResponse(offset === 0 ? storesPage1 : storesPage2))
      }
      if (url === '/fitting/events/stats/today') {
        return Promise.resolve(axiosResponse({ total_events_today: 19 }))
      }
      if (url === '/stores/store-2/devices') {
        return Promise.resolve(axiosResponse(store2Devices))
      }

      throw new Error(`예상하지 못한 API 호출: ${url}`)
    })

    const metrics = await fetchMonitoringMetrics()

    expect(metrics.total_active_sessions).toBe(1)
    expect(metrics.avg_fps).toBe(25)
    expect(metrics.avg_latency_ms).toBe(40)
    expect(metrics.total_events_today).toBe(19)
    expect(metrics.devices).toHaveLength(1)

    const sessionCalls = getSpy.mock.calls.filter(([url]) => url === '/fitting/sessions')
    expect(sessionCalls).toHaveLength(2)

    const storeCalls = getSpy.mock.calls.filter(([url]) => url === '/stores')
    expect(storeCalls).toHaveLength(2)
  })
})

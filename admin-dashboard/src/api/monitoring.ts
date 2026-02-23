/** 모니터링 API 호출 함수 모듈.
 *
 * 세션/매장/디바이스 API를 조합하여 모니터링 메트릭을 구성한다.
 * 전용 모니터링 엔드포인트가 생기면 해당 API로 교체한다.
 */

import { apiClient } from '@/api/client'
import { parseNullableNumber } from '@/lib/parsers'
import type { DeviceStatus, PaginatedResponse, SessionSummary } from '@/types'

// --- 모니터링 전용 타입 ---

/** 디바이스 상태 정보 */
export interface DeviceStatusInfo {
  device_id: string
  device_code: string
  store_id: string
  store_name: string
  status: DeviceStatus
  gpu_model: string | null
  last_heartbeat: string | null
}

/** FPS 히스토리 데이터 포인트 */
export interface FpsDataPoint {
  time: string
  fps: number
  latency: number
}

/** QoS 레벨 정보 (0=ULTRA ~ 4=MINIMAL) */
export interface QosLevelInfo {
  level: number
  label: string
  color: string
}

/** 모니터링 요약 메트릭 */
export interface MonitoringMetrics {
  devices: DeviceStatusInfo[]
  total_active_sessions: number
  avg_fps: number | null
  avg_latency_ms: number | null
  total_events_today: number
  fps_history: FpsDataPoint[]
  qos_level: number
}

/** QoS 레벨 상수 정의 */
export const QOS_LEVELS: readonly QosLevelInfo[] = [
  { level: 0, label: 'ULTRA', color: 'bg-emerald-500' },
  { level: 1, label: 'HIGH', color: 'bg-green-500' },
  { level: 2, label: 'MEDIUM', color: 'bg-yellow-500' },
  { level: 3, label: 'LOW', color: 'bg-orange-500' },
  { level: 4, label: 'MINIMAL', color: 'bg-red-500' },
] as const

/** 모니터링 세션 조회 페이지 크기 */
const SESSION_PAGE_LIMIT = 50

/** 매장 목록 조회 페이지 크기 */
const STORE_PAGE_LIMIT = 50

/** 페이징 조회 무한 루프 방지 상한 */
const MAX_PAGE_ITERATIONS = 100

/** 오늘 이벤트 집계 응답 Wire 타입 */
interface TodayEventStatsWire {
  total_events_today: number
}

// --- Wire 타입 (백엔드 응답 원시 형태) ---

/** 세션 Wire 타입: Decimal 필드가 문자열로 올 수 있다 */
interface SessionSummaryWire extends Omit<SessionSummary, 'avg_fps' | 'p95_latency_ms'> {
  avg_fps: number | string | null
  p95_latency_ms: number | string | null
}

/** 매장 Wire 타입 */
interface StoreWire {
  id: string
  name: string
  location: string | null
  status: string
  device_count: number
  active_session_count: number
  created_at: string
  updated_at: string
}

/** 디바이스 Wire 타입 */
interface DeviceWire {
  id: string
  store_id: string
  device_code: string
  gpu_model: string | null
  status: string
  last_heartbeat: string | null
  created_at: string
}

// --- 유틸리티 함수 ---

/** 문자열이 유효한 DeviceStatus 값인지 검증한다 */
function isDeviceStatus(value: string): value is DeviceStatus {
  return value === 'online' || value === 'offline' || value === 'error'
}

/** 평균 FPS 기반으로 QoS 레벨을 추정한다 */
function estimateQosLevel(avgFps: number | null): number {
  if (avgFps === null) return 2
  if (avgFps >= 28) return 0
  if (avgFps >= 24) return 1
  if (avgFps >= 18) return 2
  if (avgFps >= 12) return 3
  return 4
}

/** 페이지네이션 API를 끝까지 순회하여 전체 아이템을 반환한다 */
async function fetchAllPages<T>(
  path: string,
  pageLimit: number,
): Promise<T[]> {
  const allItems: T[] = []
  let offset = 0

  for (let iteration = 0; iteration < MAX_PAGE_ITERATIONS; iteration += 1) {
    const response = await apiClient.get<PaginatedResponse<T>>(path, {
      params: { limit: pageLimit, offset },
    })
    const page = response.data

    allItems.push(...page.items)

    const currentLimit = page.limit > 0 ? page.limit : pageLimit
    const reachedEnd = !page.has_next || page.items.length === 0 || allItems.length >= page.total
    if (reachedEnd) {
      break
    }

    offset += currentLimit
  }

  return allItems
}

// --- API 호출 ---

/** 모니터링 요약 메트릭을 조회한다 */
export async function fetchMonitoringMetrics(): Promise<MonitoringMetrics> {
  // 세션 데이터와 매장 데이터를 병렬로 조회한다
  const [sessions, stores, todayEventsResponse] = await Promise.all([
    fetchAllPages<SessionSummaryWire>('/fitting/sessions', SESSION_PAGE_LIMIT),
    fetchAllPages<StoreWire>('/stores', STORE_PAGE_LIMIT),
    apiClient.get<TodayEventStatsWire>('/fitting/events/stats/today'),
  ])

  // 활성 세션 수 집계
  const activeSessions = sessions.filter(
    (s) => s.ended_at === null,
  )

  // FPS 히스토리 데이터 구성
  const fpsHistory: FpsDataPoint[] = sessions
    .filter((s) => s.avg_fps !== null)
    .map((s) => ({
      time: s.started_at,
      fps: parseNullableNumber(s.avg_fps) ?? 0,
      latency: parseNullableNumber(s.p95_latency_ms) ?? 0,
    }))
    .sort((a, b) => new Date(a.time).getTime() - new Date(b.time).getTime())

  // 전체 평균 FPS 계산
  const fpsValues = fpsHistory.map((p) => p.fps)
  const avgFps = fpsValues.length > 0
    ? fpsValues.reduce((sum, v) => sum + v, 0) / fpsValues.length
    : null

  // 전체 평균 지연 시간 계산
  const latencyValues = fpsHistory.map((p) => p.latency).filter((v) => v > 0)
  const avgLatency = latencyValues.length > 0
    ? latencyValues.reduce((sum, v) => sum + v, 0) / latencyValues.length
    : null

  // 오늘 이벤트 수 합산 (백엔드 timestamp 기준 집계)
  const totalEventsToday = todayEventsResponse.data.total_events_today

  // 디바이스 정보 수집: 통계 쿼리가 포함된 매장 상세 대신 디바이스 목록 API만 호출한다
  const devices: DeviceStatusInfo[] = []

  const storesWithDevices = stores.filter((store) => store.device_count > 0)
  const storeDevicesPromises = storesWithDevices.map((store) =>
    apiClient
      .get<DeviceWire[]>(`/stores/${store.id}/devices`)
      .then((res) => ({ store, devices: res.data }))
      .catch((err: unknown) => {
        console.warn(`매장 ${store.id}(${store.name})의 디바이스 조회 실패:`, err)
        return null
      }),
  )
  const storeDevicesResults = await Promise.all(storeDevicesPromises)

  for (const result of storeDevicesResults) {
    if (!result) continue
    for (const device of result.devices) {
      devices.push({
        device_id: device.id,
        device_code: device.device_code,
        store_id: result.store.id,
        store_name: result.store.name,
        status: isDeviceStatus(device.status) ? device.status : 'offline',
        gpu_model: device.gpu_model,
        last_heartbeat: device.last_heartbeat,
      })
    }
  }

  return {
    devices,
    total_active_sessions: activeSessions.length,
    avg_fps: avgFps,
    avg_latency_ms: avgLatency,
    total_events_today: totalEventsToday,
    fps_history: fpsHistory,
    qos_level: estimateQosLevel(avgFps),
  }
}

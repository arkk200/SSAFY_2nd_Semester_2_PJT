/** 모니터링 페이지.
 *
 * 디바이스 상태, 실시간 FPS 차트, QoS 레벨, 지연 시간을 표시한다.
 * 5초 폴링으로 자동 갱신된다.
 */

import { Activity, Gauge, Timer, Zap } from 'lucide-react'
import { useMonitoring } from '@/hooks/use-monitoring'
import { formatDecimal } from '@/lib/formatters'
import {
  StatCard,
  FpsChart,
  QosIndicator,
  DeviceCardList,
} from '@/components/monitoring'

/**
 * 모니터링 대시보드 페이지
 *
 * 구성:
 * - 요약 카드 4개 (활성 세션, 평균 FPS, 평균 지연, 오늘 이벤트)
 * - FPS / 지연 시간 추이 차트 (Recharts, 5초 자동 갱신)
 * - QoS 레벨 인디케이터
 * - 디바이스 상태 카드 목록
 */
export function MonitoringPage(): React.ReactElement {
  const { data, isLoading, isError } = useMonitoring()

  return (
    <div className="space-y-6">
      {/* 페이지 헤더 */}
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">모니터링</h2>
        <div className="flex items-center gap-2 text-sm text-gray-500">
          <span className="relative flex h-2.5 w-2.5">
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-green-400 opacity-75" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-green-500" />
          </span>
          5초 자동 갱신
        </div>
      </div>

      {/* 로딩 상태 */}
      {isLoading && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div
              key={`skeleton-${String(i)}`}
              className="h-24 animate-pulse rounded-lg bg-gray-200"
            />
          ))}
        </div>
      )}

      {/* 에러 상태 */}
      {isError && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-6 text-center">
          <p className="text-red-600">
            모니터링 데이터를 불러오지 못했습니다. 잠시 후 자동으로 재시도합니다.
          </p>
        </div>
      )}

      {/* 메트릭 표시 */}
      {data && (
        <>
          {/* 요약 카드 */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            <StatCard
              icon={Activity}
              label="활성 세션"
              value={String(data.total_active_sessions)}
              color="bg-blue-500"
            />
            <StatCard
              icon={Gauge}
              label="평균 FPS"
              value={formatDecimal(data.avg_fps)}
              color="bg-green-500"
              subtitle="전체 세션 기준"
            />
            <StatCard
              icon={Timer}
              label="평균 지연 시간"
              value={
                data.avg_latency_ms !== null
                  ? `${formatDecimal(data.avg_latency_ms)} ms`
                  : '-'
              }
              color="bg-orange-500"
              subtitle="P95 기준"
            />
            <StatCard
              icon={Zap}
              label="오늘 이벤트"
              value={String(data.total_events_today)}
              color="bg-purple-500"
              subtitle="피팅 이벤트 합계"
            />
          </div>

          {/* 차트 + QoS 영역 */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <FpsChart data={data.fps_history} />
            </div>
            <div>
              <QosIndicator level={data.qos_level} />
            </div>
          </div>

          {/* 디바이스 상태 */}
          <DeviceCardList devices={data.devices} />
        </>
      )}
    </div>
  )
}

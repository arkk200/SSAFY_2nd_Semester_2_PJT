/** 세션 상세 정보 패널 및 상태 뱃지 컴포넌트.
 *
 * SessionsPage에서 추출한 세션 상세 표시 UI.
 */

import { formatDateTime, formatDecimal, formatDuration } from '@/lib/formatters'
import type { SessionSummary } from '@/types'

/** 세션 상태 뱃지 */
export function SessionStatusBadge({ session }: { session: SessionSummary }): React.ReactElement {
  const isActive = session.ended_at === null
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
        isActive
          ? 'bg-green-100 text-green-700'
          : 'bg-gray-100 text-gray-600'
      }`}
    >
      {isActive ? '진행 중' : '종료'}
    </span>
  )
}

interface SessionDetailPanelProps {
  session: SessionSummary
  onClose: () => void
}

/** 세션 상세 정보 사이드 패널 */
export function SessionDetailPanel({ session, onClose }: SessionDetailPanelProps): React.ReactElement {
  return (
    <div className="rounded-lg border bg-white p-6 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">세션 상세</h3>
        <button
          onClick={onClose}
          className="text-sm text-gray-400 hover:text-gray-600"
        >
          닫기
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <p className="text-gray-500">세션 ID</p>
          <p className="font-mono text-xs text-gray-900">{session.id}</p>
        </div>
        <div>
          <p className="text-gray-500">상태</p>
          <SessionStatusBadge session={session} />
        </div>
        <div>
          <p className="text-gray-500">매장</p>
          <p className="text-gray-900">{session.store_name}</p>
        </div>
        <div>
          <p className="text-gray-500">디바이스</p>
          <p className="font-mono text-gray-900">{session.device_code}</p>
        </div>
        <div>
          <p className="text-gray-500">시작 시각</p>
          <p className="text-gray-900">{formatDateTime(session.started_at)}</p>
        </div>
        <div>
          <p className="text-gray-500">종료 시각</p>
          <p className="text-gray-900">
            {session.ended_at ? formatDateTime(session.ended_at) : '-'}
          </p>
        </div>
        <div>
          <p className="text-gray-500">지속 시간</p>
          <p className="text-gray-900">{formatDuration(session.duration_seconds)}</p>
        </div>
        <div>
          <p className="text-gray-500">이벤트 수</p>
          <p className="text-gray-900">{session.event_count}건</p>
        </div>
      </div>

      {/* 성능 메트릭 */}
      <div className="mt-4 border-t pt-4">
        <h4 className="mb-2 text-sm font-medium text-gray-700">성능 메트릭</h4>
        <div className="grid grid-cols-3 gap-4 text-sm">
          <div>
            <p className="text-gray-500">평균 FPS</p>
            <p className="text-lg font-semibold text-gray-900">
              {formatDecimal(session.avg_fps)}
            </p>
          </div>
          <div>
            <p className="text-gray-500">P95 지연</p>
            <p className="text-lg font-semibold text-gray-900">
              {session.p95_latency_ms !== null
                ? formatDecimal(session.p95_latency_ms, 0) + 'ms'
                : '-'}
            </p>
          </div>
          <div>
            <p className="text-gray-500">오류 수</p>
            <p className={`text-lg font-semibold ${
              session.error_count > 0 ? 'text-red-600' : 'text-gray-900'
            }`}>
              {session.error_count}
            </p>
          </div>
        </div>
      </div>
    </div>
  )
}

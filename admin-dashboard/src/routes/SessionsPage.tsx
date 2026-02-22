/** 피팅 세션 목록 페이지 컴포넌트. */

import { useState } from 'react'
import { useSessions } from '@/hooks/use-sessions'
import { formatDateTime, formatDecimal, formatDuration } from '@/lib/formatters'
import type { SessionSummary } from '@/types'

/** 세션 상태 뱃지 스타일 */
function SessionStatusBadge({ session }: { session: SessionSummary }): React.ReactElement {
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

/**
 * 피팅 세션 목록 페이지
 * 세션 목록 조회, 상태 필터링, 페이지네이션을 제공한다.
 */
export function SessionsPage(): React.ReactElement {
  const [offset, setOffset] = useState(0)
  const [selectedSession, setSelectedSession] = useState<SessionSummary | null>(null)
  const limit = 20

  const { data, isLoading, isError } = useSessions({ offset, limit })

  return (
    <div className="space-y-6">
      {/* 헤더 */}
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">피팅 세션</h2>
        {data && (
          <p className="text-sm text-gray-500">총 {data.total}건</p>
        )}
      </div>

      {/* 테이블 */}
      {isLoading ? (
        <div className="py-12 text-center text-gray-500">로딩 중...</div>
      ) : isError ? (
        <div className="py-12 text-center text-red-500">데이터를 불러오지 못했습니다.</div>
      ) : !data || data.items.length === 0 ? (
        <div className="py-12 text-center text-gray-500">등록된 세션이 없습니다.</div>
      ) : (
        <>
          <div className="overflow-hidden rounded-lg border bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-gray-50">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">상태</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">매장</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">디바이스</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">시작 시각</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">지속 시간</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">이벤트</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">평균 FPS</th>
                  <th scope="col" className="px-4 py-3 font-medium text-gray-600">P95 지연</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data.items.map((session) => (
                  <tr
                    key={session.id}
                    role="button"
                    tabIndex={0}
                    onClick={() => { setSelectedSession(session) }}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        setSelectedSession(session)
                      }
                    }}
                    className={`cursor-pointer hover:bg-gray-50 ${
                      selectedSession?.id === session.id ? 'bg-blue-50' : ''
                    }`}
                  >
                    <td className="px-4 py-3">
                      <SessionStatusBadge session={session} />
                    </td>
                    <td className="px-4 py-3">{session.store_name}</td>
                    <td className="px-4 py-3 font-mono text-xs">{session.device_code}</td>
                    <td className="px-4 py-3">{formatDateTime(session.started_at)}</td>
                    <td className="px-4 py-3">{formatDuration(session.duration_seconds)}</td>
                    <td className="px-4 py-3">{session.event_count}건</td>
                    <td className="px-4 py-3">
                      {formatDecimal(session.avg_fps)}
                    </td>
                    <td className="px-4 py-3">
                      {session.p95_latency_ms !== null
                        ? formatDecimal(session.p95_latency_ms, 0) + 'ms'
                        : '-'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* 페이지네이션 */}
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-600">
              총 {data.total}건 중 {offset + 1}~{Math.min(offset + limit, data.total)}
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => { setOffset(Math.max(0, offset - limit)) }}
                disabled={offset === 0}
                className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
              >
                이전
              </button>
              <button
                onClick={() => { setOffset(offset + limit) }}
                disabled={!data.has_next}
                className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
              >
                다음
              </button>
            </div>
          </div>
        </>
      )}

      {/* 세션 상세 패널 */}
      {selectedSession && (
        <SessionDetailPanel
          session={selectedSession}
          onClose={() => { setSelectedSession(null) }}
        />
      )}
    </div>
  )
}

/** 세션 상세 정보 사이드 패널 */
function SessionDetailPanel({
  session,
  onClose,
}: {
  session: SessionSummary
  onClose: () => void
}): React.ReactElement {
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

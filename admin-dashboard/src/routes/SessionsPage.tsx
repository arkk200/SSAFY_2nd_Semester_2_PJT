/** 피팅 세션 목록 페이지 컴포넌트. */

import { useState } from 'react'
import type { SessionStatusFilter } from '@/api/sessions'
import { useSessions } from '@/hooks/use-sessions'
import { formatDateTime, formatDecimal, formatDuration } from '@/lib/formatters'
import { SessionDetailPanel, SessionStatusBadge } from '@/components/sessions/SessionDetailPanel'
import { TableSkeleton } from '@/components/PageSkeleton'
import type { SessionSummary } from '@/types'

/** 세션 상태 필터 값 */
type SessionFilter = '' | SessionStatusFilter

/**
 * 피팅 세션 목록 페이지
 * 세션 목록 조회, 상태 필터, 페이지네이션, 상세 패널을 제공한다.
 */
export function SessionsPage(): React.ReactElement {
  const [offset, setOffset] = useState(0)
  const [statusFilter, setStatusFilter] = useState<SessionFilter>('')
  const [selectedSession, setSelectedSession] = useState<SessionSummary | null>(null)
  const limit = 20

  const { data, isLoading, isError } = useSessions({
    offset,
    limit,
    status: statusFilter || undefined,
  })

  return (
    <div className="space-y-6">
      {/* 헤더 */}
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">피팅 세션</h2>
        {data && (
          <p className="text-sm text-gray-500">총 {data.total}건</p>
        )}
      </div>

      {/* 필터 */}
      <div className="flex gap-4">
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as SessionFilter)
            setOffset(0)
            setSelectedSession(null)
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          <option value="">전체 상태</option>
          <option value="active">진행 중</option>
          <option value="ended">종료</option>
        </select>
      </div>

      {/* 테이블 */}
      {isLoading ? (
        <TableSkeleton rows={8} />
      ) : isError ? (
        <div className="py-12 text-center text-red-500">데이터를 불러오지 못했습니다.</div>
      ) : !data || data.items.length === 0 ? (
        <div className="py-12 text-center text-gray-500">
          {statusFilter ? '해당 상태의 세션이 없습니다.' : '등록된 세션이 없습니다.'}
        </div>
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
                    <td className="px-4 py-3"><SessionStatusBadge session={session} /></td>
                    <td className="px-4 py-3">{session.store_name}</td>
                    <td className="px-4 py-3 font-mono text-xs">{session.device_code}</td>
                    <td className="px-4 py-3">{formatDateTime(session.started_at)}</td>
                    <td className="px-4 py-3">{formatDuration(session.duration_seconds)}</td>
                    <td className="px-4 py-3">{session.event_count}건</td>
                    <td className="px-4 py-3">{formatDecimal(session.avg_fps)}</td>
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

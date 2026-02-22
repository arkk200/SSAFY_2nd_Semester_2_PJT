/** 대시보드 요약 페이지 컴포넌트. */

import { useNavigate } from 'react-router-dom'
import { Activity, Clock, MonitorDot, Zap } from 'lucide-react'
import { useSessions } from '@/hooks/use-sessions'
import { formatDateTime, formatDuration } from '@/lib/formatters'
import type { SessionSummary } from '@/types'

/** 통계 카드 컴포넌트 */
function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: React.ElementType
  label: string
  value: string
  color: string
}): React.ReactElement {
  return (
    <div className="rounded-lg bg-white p-6 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`rounded-lg p-2 ${color}`}>
          <Icon className="h-5 w-5 text-white" />
        </div>
        <div>
          <p className="text-sm font-medium text-gray-500">{label}</p>
          <p className="mt-1 text-2xl font-bold text-gray-900">{value}</p>
        </div>
      </div>
    </div>
  )
}

/** 세션 통계를 계산한다. */
function computeStats(sessions: SessionSummary[]) {
  const activeSessions = sessions.filter((s) => s.ended_at === null).length
  const totalEvents = sessions.reduce((sum, s) => sum + s.event_count, 0)
  const fpsValues = sessions
    .filter((s) => s.avg_fps !== null)
    .map((s) => Number(s.avg_fps))
  const avgFps = fpsValues.length > 0
    ? (fpsValues.reduce((a, b) => a + b, 0) / fpsValues.length).toFixed(1)
    : '-'

  return { activeSessions, totalEvents, avgFps }
}

/**
 * 대시보드 요약 페이지
 * 핵심 지표(총 세션, 활성 세션, 이벤트 수, 평균 FPS)와 최근 세션 목록을 표시한다.
 */
export function DashboardPage(): React.ReactElement {
  const navigate = useNavigate()

  // 최근 세션 5건 조회
  const { data, isLoading, isError } = useSessions({ offset: 0, limit: 5 })

  const stats = data ? computeStats(data.items) : null

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-gray-900">대시보드</h2>

      {/* 통계 카드 */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        <StatCard
          icon={Activity}
          label="총 세션"
          value={isLoading ? '-' : String(data?.total ?? 0)}
          color="bg-blue-500"
        />
        <StatCard
          icon={MonitorDot}
          label="활성 세션"
          value={isLoading ? '-' : String(stats?.activeSessions ?? 0)}
          color="bg-green-500"
        />
        <StatCard
          icon={Clock}
          label="총 이벤트"
          value={isLoading ? '-' : String(stats?.totalEvents ?? 0)}
          color="bg-purple-500"
        />
        <StatCard
          icon={Zap}
          label="평균 FPS"
          value={isLoading ? '-' : (stats?.avgFps ?? '-')}
          color="bg-orange-500"
        />
      </div>

      {/* 최근 세션 */}
      <div className="rounded-lg bg-white shadow-sm">
        <div className="flex items-center justify-between border-b px-6 py-4">
          <h3 className="text-lg font-semibold text-gray-900">최근 세션</h3>
          <button
            onClick={() => { navigate('/sessions') }}
            className="text-sm text-blue-600 hover:text-blue-800"
          >
            전체 보기
          </button>
        </div>

        {isLoading ? (
          <div className="p-6 text-center text-gray-500">로딩 중...</div>
        ) : isError ? (
          <div className="p-6 text-center text-red-500">데이터를 불러오지 못했습니다.</div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-6 text-center text-gray-500">등록된 세션이 없습니다.</div>
        ) : (
          <div className="overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-gray-50">
                <tr>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">상태</th>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">매장</th>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">디바이스</th>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">시작</th>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">지속 시간</th>
                  <th scope="col" className="px-6 py-3 font-medium text-gray-600">이벤트</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data.items.map((session) => (
                  <tr key={session.id} className="hover:bg-gray-50">
                    <td className="px-6 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                          session.ended_at === null
                            ? 'bg-green-100 text-green-700'
                            : 'bg-gray-100 text-gray-600'
                        }`}
                      >
                        {session.ended_at === null ? '진행 중' : '종료'}
                      </span>
                    </td>
                    <td className="px-6 py-3">{session.store_name}</td>
                    <td className="px-6 py-3 font-mono text-xs">{session.device_code}</td>
                    <td className="px-6 py-3">{formatDateTime(session.started_at)}</td>
                    <td className="px-6 py-3">{formatDuration(session.duration_seconds)}</td>
                    <td className="px-6 py-3">{session.event_count}건</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

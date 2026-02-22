/** 실시간 FPS 추이 차트 컴포넌트.
 *
 * Recharts LineChart를 사용하여 FPS와 지연 시간 추이를 시각화한다.
 * 5초 폴링으로 자동 갱신되는 데이터를 반영한다.
 */

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { FpsDataPoint } from '@/api/monitoring'

/** FPS 차트 Props */
interface FpsChartProps {
  data: FpsDataPoint[]
}

/** 시간 문자열을 HH:mm 형식으로 변환한다 */
function formatTime(timeStr: string): string {
  const date = new Date(timeStr)
  return date.toLocaleTimeString('ko-KR', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** FPS 추이 라인 차트 */
export function FpsChart({ data }: FpsChartProps): React.ReactElement {
  // 최근 20개 데이터 포인트만 표시한다
  const displayData = data.slice(-20).map((point) => ({
    ...point,
    timeLabel: formatTime(point.time),
  }))

  return (
    <div className="rounded-lg bg-white p-6 shadow-sm">
      <h3 className="mb-4 text-lg font-semibold text-gray-900">
        FPS / 지연 시간 추이
      </h3>
      {displayData.length === 0 ? (
        <div className="flex h-64 items-center justify-center text-gray-400">
          데이터가 없습니다.
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={displayData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
            <XAxis
              dataKey="timeLabel"
              tick={{ fontSize: 12, fill: '#6b7280' }}
              tickLine={false}
            />
            <YAxis
              yAxisId="fps"
              orientation="left"
              tick={{ fontSize: 12, fill: '#6b7280' }}
              tickLine={false}
              label={{
                value: 'FPS',
                angle: -90,
                position: 'insideLeft',
                style: { fontSize: 12, fill: '#6b7280' },
              }}
            />
            <YAxis
              yAxisId="latency"
              orientation="right"
              tick={{ fontSize: 12, fill: '#6b7280' }}
              tickLine={false}
              label={{
                value: 'ms',
                angle: 90,
                position: 'insideRight',
                style: { fontSize: 12, fill: '#6b7280' },
              }}
            />
            <Tooltip
              contentStyle={{
                borderRadius: '8px',
                border: '1px solid #e5e7eb',
                fontSize: '13px',
              }}
              formatter={(value: number, name: string) => {
                const label = name === 'fps' ? 'FPS' : '지연 시간'
                const unit = name === 'fps' ? '' : ' ms'
                return [`${value.toFixed(1)}${unit}`, label]
              }}
            />
            <Legend
              formatter={(value: string) =>
                value === 'fps' ? 'FPS' : '지연 시간 (ms)'
              }
            />
            <Line
              yAxisId="fps"
              type="monotone"
              dataKey="fps"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={{ r: 3 }}
              activeDot={{ r: 5 }}
            />
            <Line
              yAxisId="latency"
              type="monotone"
              dataKey="latency"
              stroke="#f59e0b"
              strokeWidth={2}
              dot={{ r: 3 }}
              activeDot={{ r: 5 }}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}

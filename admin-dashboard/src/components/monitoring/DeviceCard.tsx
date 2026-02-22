/** 디바이스 상태 카드 컴포넌트.
 *
 * 개별 디바이스의 온라인/오프라인 상태, GPU 모델, 마지막 하트비트를 표시한다.
 */

import { Cpu, Wifi, WifiOff, AlertTriangle } from 'lucide-react'
import type { DeviceStatusInfo } from '@/api/monitoring'

/** 디바이스 카드 Props */
interface DeviceCardProps {
  device: DeviceStatusInfo
}

/** 상태별 스타일 매핑 */
const STATUS_STYLES = {
  online: {
    icon: Wifi,
    badge: 'bg-green-100 text-green-700',
    label: '온라인',
    dot: 'bg-green-500',
  },
  offline: {
    icon: WifiOff,
    badge: 'bg-gray-100 text-gray-600',
    label: '오프라인',
    dot: 'bg-gray-400',
  },
  error: {
    icon: AlertTriangle,
    badge: 'bg-red-100 text-red-700',
    label: '오류',
    dot: 'bg-red-500',
  },
} as const

/** 마지막 하트비트 시간을 상대 시간으로 변환한다 */
function formatRelativeTime(dateStr: string | null): string {
  if (!dateStr) return '정보 없음'

  const now = new Date()
  const date = new Date(dateStr)
  const diffMs = now.getTime() - date.getTime()
  const diffSec = Math.floor(diffMs / 1000)

  if (diffSec < 60) return String(diffSec) + '초 전'
  const diffMin = Math.floor(diffSec / 60)
  if (diffMin < 60) return String(diffMin) + '분 전'
  const diffHour = Math.floor(diffMin / 60)
  if (diffHour < 24) return String(diffHour) + '시간 전'
  const diffDay = Math.floor(diffHour / 24)
  return String(diffDay) + '일 전'
}

/** 개별 디바이스 상태 카드 */
export function DeviceCard({ device }: DeviceCardProps): React.ReactElement {
  const style = STATUS_STYLES[device.status]
  const StatusIcon = style.icon

  return (
    <div className="rounded-lg border bg-white p-4 shadow-sm transition-shadow hover:shadow-md">
      {/* 헤더: 디바이스 코드 + 상태 뱃지 */}
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className={`h-2.5 w-2.5 rounded-full ${style.dot}`} />
          <span className="font-mono text-sm font-semibold text-gray-900">
            {device.device_code}
          </span>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${style.badge}`}
        >
          <StatusIcon className="h-3 w-3" />
          {style.label}
        </span>
      </div>

      {/* 상세 정보 */}
      <div className="space-y-2 text-sm text-gray-600">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-gray-400" />
          <span>{device.gpu_model ?? 'GPU 정보 없음'}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-400">매장</span>
          <span className="text-xs font-medium text-gray-700">
            {device.store_name}
          </span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-400">마지막 하트비트</span>
          <span className="text-xs text-gray-500">
            {formatRelativeTime(device.last_heartbeat)}
          </span>
        </div>
      </div>
    </div>
  )
}

/** 디바이스 카드 목록 Props */
interface DeviceCardListProps {
  devices: DeviceStatusInfo[]
}

/** 디바이스 카드 목록: 디바이스가 없을 때 빈 상태를 표시한다 */
export function DeviceCardList({ devices }: DeviceCardListProps): React.ReactElement {
  if (devices.length === 0) {
    return (
      <div className="rounded-lg bg-white p-6 shadow-sm">
        <h3 className="mb-4 text-lg font-semibold text-gray-900">
          디바이스 상태
        </h3>
        <div className="flex h-32 items-center justify-center text-gray-400">
          등록된 디바이스가 없습니다.
        </div>
      </div>
    )
  }

  // 상태 요약: 온라인/오프라인/오류 수
  const onlineCount = devices.filter((d) => d.status === 'online').length
  const offlineCount = devices.filter((d) => d.status === 'offline').length
  const errorCount = devices.filter((d) => d.status === 'error').length

  return (
    <div className="rounded-lg bg-white p-6 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">디바이스 상태</h3>
        <div className="flex gap-3 text-xs">
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-green-500" />
            온라인 {onlineCount}
          </span>
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-gray-400" />
            오프라인 {offlineCount}
          </span>
          {errorCount > 0 && (
            <span className="flex items-center gap-1">
              <span className="h-2 w-2 rounded-full bg-red-500" />
              오류 {errorCount}
            </span>
          )}
        </div>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
        {devices.map((device) => (
          <DeviceCard key={device.device_id} device={device} />
        ))}
      </div>
    </div>
  )
}

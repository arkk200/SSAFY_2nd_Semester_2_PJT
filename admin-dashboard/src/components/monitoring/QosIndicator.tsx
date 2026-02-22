/** QoS 레벨 인디케이터 컴포넌트.
 *
 * 현재 QoS 레벨(0=ULTRA ~ 4=MINIMAL)을 색상 코딩으로 표시한다.
 * FPS 기반 5단계 품질 자동 조절 상태를 시각화한다.
 */

import { Signal } from 'lucide-react'
import { QOS_LEVELS } from '@/api/monitoring'
import type { QosLevelInfo } from '@/api/monitoring'

/** QoS 인디케이터 Props */
interface QosIndicatorProps {
  level: number
}

/** QoS 레벨 텍스트 색상 매핑 */
const QOS_TEXT_COLORS: Record<number, string> = {
  0: 'text-emerald-600',
  1: 'text-green-600',
  2: 'text-yellow-600',
  3: 'text-orange-600',
  4: 'text-red-600',
}

/** QoS 레벨 배경 색상 매핑 (활성 단계 표시용) */
const QOS_BG_ACTIVE: Record<number, string> = {
  0: 'bg-emerald-500',
  1: 'bg-green-500',
  2: 'bg-yellow-500',
  3: 'bg-orange-500',
  4: 'bg-red-500',
}

/** 개별 QoS 단계 막대 */
function QosLevelBar({
  levelInfo,
  isActive,
  isCurrent,
}: {
  levelInfo: QosLevelInfo
  isActive: boolean
  isCurrent: boolean
}): React.ReactElement {
  return (
    <div className="flex flex-col items-center gap-1">
      <div
        className={`h-3 w-full rounded-sm transition-all ${
          isActive
            ? QOS_BG_ACTIVE[levelInfo.level] ?? 'bg-gray-400'
            : 'bg-gray-200'
        } ${isCurrent ? 'ring-2 ring-offset-1 ring-gray-400' : ''}`}
      />
      <span
        className={`text-[10px] font-medium ${
          isCurrent
            ? QOS_TEXT_COLORS[levelInfo.level] ?? 'text-gray-500'
            : 'text-gray-400'
        }`}
      >
        {levelInfo.label}
      </span>
    </div>
  )
}

/** QoS 레벨 인디케이터 */
export function QosIndicator({ level }: QosIndicatorProps): React.ReactElement {
  // 범위 안전 보장: 유효하지 않은 레벨은 MEDIUM(2)으로 폴백한다
  const safeLevel = level >= 0 && level <= 4 ? level : 2
  const currentLevel = QOS_LEVELS[safeLevel] as QosLevelInfo
  const textColor = QOS_TEXT_COLORS[safeLevel] ?? 'text-gray-600'

  return (
    <div className="rounded-lg bg-white p-6 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold text-gray-900">QoS 레벨</h3>
        <div className="flex items-center gap-2">
          <Signal className={`h-5 w-5 ${textColor}`} />
          <span className={`text-sm font-bold ${textColor}`}>
            {currentLevel.label}
          </span>
        </div>
      </div>

      {/* QoS 레벨 바 */}
      <div className="grid grid-cols-5 gap-2">
        {QOS_LEVELS.map((levelInfo) => (
          <QosLevelBar
            key={levelInfo.level}
            levelInfo={levelInfo}
            isActive={levelInfo.level <= level}
            isCurrent={levelInfo.level === level}
          />
        ))}
      </div>

      <p className="mt-3 text-xs text-gray-500">
        FPS 기반 자동 품질 조절 (0=최고 ~ 4=최저)
      </p>
    </div>
  )
}

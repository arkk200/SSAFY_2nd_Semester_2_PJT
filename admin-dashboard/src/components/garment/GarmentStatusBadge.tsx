/** 의류 상태 뱃지 컴포넌트. GarmentsPage, GarmentDetailPage에서 공통 사용. */

import { STATUS_LABELS } from '@/lib/constants'
import type { GarmentStatus } from '@/types'

/** 상태별 스타일 매핑 */
const STATUS_STYLES: Record<GarmentStatus, string> = {
  active: 'bg-green-100 text-green-700',
  draft: 'bg-yellow-100 text-yellow-700',
  inactive: 'bg-gray-100 text-gray-600',
}

export function GarmentStatusBadge({ status }: { status: GarmentStatus }): React.ReactElement {
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[status]}`}>
      {STATUS_LABELS[status] ?? status}
    </span>
  )
}

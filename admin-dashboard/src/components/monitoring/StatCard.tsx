/** 모니터링 통계 카드 컴포넌트. */

/** 통계 카드 Props */
interface StatCardProps {
  icon: React.ElementType
  label: string
  value: string
  color: string
  subtitle?: string
}

/** 단일 통계 수치를 표시하는 카드 */
export function StatCard({
  icon: Icon,
  label,
  value,
  color,
  subtitle,
}: StatCardProps): React.ReactElement {
  return (
    <div className="rounded-lg bg-white p-6 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`rounded-lg p-2 ${color}`}>
          <Icon className="h-5 w-5 text-white" />
        </div>
        <div>
          <p className="text-sm font-medium text-gray-500">{label}</p>
          <p className="mt-1 text-2xl font-bold text-gray-900">{value}</p>
          {subtitle && (
            <p className="mt-0.5 text-xs text-gray-400">{subtitle}</p>
          )}
        </div>
      </div>
    </div>
  )
}

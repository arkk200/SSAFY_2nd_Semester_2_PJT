/**
 * 대시보드 페이지
 * 매장 현황, 세션 통계, 디바이스 상태 요약을 표시한다.
 * Phase 2에서 실제 API 연동 및 차트 구현 예정
 */
export function DashboardPage(): React.ReactElement {
  return (
    <div>
      <h2 className="mb-4 text-2xl font-bold text-gray-900">대시보드</h2>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        {['활성 매장', '온라인 디바이스', '진행 중 세션', '오늘 이벤트'].map((title) => (
          <div key={title} className="rounded-lg bg-white p-6 shadow-sm">
            <p className="text-sm font-medium text-gray-500">{title}</p>
            <p className="mt-2 text-3xl font-bold text-gray-900">-</p>
          </div>
        ))}
      </div>
    </div>
  )
}

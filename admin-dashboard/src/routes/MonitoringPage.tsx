/**
 * 모니터링 페이지
 * 디바이스 상태, 실시간 FPS, 지연 시간, 오류율을 모니터링한다.
 * Phase 2에서 Prometheus 연동 및 실시간 차트 구현 예정
 */
export function MonitoringPage(): React.ReactElement {
  return (
    <div>
      <h2 className="mb-4 text-2xl font-bold text-gray-900">모니터링</h2>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {['디바이스 상태', '실시간 FPS', '지연 시간 추이', '오류율'].map((title) => (
          <div key={title} className="rounded-lg bg-white p-6 shadow-sm">
            <h3 className="mb-2 text-lg font-semibold text-gray-900">{title}</h3>
            <p className="text-sm text-gray-500">데이터 로딩 중...</p>
          </div>
        ))}
      </div>
    </div>
  )
}

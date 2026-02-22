/**
 * 의류 관리 페이지
 * 의류 목록 조회, 등록, 수정, 상태 변경 기능을 제공한다.
 * Phase 2에서 실제 API 연동 및 테이블/폼 구현 예정
 */
export function GarmentsPage(): React.ReactElement {
  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">의류 관리</h2>
        <button
          type="button"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          의류 등록
        </button>
      </div>
      <div className="rounded-lg bg-white p-6 shadow-sm">
        <p className="text-sm text-gray-500">의류 목록이 여기에 표시됩니다.</p>
      </div>
    </div>
  )
}

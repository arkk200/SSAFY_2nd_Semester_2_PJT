import { useParams } from 'react-router-dom'

/**
 * 의류 상세 페이지
 * 의류 정보, 사이즈, 재질 속성을 상세히 표시한다.
 * Phase 2에서 실제 API 연동 및 상세 UI 구현 예정
 */
export function GarmentDetailPage(): React.ReactElement {
  // URL 파라미터에서 의류 ID 추출
  const { id } = useParams<{ id: string }>()

  return (
    <div>
      <h2 className="mb-4 text-2xl font-bold text-gray-900">의류 상세</h2>
      <div className="rounded-lg bg-white p-6 shadow-sm">
        <p className="text-sm text-gray-500">의류 ID: {id}</p>
        <p className="mt-2 text-sm text-gray-500">Phase 2에서 의류 상세 정보를 표시합니다.</p>
      </div>
    </div>
  )
}

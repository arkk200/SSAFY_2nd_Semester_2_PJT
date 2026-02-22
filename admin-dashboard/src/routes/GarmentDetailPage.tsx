/** 의류 상세 페이지 컴포넌트. */

import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useGarmentDetail } from '@/hooks/use-garments'

/** 카테고리 한국어 레이블 매핑 */
const CATEGORY_LABELS: Record<string, string> = {
  tshirt: '티셔츠',
  shirt: '셔츠',
  jacket: '재킷',
  pants: '바지',
}

/** 상태 한국어 레이블 매핑 */
const STATUS_LABELS: Record<string, string> = {
  draft: '초안',
  active: '활성',
  inactive: '비활성',
}

/**
 * 의류 상세 페이지
 * URL 파라미터의 SKU를 기반으로 의류 상세 정보를 표시한다.
 * 기본 정보, 사이즈 차트, 재질 파라미터 카드로 구성된다.
 */
export function GarmentDetailPage(): React.ReactElement {
  const { id: sku } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { data: garment, isLoading, isError } = useGarmentDetail(sku ?? '')

  if (isLoading) {
    return <div className="py-12 text-center text-gray-500">로딩 중...</div>
  }

  if (isError || !garment) {
    return (
      <div className="py-12 text-center">
        <p className="text-red-500">의류 정보를 불러오지 못했습니다.</p>
        <button
          onClick={() => { navigate('/garments') }}
          className="mt-4 text-sm text-gray-600 hover:text-gray-900"
        >
          목록으로 돌아가기
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* 헤더 */}
      <div className="flex items-center gap-4">
        <button
          onClick={() => { navigate('/garments') }}
          className="rounded-lg p-2 hover:bg-gray-100"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div>
          <h2 className="text-2xl font-bold text-gray-900">{garment.name}</h2>
          <p className="text-sm text-gray-500">SKU: {garment.sku_code}</p>
        </div>
      </div>

      {/* 기본 정보 */}
      <div className="rounded-lg border bg-white p-6">
        <h3 className="mb-4 text-lg font-semibold">기본 정보</h3>
        <dl className="grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
          <div>
            <dt className="text-gray-500">브랜드</dt>
            <dd className="mt-1 font-medium">{garment.brand}</dd>
          </div>
          <div>
            <dt className="text-gray-500">카테고리</dt>
            <dd className="mt-1 font-medium">{CATEGORY_LABELS[garment.category] ?? garment.category}</dd>
          </div>
          <div>
            <dt className="text-gray-500">상태</dt>
            <dd className="mt-1">
              <span
                className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                  garment.status === 'active'
                    ? 'bg-green-100 text-green-700'
                    : garment.status === 'draft'
                      ? 'bg-yellow-100 text-yellow-700'
                      : 'bg-gray-100 text-gray-600'
                }`}
              >
                {STATUS_LABELS[garment.status] ?? garment.status}
              </span>
            </dd>
          </div>
          <div>
            <dt className="text-gray-500">등록일</dt>
            <dd className="mt-1 font-medium">{new Date(garment.created_at).toLocaleDateString('ko-KR')}</dd>
          </div>
        </dl>
        {garment.description && (
          <div className="mt-4">
            <dt className="text-sm text-gray-500">설명</dt>
            <dd className="mt-1 text-sm">{garment.description}</dd>
          </div>
        )}
      </div>

      {/* 사이즈 차트 */}
      {garment.sizes.length > 0 && (
        <div className="rounded-lg border bg-white p-6">
          <h3 className="mb-4 text-lg font-semibold">사이즈 차트</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b bg-gray-50">
                <tr>
                  <th className="px-4 py-2 text-left">사이즈</th>
                  <th className="px-4 py-2 text-right">가슴 (cm)</th>
                  <th className="px-4 py-2 text-right">어깨 (cm)</th>
                  <th className="px-4 py-2 text-right">허리 (cm)</th>
                  <th className="px-4 py-2 text-right">소매 (cm)</th>
                  <th className="px-4 py-2 text-right">총장 (cm)</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {garment.sizes.map((size) => (
                  <tr key={size.id}>
                    <td className="px-4 py-2 font-medium">{size.size_label}</td>
                    <td className="px-4 py-2 text-right">{size.chest_cm}</td>
                    <td className="px-4 py-2 text-right">{size.shoulder_cm}</td>
                    <td className="px-4 py-2 text-right">{size.waist_cm}</td>
                    <td className="px-4 py-2 text-right">{size.sleeve_cm}</td>
                    <td className="px-4 py-2 text-right">{size.length_cm}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 재질 파라미터 */}
      {garment.material && (
        <div className="rounded-lg border bg-white p-6">
          <h3 className="mb-4 text-lg font-semibold">재질 파라미터</h3>
          <dl className="grid grid-cols-2 gap-4 text-sm md:grid-cols-3">
            <div>
              <dt className="text-gray-500">재질 그룹</dt>
              <dd className="mt-1 font-medium">{garment.material.material_group}</dd>
            </div>
            <div>
              <dt className="text-gray-500">경사 신축률</dt>
              <dd className="mt-1 font-medium">{garment.material.stretch_warp}</dd>
            </div>
            <div>
              <dt className="text-gray-500">위사 신축률</dt>
              <dd className="mt-1 font-medium">{garment.material.stretch_weft}</dd>
            </div>
            <div>
              <dt className="text-gray-500">굽힘 강성</dt>
              <dd className="mt-1 font-medium">{garment.material.bending_stiffness}</dd>
            </div>
            <div>
              <dt className="text-gray-500">전단 계수</dt>
              <dd className="mt-1 font-medium">{garment.material.shear_coeff}</dd>
            </div>
            <div>
              <dt className="text-gray-500">면적 밀도 (g/m2)</dt>
              <dd className="mt-1 font-medium">{garment.material.areal_density}</dd>
            </div>
            <div>
              <dt className="text-gray-500">품질 등급</dt>
              <dd className="mt-1 font-medium">{garment.material.quality_grade}</dd>
            </div>
          </dl>
        </div>
      )}
    </div>
  )
}

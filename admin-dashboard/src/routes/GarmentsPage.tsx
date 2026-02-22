/** 의류 목록 페이지 컴포넌트. */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { useGarments } from '@/hooks/use-garments'
import { CATEGORY_LABELS, STATUS_LABELS } from '@/lib/constants'
import { TableSkeleton } from '@/components/PageSkeleton'
import { GarmentStatusBadge } from '@/components/garment/GarmentStatusBadge'

/** 카테고리 필터 옵션 */
const CATEGORIES: { value: string; label: string }[] = [
  { value: '', label: '전체 카테고리' },
  ...Object.entries(CATEGORY_LABELS).map(([value, label]) => ({ value, label })),
]

/** 상태 필터 옵션 */
const STATUSES: { value: string; label: string }[] = [
  { value: '', label: '전체 상태' },
  ...Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label })),
]

/**
 * 의류 관리 페이지
 * 의류 목록 조회, 카테고리 필터, 페이지네이션, 등록 이동 기능을 제공한다.
 */
export function GarmentsPage(): React.ReactElement {
  const navigate = useNavigate()
  const [offset, setOffset] = useState(0)
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('')
  const limit = 20

  const { data, isLoading, isError } = useGarments({
    offset,
    limit,
    category: category || undefined,
    status: status || undefined,
  })

  return (
    <div className="space-y-6">
      {/* 헤더 */}
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-900">의류 관리</h2>
        <button
          onClick={() => { navigate('/garments/new') }}
          className="flex items-center gap-2 rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800"
        >
          <Plus className="h-4 w-4" />
          의류 등록
        </button>
      </div>

      {/* 필터 */}
      <div className="flex gap-4">
        <select
          value={category}
          onChange={(e) => {
            setCategory(e.target.value)
            setOffset(0)
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
        <select
          value={status}
          onChange={(e) => {
            setStatus(e.target.value)
            setOffset(0)
          }}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm"
        >
          {STATUSES.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      {/* 테이블 */}
      {isLoading ? (
        <TableSkeleton rows={8} />
      ) : isError ? (
        <div className="py-12 text-center text-red-500">데이터를 불러오지 못했습니다.</div>
      ) : !data || data.items.length === 0 ? (
        <div className="py-12 text-center text-gray-500">등록된 의류가 없습니다.</div>
      ) : (
        <>
          <div className="overflow-hidden rounded-lg border bg-white">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-gray-50">
                <tr>
                  <th className="px-4 py-3 font-medium text-gray-600">SKU</th>
                  <th className="px-4 py-3 font-medium text-gray-600">브랜드</th>
                  <th className="px-4 py-3 font-medium text-gray-600">이름</th>
                  <th className="px-4 py-3 font-medium text-gray-600">카테고리</th>
                  <th className="px-4 py-3 font-medium text-gray-600">상태</th>
                  <th className="px-4 py-3 font-medium text-gray-600">사이즈</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {data.items.map((garment) => (
                  <tr
                    key={garment.id}
                    onClick={() => { navigate(`/garments/${garment.sku_code}`) }}
                    className="cursor-pointer hover:bg-gray-50"
                  >
                    <td className="px-4 py-3 font-mono text-sm">{garment.sku_code}</td>
                    <td className="px-4 py-3">{garment.brand}</td>
                    <td className="px-4 py-3">{garment.name}</td>
                    <td className="px-4 py-3">{CATEGORY_LABELS[garment.category] ?? garment.category}</td>
                    <td className="px-4 py-3">
                      <GarmentStatusBadge status={garment.status} />
                    </td>
                    <td className="px-4 py-3">{garment.size_count}종</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* 페이지네이션 */}
          <div className="flex items-center justify-between">
            <p className="text-sm text-gray-600">
              총 {data.total}건 중 {offset + 1}~{Math.min(offset + limit, data.total)}
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => { setOffset(Math.max(0, offset - limit)) }}
                disabled={offset === 0}
                className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
              >
                이전
              </button>
              <button
                onClick={() => { setOffset(offset + limit) }}
                disabled={!data.has_next}
                className="rounded-lg border px-3 py-1.5 text-sm disabled:opacity-50"
              >
                다음
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

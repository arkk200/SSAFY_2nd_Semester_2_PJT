/** 의류 등록 페이지 컴포넌트. */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useCreateGarment } from '@/hooks/use-garments'
import type { GarmentCategory, SizeLabel } from '@/types'

/** 카테고리 선택 옵션 */
const CATEGORIES: { value: GarmentCategory; label: string }[] = [
  { value: 'tshirt', label: '티셔츠' },
  { value: 'shirt', label: '셔츠' },
  { value: 'jacket', label: '재킷' },
  { value: 'pants', label: '바지' },
]

/** 사이즈 행 입력 상태 인터페이스 */
interface SizeRow {
  size_label: SizeLabel
  chest_cm: string
  shoulder_cm: string
  waist_cm: string
  sleeve_cm: string
  length_cm: string
}

/** 빈 사이즈 행 초기값 */
const emptySizeRow: SizeRow = {
  size_label: 'M',
  chest_cm: '',
  shoulder_cm: '',
  waist_cm: '',
  sleeve_cm: '',
  length_cm: '',
}

/**
 * 의류 등록 페이지
 * 기본 정보와 사이즈 정보를 입력받아 의류를 등록한다.
 * useState 기반 폼 상태 관리를 사용한다.
 */
export function GarmentCreatePage(): React.ReactElement {
  const navigate = useNavigate()
  const createMutation = useCreateGarment()

  // 기본 정보 상태
  const [skuCode, setSkuCode] = useState('')
  const [brand, setBrand] = useState('')
  const [category, setCategory] = useState<GarmentCategory>('tshirt')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')

  // 사이즈 정보 상태
  const [sizes, setSizes] = useState<SizeRow[]>([{ ...emptySizeRow }])

  // 에러 상태
  const [error, setError] = useState<string | null>(null)

  /** 사이즈 행을 추가한다. */
  const addSizeRow = () => {
    setSizes([...sizes, { ...emptySizeRow }])
  }

  /** 특정 사이즈 행의 필드를 업데이트한다. */
  const updateSizeRow = (index: number, field: keyof SizeRow, value: string) => {
    const updated = [...sizes]
    const target = updated[index]
    if (target) {
      updated[index] = { ...target, [field]: value }
      setSizes(updated)
    }
  }

  /** 특정 사이즈 행을 삭제한다. (최소 1행 유지) */
  const removeSizeRow = (index: number) => {
    if (sizes.length <= 1) return
    setSizes(sizes.filter((_, i) => i !== index))
  }

  /** 폼 제출 핸들러 */
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    // 기본 정보 필수값 검증
    if (!skuCode || !brand || !name) {
      setError('SKU 코드, 브랜드, 이름은 필수입니다.')
      return
    }

    // 사이즈 데이터를 숫자로 변환
    const sizePayload = sizes.map((s) => ({
      size_label: s.size_label,
      chest_cm: Number(s.chest_cm),
      shoulder_cm: Number(s.shoulder_cm),
      waist_cm: Number(s.waist_cm),
      sleeve_cm: Number(s.sleeve_cm),
      length_cm: Number(s.length_cm),
    }))

    // 치수 값 양수 검증
    for (const s of sizePayload) {
      if (s.chest_cm <= 0 || s.shoulder_cm <= 0 || s.waist_cm <= 0 || s.sleeve_cm <= 0 || s.length_cm <= 0) {
        setError('모든 치수는 0보다 큰 값이어야 합니다.')
        return
      }
    }

    try {
      await createMutation.mutateAsync({
        sku_code: skuCode,
        brand,
        category,
        name,
        description: description || undefined,
        sizes: sizePayload,
      })
      navigate('/garments')
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : '의류 등록에 실패했습니다.'
      setError(message)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      {/* 헤더 */}
      <div className="flex items-center gap-4">
        <button onClick={() => { navigate('/garments') }} className="rounded-lg p-2 hover:bg-gray-100">
          <ArrowLeft className="h-5 w-5" />
        </button>
        <h2 className="text-2xl font-bold text-gray-900">의류 등록</h2>
      </div>

      {/* 에러 메시지 */}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-600">
          {error}
        </div>
      )}

      <form onSubmit={(e) => { void handleSubmit(e) }} className="space-y-6">
        {/* 기본 정보 섹션 */}
        <div className="rounded-lg border bg-white p-6">
          <h3 className="mb-4 text-lg font-semibold">기본 정보</h3>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">SKU 코드 *</label>
              <input
                type="text"
                value={skuCode}
                onChange={(e) => { setSkuCode(e.target.value) }}
                className="w-full rounded-lg border px-3 py-2 text-sm"
                placeholder="예: TSH-NK-001"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">브랜드 *</label>
              <input
                type="text"
                value={brand}
                onChange={(e) => { setBrand(e.target.value) }}
                className="w-full rounded-lg border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">카테고리 *</label>
              <select
                value={category}
                onChange={(e) => { setCategory(e.target.value as GarmentCategory) }}
                className="w-full rounded-lg border px-3 py-2 text-sm"
              >
                {CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>{c.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-sm font-medium text-gray-700">이름 *</label>
              <input
                type="text"
                value={name}
                onChange={(e) => { setName(e.target.value) }}
                className="w-full rounded-lg border px-3 py-2 text-sm"
              />
            </div>
            <div className="col-span-2">
              <label className="mb-1 block text-sm font-medium text-gray-700">설명</label>
              <textarea
                value={description}
                onChange={(e) => { setDescription(e.target.value) }}
                rows={3}
                className="w-full rounded-lg border px-3 py-2 text-sm"
              />
            </div>
          </div>
        </div>

        {/* 사이즈 정보 섹션 */}
        <div className="rounded-lg border bg-white p-6">
          <div className="mb-4 flex items-center justify-between">
            <h3 className="text-lg font-semibold">사이즈 정보</h3>
            <button
              type="button"
              onClick={addSizeRow}
              className="rounded-lg border px-3 py-1.5 text-sm hover:bg-gray-50"
            >
              + 사이즈 추가
            </button>
          </div>
          <div className="space-y-3">
            {sizes.map((row, index) => (
              <div key={index} className="flex items-end gap-2">
                <div className="w-20">
                  <label className="mb-1 block text-xs text-gray-500">사이즈</label>
                  <select
                    value={row.size_label}
                    onChange={(e) => { updateSizeRow(index, 'size_label', e.target.value) }}
                    className="w-full rounded border px-2 py-1.5 text-sm"
                  >
                    {(['XS', 'S', 'M', 'L', 'XL', 'XXL'] as const).map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </div>
                {(['chest_cm', 'shoulder_cm', 'waist_cm', 'sleeve_cm', 'length_cm'] as const).map((field) => (
                  <div key={field} className="flex-1">
                    <label className="mb-1 block text-xs text-gray-500">
                      {{ chest_cm: '가슴', shoulder_cm: '어깨', waist_cm: '허리', sleeve_cm: '소매', length_cm: '총장' }[field]}
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      value={row[field]}
                      onChange={(e) => { updateSizeRow(index, field, e.target.value) }}
                      className="w-full rounded border px-2 py-1.5 text-sm"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={() => { removeSizeRow(index) }}
                  disabled={sizes.length <= 1}
                  className="rounded border px-2 py-1.5 text-sm text-red-500 hover:bg-red-50 disabled:opacity-30"
                >
                  삭제
                </button>
              </div>
            ))}
          </div>
        </div>

        {/* 제출 버튼 영역 */}
        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => { navigate('/garments') }}
            className="rounded-lg border px-4 py-2 text-sm hover:bg-gray-50"
          >
            취소
          </button>
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-50"
          >
            {createMutation.isPending ? '등록 중...' : '등록'}
          </button>
        </div>
      </form>
    </div>
  )
}

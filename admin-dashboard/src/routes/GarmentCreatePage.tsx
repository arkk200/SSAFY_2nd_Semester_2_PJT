/** 의류 등록 페이지 컴포넌트. */

import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { useCreateGarment } from '@/hooks/use-garments'
import { SizeInputSection, EMPTY_SIZE_ROW } from '@/components/garment/SizeInputSection'
import { MaterialInputSection } from '@/components/garment/MaterialInputSection'
import type { SizeRow } from '@/components/garment/SizeInputSection'
import type { MaterialRow } from '@/components/garment/MaterialInputSection'
import type { GarmentCategory } from '@/types'

/** 카테고리 선택 옵션 */
const CATEGORIES: { value: GarmentCategory; label: string }[] = [
  { value: 'tshirt', label: '티셔츠' },
  { value: 'shirt', label: '셔츠' },
  { value: 'jacket', label: '재킷' },
  { value: 'pants', label: '바지' },
]

type MaterialNumericField =
  | 'stretch_warp'
  | 'stretch_weft'
  | 'bending_stiffness'
  | 'shear_coeff'
  | 'areal_density'

const MATERIAL_NUMERIC_FIELDS: readonly { key: MaterialNumericField; label: string }[] = [
  { key: 'stretch_warp', label: '경사 신축률' },
  { key: 'stretch_weft', label: '위사 신축률' },
  { key: 'bending_stiffness', label: '굽힘 강성' },
  { key: 'shear_coeff', label: '전단 계수' },
  { key: 'areal_density', label: '면적 밀도' },
] as const

/**
 * 의류 등록 페이지
 * 기본 정보와 사이즈 정보를 입력받아 의류를 등록한다.
 */
export function GarmentCreatePage(): React.ReactElement {
  const navigate = useNavigate()
  const createMutation = useCreateGarment()

  const [skuCode, setSkuCode] = useState('')
  const [brand, setBrand] = useState('')
  const [category, setCategory] = useState<GarmentCategory>('tshirt')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [sizes, setSizes] = useState<SizeRow[]>([{ ...EMPTY_SIZE_ROW }])
  const [material, setMaterial] = useState<MaterialRow | null>(null)
  const [error, setError] = useState<string | null>(null)

  /** 폼 제출 핸들러 */
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    if (!skuCode || !brand || !name) {
      setError('SKU 코드, 브랜드, 이름은 필수입니다.')
      return
    }

    const sizePayload = sizes.map((s) => ({
      size_label: s.size_label,
      chest_cm: Number(s.chest_cm),
      shoulder_cm: Number(s.shoulder_cm),
      waist_cm: Number(s.waist_cm),
      sleeve_cm: Number(s.sleeve_cm),
      length_cm: Number(s.length_cm),
    }))

    for (const s of sizePayload) {
      if (s.chest_cm <= 0 || s.shoulder_cm <= 0 || s.waist_cm <= 0 || s.sleeve_cm <= 0 || s.length_cm <= 0) {
        setError('모든 치수는 0보다 큰 값이어야 합니다.')
        return
      }
    }

    let materialPayload:
      | {
          material_group: MaterialRow['material_group']
          stretch_warp: number
          stretch_weft: number
          bending_stiffness: number
          shear_coeff: number
          areal_density: number
          quality_grade: MaterialRow['quality_grade']
        }
      | undefined

    if (material) {
      const materialValues: Record<MaterialNumericField, number> = {
        stretch_warp: 0,
        stretch_weft: 0,
        bending_stiffness: 0,
        shear_coeff: 0,
        areal_density: 0,
      }

      for (const field of MATERIAL_NUMERIC_FIELDS) {
        const rawValue = material[field.key].trim()
        if (rawValue === '') {
          setError(`재질 ${field.label} 값을 입력해주세요.`)
          return
        }

        const parsedValue = Number(rawValue)
        if (!Number.isFinite(parsedValue) || parsedValue <= 0) {
          setError(`재질 ${field.label} 값은 0보다 커야 합니다.`)
          return
        }

        materialValues[field.key] = parsedValue
      }

      materialPayload = {
        material_group: material.material_group,
        stretch_warp: materialValues.stretch_warp,
        stretch_weft: materialValues.stretch_weft,
        bending_stiffness: materialValues.bending_stiffness,
        shear_coeff: materialValues.shear_coeff,
        areal_density: materialValues.areal_density,
        quality_grade: material.quality_grade,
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
        material: materialPayload,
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
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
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
            <div className="col-span-1 sm:col-span-2">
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

        {/* 사이즈 입력 섹션 */}
        <SizeInputSection sizes={sizes} onChange={setSizes} />

        {/* 재질 입력 섹션 */}
        <MaterialInputSection material={material} onChange={setMaterial} />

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

/** 사이즈 정보 입력 섹션 컴포넌트.
 *
 * GarmentCreatePage에서 추출한 사이즈 행 관리 UI.
 * 행 추가/삭제/수정 로직을 캡슐화한다.
 */

import type { SizeLabel } from '@/types'

/** 사이즈 행 입력 상태 */
export interface SizeRow {
  size_label: SizeLabel
  chest_cm: string
  shoulder_cm: string
  waist_cm: string
  sleeve_cm: string
  length_cm: string
}

/** 빈 사이즈 행 초기값 */
export const EMPTY_SIZE_ROW: SizeRow = {
  size_label: 'M',
  chest_cm: '',
  shoulder_cm: '',
  waist_cm: '',
  sleeve_cm: '',
  length_cm: '',
}

/** 치수 필드 키 */
const DIMENSION_FIELDS = [
  'chest_cm',
  'shoulder_cm',
  'waist_cm',
  'sleeve_cm',
  'length_cm',
] as const

/** 치수 필드 한국어 레이블 */
const DIMENSION_LABELS: Record<string, string> = {
  chest_cm: '가슴',
  shoulder_cm: '어깨',
  waist_cm: '허리',
  sleeve_cm: '소매',
  length_cm: '총장',
}

/** 사이즈 레이블 선택 옵션 */
const SIZE_OPTIONS: SizeLabel[] = ['XS', 'S', 'M', 'L', 'XL', 'XXL']

interface SizeInputSectionProps {
  sizes: SizeRow[]
  onChange: (sizes: SizeRow[]) => void
}

/** 사이즈 정보 입력 섹션. 사이즈 행을 동적으로 추가/삭제/수정한다. */
export function SizeInputSection({ sizes, onChange }: SizeInputSectionProps): React.ReactElement {
  /** 사이즈 행 추가 */
  const addRow = () => {
    onChange([...sizes, { ...EMPTY_SIZE_ROW }])
  }

  /** 특정 행의 필드 업데이트 */
  const updateRow = (index: number, field: keyof SizeRow, value: string) => {
    const updated = [...sizes]
    const target = updated[index]
    if (target) {
      updated[index] = { ...target, [field]: value }
      onChange(updated)
    }
  }

  /** 특정 행 삭제 (최소 1행 유지) */
  const removeRow = (index: number) => {
    if (sizes.length <= 1) return
    onChange(sizes.filter((_, i) => i !== index))
  }

  return (
    <div className="rounded-lg border bg-white p-6">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold">사이즈 정보</h3>
        <button
          type="button"
          onClick={addRow}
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
                onChange={(e) => { updateRow(index, 'size_label', e.target.value) }}
                className="w-full rounded border px-2 py-1.5 text-sm"
              >
                {SIZE_OPTIONS.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>
            {DIMENSION_FIELDS.map((field) => (
              <div key={field} className="flex-1">
                <label className="mb-1 block text-xs text-gray-500">
                  {DIMENSION_LABELS[field]}
                </label>
                <input
                  type="number"
                  step="0.01"
                  min="0.01"
                  value={row[field]}
                  onChange={(e) => { updateRow(index, field, e.target.value) }}
                  className="w-full rounded border px-2 py-1.5 text-sm"
                />
              </div>
            ))}
            <button
              type="button"
              onClick={() => { removeRow(index) }}
              disabled={sizes.length <= 1}
              className="rounded border px-2 py-1.5 text-sm text-red-500 hover:bg-red-50 disabled:opacity-30"
            >
              삭제
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}

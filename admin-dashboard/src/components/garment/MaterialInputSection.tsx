/** 재질 파라미터 입력 섹션 컴포넌트.
 *
 * 의류 등록 시 재질 파라미터를 선택적으로 입력한다.
 * XPBD 물리 시뮬레이션에 사용되는 파라미터를 직관적으로 입력할 수 있다.
 */

import { MATERIAL_GROUP_LABELS } from '@/lib/constants'
import type { MaterialGroup } from '@/types'

/** 재질 입력 상태 */
export interface MaterialRow {
  material_group: MaterialGroup
  stretch_warp: string
  stretch_weft: string
  bending_stiffness: string
  shear_coeff: string
  areal_density: string
  quality_grade: 'A' | 'B' | 'C'
}

/** 빈 재질 행 초기값 */
const EMPTY_MATERIAL_ROW: MaterialRow = {
  material_group: 'default',
  stretch_warp: '',
  stretch_weft: '',
  bending_stiffness: '',
  shear_coeff: '',
  areal_density: '',
  quality_grade: 'B',
}

/** 재질 프리셋 (data/material_presets/presets.json 기반) */
const PRESETS: Record<string, Omit<MaterialRow, 'quality_grade'>> = {
  knit: {
    material_group: 'knit',
    stretch_warp: '0.15',
    stretch_weft: '0.18',
    bending_stiffness: '0.005',
    shear_coeff: '0.01',
    areal_density: '150',
  },
  cotton_woven: {
    material_group: 'cotton_woven',
    stretch_warp: '0.03',
    stretch_weft: '0.04',
    bending_stiffness: '0.020',
    shear_coeff: '0.025',
    areal_density: '180',
  },
  stretch_blend: {
    material_group: 'stretch_blend',
    stretch_warp: '0.25',
    stretch_weft: '0.28',
    bending_stiffness: '0.008',
    shear_coeff: '0.015',
    areal_density: '160',
  },
}

/** 재질 파라미터 필드 정의 */
type MaterialNumericField =
  | 'stretch_warp'
  | 'stretch_weft'
  | 'bending_stiffness'
  | 'shear_coeff'
  | 'areal_density'

const FIELDS = [
  { key: 'stretch_warp', label: '경사 신축률', step: '0.001', min: '0.001' },
  { key: 'stretch_weft', label: '위사 신축률', step: '0.001', min: '0.001' },
  { key: 'bending_stiffness', label: '굽힘 강성', step: '0.001', min: '0.001' },
  { key: 'shear_coeff', label: '전단 계수', step: '0.001', min: '0.001' },
  { key: 'areal_density', label: '면적 밀도 (g/m2)', step: '1', min: '1' },
] as const satisfies readonly {
  key: MaterialNumericField
  label: string
  step: string
  min: string
}[]

/** 재질 그룹 옵션 */
const GROUP_OPTIONS = Object.entries(MATERIAL_GROUP_LABELS).map(([value, label]) => ({
  value: value as MaterialGroup,
  label,
}))

interface MaterialInputSectionProps {
  material: MaterialRow | null
  onChange: (material: MaterialRow | null) => void
}

/** 재질 파라미터 입력 섹션. 프리셋 선택 또는 직접 입력을 지원한다. */
export function MaterialInputSection({ material, onChange }: MaterialInputSectionProps): React.ReactElement {
  /** 재질 입력 활성화/비활성화 토글 */
  const toggleEnabled = () => {
    if (material) {
      onChange(null)
    } else {
      onChange({ ...EMPTY_MATERIAL_ROW })
    }
  }

  /** 프리셋 적용 */
  const applyPreset = (groupKey: string) => {
    const preset = PRESETS[groupKey]
    if (preset && material) {
      onChange({ ...material, ...preset })
    }
  }

  /** 필드 업데이트 */
  const updateField = (field: keyof MaterialRow, value: string) => {
    if (!material) return
    onChange({ ...material, [field]: value })
  }

  return (
    <div className="rounded-lg border bg-white p-6">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-lg font-semibold">재질 파라미터</h3>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={material !== null}
            onChange={toggleEnabled}
            className="rounded border-gray-300"
          />
          재질 정보 입력
        </label>
      </div>

      {material && (
        <div className="space-y-4">
          {/* 재질 그룹 + 프리셋 */}
          <div className="flex gap-4">
            <div className="flex-1">
              <label className="mb-1 block text-xs text-gray-500">재질 그룹</label>
              <select
                value={material.material_group}
                onChange={(e) => {
                  updateField('material_group', e.target.value)
                  applyPreset(e.target.value)
                }}
                className="w-full rounded border px-2 py-1.5 text-sm"
              >
                {GROUP_OPTIONS.map((g) => (
                  <option key={g.value} value={g.value}>{g.label}</option>
                ))}
              </select>
            </div>
            <div className="w-32">
              <label className="mb-1 block text-xs text-gray-500">품질 등급</label>
              <select
                value={material.quality_grade}
                onChange={(e) => { updateField('quality_grade', e.target.value) }}
                className="w-full rounded border px-2 py-1.5 text-sm"
              >
                <option value="A">A (고정밀)</option>
                <option value="B">B (표준)</option>
                <option value="C">C (추정치)</option>
              </select>
            </div>
          </div>

          {/* 수치 입력 필드 */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {FIELDS.map((f) => (
              <div key={f.key}>
                <label className="mb-1 block text-xs text-gray-500">{f.label}</label>
                <input
                  type="number"
                  step={f.step}
                  min={f.min}
                  value={material[f.key]}
                  onChange={(e) => { updateField(f.key, e.target.value) }}
                  className="w-full rounded border px-2 py-1.5 text-sm"
                />
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

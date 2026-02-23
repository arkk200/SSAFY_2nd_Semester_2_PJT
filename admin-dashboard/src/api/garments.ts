/** 의류 API 호출 함수 모듈. */

import { apiClient } from '@/api/client'
import { parseNullableNumber } from '@/lib/parsers'
import type {
  GarmentCreatePayload,
  GarmentDetail,
  GarmentMaterial,
  GarmentSize,
  GarmentSummary,
  PaginatedResponse,
} from '@/types'

/** 의류 목록 조회 파라미터 */
interface FetchGarmentsParams {
  offset?: number
  limit?: number
  category?: string
  status?: string
}

type NumericWire = number | string

interface GarmentSizeWire extends Omit<GarmentSize, 'chest_cm' | 'shoulder_cm' | 'waist_cm' | 'sleeve_cm' | 'length_cm'> {
  chest_cm: NumericWire
  shoulder_cm: NumericWire
  waist_cm: NumericWire
  sleeve_cm: NumericWire
  length_cm: NumericWire
}

interface GarmentMaterialWire
  extends Omit<GarmentMaterial, 'stretch_warp' | 'stretch_weft' | 'bending_stiffness' | 'shear_coeff' | 'areal_density'> {
  stretch_warp: NumericWire
  stretch_weft: NumericWire
  bending_stiffness: NumericWire
  shear_coeff: NumericWire
  areal_density: NumericWire
}

interface GarmentDetailWire extends Omit<GarmentDetail, 'sizes' | 'material'> {
  sizes: GarmentSizeWire[]
  material: GarmentMaterialWire | null
}

function parseRequiredNumber(value: NumericWire, fieldName: string): number {
  const parsed = parseNullableNumber(value)
  if (parsed === null) {
    throw new Error(`응답 필드 '${fieldName}'가 숫자 형식이 아닙니다.`)
  }
  return parsed
}

function normalizeGarmentSize(size: GarmentSizeWire): GarmentSize {
  return {
    ...size,
    chest_cm: parseRequiredNumber(size.chest_cm, 'sizes.chest_cm'),
    shoulder_cm: parseRequiredNumber(size.shoulder_cm, 'sizes.shoulder_cm'),
    waist_cm: parseRequiredNumber(size.waist_cm, 'sizes.waist_cm'),
    sleeve_cm: parseRequiredNumber(size.sleeve_cm, 'sizes.sleeve_cm'),
    length_cm: parseRequiredNumber(size.length_cm, 'sizes.length_cm'),
  }
}

function normalizeGarmentMaterial(material: GarmentMaterialWire): GarmentMaterial {
  return {
    ...material,
    stretch_warp: parseRequiredNumber(material.stretch_warp, 'material.stretch_warp'),
    stretch_weft: parseRequiredNumber(material.stretch_weft, 'material.stretch_weft'),
    bending_stiffness: parseRequiredNumber(material.bending_stiffness, 'material.bending_stiffness'),
    shear_coeff: parseRequiredNumber(material.shear_coeff, 'material.shear_coeff'),
    areal_density: parseRequiredNumber(material.areal_density, 'material.areal_density'),
  }
}

function normalizeGarmentDetail(garment: GarmentDetailWire): GarmentDetail {
  return {
    ...garment,
    sizes: garment.sizes.map(normalizeGarmentSize),
    material: garment.material ? normalizeGarmentMaterial(garment.material) : null,
  }
}

/** 의류 목록을 조회한다. */
export async function fetchGarments(
  params: FetchGarmentsParams = {},
): Promise<PaginatedResponse<GarmentSummary>> {
  const { data } = await apiClient.get<PaginatedResponse<GarmentSummary>>('/garments', { params })
  return data
}

/** SKU로 의류 상세를 조회한다. */
export async function fetchGarmentBySku(sku: string): Promise<GarmentDetail> {
  const { data } = await apiClient.get<GarmentDetailWire>(`/garments/${sku}`)
  return normalizeGarmentDetail(data)
}

/** 의류를 등록한다. */
export async function createGarment(payload: GarmentCreatePayload): Promise<GarmentDetail> {
  const { data } = await apiClient.post<GarmentDetailWire>('/garments', payload)
  return normalizeGarmentDetail(data)
}

/** 의류를 삭제(비활성화)한다. */
export async function deleteGarment(id: string): Promise<{ id: string; status: string; message: string }> {
  const { data } = await apiClient.delete<{ id: string; status: string; message: string }>(`/garments/${id}`)
  return data
}

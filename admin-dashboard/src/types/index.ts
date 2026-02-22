/**
 * AutoFit 공통 타입 정의
 * API 응답, 도메인 엔티티 등 프론트엔드 전역에서 사용하는 타입
 */

/** 페이지네이션 응답 래퍼 */
export interface PaginatedResponse<T> {
  items: T[]
  total: number
  offset: number
  limit: number
  has_next: boolean
}

/** API 에러 응답 */
export interface ErrorResponse {
  detail: string
  error_code?: string
  field?: string
}

/** 매장 상태 */
export type StoreStatus = 'active' | 'inactive' | 'maintenance'

/** 디바이스 상태 */
export type DeviceStatus = 'online' | 'offline' | 'error'

/** 의류 카테고리 */
export type GarmentCategory = 'tshirt' | 'shirt' | 'jacket' | 'pants'

/** 의류 상태 */
export type GarmentStatus = 'draft' | 'active' | 'inactive'

/** 사이즈 라벨 */
export type SizeLabel = 'XS' | 'S' | 'M' | 'L' | 'XL' | 'XXL'

/** 핏 클래스 */
export type FitClass = 'tight' | 'slim' | 'regular' | 'relaxed' | 'oversized'

/** 재질 그룹 */
export type MaterialGroup = 'knit' | 'cotton_woven' | 'stretch_blend' | 'default'

/** 사용자 역할 */
export type UserRole = 'admin' | 'store_manager' | 'viewer'

// --- 의류 상세 타입 ---

/** 의류 사이즈 정보 */
export interface GarmentSize {
  id: string
  size_label: SizeLabel
  chest_cm: number
  shoulder_cm: number
  waist_cm: number
  sleeve_cm: number
  length_cm: number
}

/** 의류 재질 파라미터 */
export interface GarmentMaterial {
  id: string
  material_group: MaterialGroup
  stretch_warp: number
  stretch_weft: number
  bending_stiffness: number
  shear_coeff: number
  areal_density: number
  quality_grade: 'A' | 'B' | 'C'
}

/** 의류 목록용 요약 타입 */
export interface GarmentSummary {
  id: string
  sku_code: string
  brand: string
  category: GarmentCategory
  name: string
  thumbnail_uri: string | null
  status: GarmentStatus
  size_count: number
  material_group: string | null
  created_at: string
}

/** 의류 상세 조회 타입 */
export interface GarmentDetail {
  id: string
  sku_code: string
  brand: string
  category: GarmentCategory
  name: string
  description: string | null
  texture_uri: string | null
  mesh_uri: string | null
  thumbnail_uri: string | null
  status: GarmentStatus
  sizes: GarmentSize[]
  material: GarmentMaterial | null
  created_at: string
  updated_at: string
}

/** 의류 등록 요청 페이로드 */
export interface GarmentCreatePayload {
  sku_code: string
  brand: string
  category: GarmentCategory
  name: string
  description?: string
  texture_uri?: string
  mesh_uri?: string
  thumbnail_uri?: string
  sizes: Omit<GarmentSize, 'id'>[]
  material?: Omit<GarmentMaterial, 'id'>
}

/** 사용자 프로필 */
export interface UserProfile {
  id: string
  email: string
  full_name: string
  role: UserRole
  store_id: string | null
  is_active: boolean
  created_at: string
}

// --- 피팅 세션 타입 ---

/** 부위별 핏 점수 */
export interface FitScores {
  chest: number
  shoulder: number
  waist: number
  sleeve: number
}

/** 피팅 세션 목록용 요약 */
export interface SessionSummary {
  id: string
  store_id: string
  store_name: string
  device_id: string
  device_code: string
  started_at: string
  ended_at: string | null
  duration_seconds: number | null
  avg_fps: number | null
  p95_latency_ms: number | null
  error_count: number
  event_count: number
}

/** 피팅 이벤트 */
export interface FittingEvent {
  id: string
  session_id: string
  garment_id: string
  garment_name: string | null
  garment_sku: string | null
  garment_brand: string | null
  selected_size: SizeLabel
  fit_class: FitClass
  fit_scores: FitScores
  body_measurements: Record<string, number> | null
  confidence: number | null
  recommendation: SizeLabel | null
  timestamp: string
}

/** 피팅 세션 상세 */
export interface SessionDetail extends Omit<SessionSummary, 'event_count'> {
  events: FittingEvent[]
}

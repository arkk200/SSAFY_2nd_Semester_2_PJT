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

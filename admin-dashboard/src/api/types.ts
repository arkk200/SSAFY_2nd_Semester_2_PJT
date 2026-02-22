/**
 * API 타입 브리지
 *
 * OpenAPI 스키마에서 자동 생성된 타입의 편의 재익스포트를 제공한다.
 * `pnpm api:generate:file` 실행 후 generated/schema.d.ts가 생성되면
 * 아래 주석 처리된 임포트를 활성화하여 자동 생성 타입으로 전환한다.
 *
 * @example
 * // 자동 생성 타입 전환 시:
 * import type { components } from './generated/schema'
 * export type LoginRequest = components['schemas']['LoginRequest']
 * export type LoginResponse = components['schemas']['LoginResponse']
 */

// --- 인증 관련 타입 ---

/** 로그인 요청 */
export interface LoginRequest {
  email: string
  password: string
}

/** 로그인 응답 — JWT 토큰 쌍 */
export interface LoginResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

/** 토큰 갱신 요청 */
export interface TokenRefreshRequest {
  refresh_token: string
}

/** 토큰 갱신 응답 */
export interface TokenRefreshResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

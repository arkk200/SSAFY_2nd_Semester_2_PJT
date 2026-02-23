import axios from 'axios'

const DEFAULT_ERROR_MESSAGE = '요청 처리 중 알 수 없는 오류가 발생했습니다'

/**
 * 401 인증 만료 시 호출할 핸들러.
 * auth-store → client 순환 참조를 방지하기 위해 콜백 패턴을 사용한다.
 */
type AuthErrorHandler = () => void

let authErrorHandler: AuthErrorHandler | null = null

/** 401 인증 만료 시 호출할 핸들러를 등록한다 */
export function registerAuthErrorHandler(handler: AuthErrorHandler): void {
  authErrorHandler = handler
}

export function extractErrorMessage(value: unknown): string | null {
  if (!value || typeof value !== 'object') {
    return null
  }

  const detail = (value as { detail?: unknown }).detail

  if (typeof detail === 'string' && detail.length > 0) {
    return detail
  }

  if (Array.isArray(detail)) {
    for (const item of detail) {
      if (typeof item === 'string' && item.length > 0) {
        return item
      }

      if (item && typeof item === 'object') {
        const message = (item as { msg?: unknown; message?: unknown }).msg
          ?? (item as { message?: unknown }).message
        if (typeof message === 'string' && message.length > 0) {
          return message
        }
      }
    }

    return null
  }

  if (detail && typeof detail === 'object') {
    const message = (detail as { msg?: unknown; message?: unknown }).msg
      ?? (detail as { message?: unknown }).message
    if (typeof message === 'string' && message.length > 0) {
      return message
    }
  }

  return null
}

export function shouldHandleAuthError(error: unknown): boolean {
  if (!axios.isAxiosError(error) || error.response?.status !== 401) {
    return false
  }

  const requestUrl = error.config?.url ?? ''
  const isLoginRequest = requestUrl.includes('/auth/login')
  const isRefreshRequest = requestUrl.includes('/auth/refresh')
  if (isLoginRequest || isRefreshRequest) {
    return false
  }

  return localStorage.getItem('access_token') !== null
}

export function toRequestError(error: unknown): Error {
  if (axios.isAxiosError(error)) {
    const responseData: unknown = error.response?.data
    const responseMessage = extractErrorMessage(responseData)
    if (responseMessage) {
      return new Error(responseMessage)
    }

    if (typeof error.message === 'string' && error.message.length > 0) {
      return new Error(error.message)
    }
  }

  if (error instanceof Error) {
    return error
  }

  return new Error(DEFAULT_ERROR_MESSAGE)
}

/**
 * 중앙 API 클라이언트
 * 인터셉터를 통한 토큰 관리와 에러 핸들링을 담당한다.
 */
export const apiClient = axios.create({
  baseURL: '/api/v1',
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// 요청 인터셉터: JWT 토큰 자동 첨부
apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 응답 인터셉터: 에러 핸들링 중앙화
apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (shouldHandleAuthError(error)) {
      // 401 인증 만료 시 등록된 핸들러를 통해 Zustand 인증 상태를 정리한다
      authErrorHandler?.()
    }

    return Promise.reject(toRequestError(error))
  },
)

import axios from 'axios'
import type { ErrorResponse } from '@/types'

const DEFAULT_ERROR_MESSAGE = '요청 처리 중 알 수 없는 오류가 발생했습니다'

function isErrorResponse(value: unknown): value is ErrorResponse {
  if (!value || typeof value !== 'object') {
    return false
  }

  const detail = (value as { detail?: unknown }).detail
  return typeof detail === 'string' && detail.length > 0
}

function toRequestError(error: unknown): Error {
  if (axios.isAxiosError(error)) {
    const responseData: unknown = error.response?.data
    if (isErrorResponse(responseData)) {
      return new Error(responseData.detail)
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
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      // 401 인증 만료 시 토큰 제거 및 로그인 리다이렉트
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      window.location.href = '/login'
    }

    return Promise.reject(toRequestError(error))
  },
)

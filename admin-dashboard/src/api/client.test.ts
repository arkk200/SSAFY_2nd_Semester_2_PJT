import { beforeEach, describe, expect, it } from 'vitest'

import { shouldHandleAuthError, toRequestError } from '@/api/client'

describe('api client 에러 처리', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('detail 배열 에러를 사용자 메시지로 변환해야 한다', () => {
    const axiosLikeError = {
      isAxiosError: true,
      message: 'Request failed with status code 422',
      response: {
        status: 422,
        data: {
          detail: [
            {
              msg: '값은 1 이상이어야 합니다',
            },
          ],
        },
      },
      config: {
        url: '/stores',
      },
    }

    expect(toRequestError(axiosLikeError).message).toBe('값은 1 이상이어야 합니다')
  })

  it('로그인 요청의 401은 인증 만료 처리 대상이 아니어야 한다', () => {
    localStorage.setItem('access_token', 'token-123')

    const axiosLikeError = {
      isAxiosError: true,
      message: 'Unauthorized',
      response: {
        status: 401,
        data: {
          detail: '이메일 또는 비밀번호가 올바르지 않습니다.',
        },
      },
      config: {
        url: '/auth/login',
      },
    }

    expect(shouldHandleAuthError(axiosLikeError)).toBe(false)
  })

  it('보호 API의 401은 인증 만료 처리 대상이어야 한다', () => {
    localStorage.setItem('access_token', 'token-123')

    const axiosLikeError = {
      isAxiosError: true,
      message: 'Unauthorized',
      response: {
        status: 401,
        data: {
          detail: '인증 정보가 유효하지 않습니다.',
        },
      },
      config: {
        url: '/stores',
      },
    }

    expect(shouldHandleAuthError(axiosLikeError)).toBe(true)
  })

  it('토큰이 없으면 401이어도 인증 만료 처리 대상이 아니어야 한다', () => {
    const axiosLikeError = {
      isAxiosError: true,
      message: 'Unauthorized',
      response: {
        status: 401,
        data: {
          detail: '인증 정보가 유효하지 않습니다.',
        },
      },
      config: {
        url: '/stores',
      },
    }

    expect(shouldHandleAuthError(axiosLikeError)).toBe(false)
  })
})

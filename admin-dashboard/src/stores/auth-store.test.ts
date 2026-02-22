/** auth-store Zustand 스토어 단위 테스트. */

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AxiosResponse } from 'axios'

/** apiClient 모킹 */
vi.mock('@/api/client', () => ({
  apiClient: {
    get: vi.fn(),
    post: vi.fn(),
  },
}))

import { apiClient } from '@/api/client'
import { useAuthStore } from './auth-store'

/** 테스트용 사용자 프로필 */
const MOCK_PROFILE = {
  id: 'user-1',
  email: 'admin@autofit.test',
  full_name: '관리자',
  role: 'admin' as const,
  store_id: null,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
}

/** 테스트용 로그인 응답 */
const MOCK_LOGIN_RESPONSE = {
  access_token: 'test-access-token',
  refresh_token: 'test-refresh-token',
  token_type: 'bearer',
  expires_in: 3600,
}

/** Axios 응답 헬퍼 */
function axiosResponse<T>(data: T): AxiosResponse<T> {
  return { data, status: 200, statusText: 'OK', headers: {}, config: {} as AxiosResponse['config'] }
}

describe('useAuthStore', () => {
  beforeEach(() => {
    localStorage.clear()
    // 스토어 상태 초기화
    useAuthStore.setState({
      user: null,
      accessToken: null,
      isAuthenticated: false,
      isLoading: false,
    })
    vi.clearAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
  })

  describe('setAuth', () => {
    it('사용자 정보와 토큰을 설정하고 localStorage에 저장해야 한다', () => {
      const user = {
        id: 'user-1',
        email: 'admin@autofit.test',
        full_name: '관리자',
        role: 'admin' as const,
        store_id: null,
      }

      useAuthStore.getState().setAuth(user, 'my-token')

      const state = useAuthStore.getState()
      expect(state.user).toEqual(user)
      expect(state.accessToken).toBe('my-token')
      expect(state.isAuthenticated).toBe(true)
      expect(localStorage.getItem('access_token')).toBe('my-token')
    })
  })

  describe('clearAuth', () => {
    it('인증 정보를 초기화하고 localStorage에서 토큰을 제거해야 한다', () => {
      // 먼저 인증 상태를 설정
      localStorage.setItem('access_token', 'token')
      localStorage.setItem('refresh_token', 'refresh')
      useAuthStore.setState({
        user: { id: '1', email: 'a@b.c', full_name: 'A', role: 'admin', store_id: null },
        accessToken: 'token',
        isAuthenticated: true,
      })

      useAuthStore.getState().clearAuth()

      const state = useAuthStore.getState()
      expect(state.user).toBeNull()
      expect(state.accessToken).toBeNull()
      expect(state.isAuthenticated).toBe(false)
      expect(localStorage.getItem('access_token')).toBeNull()
      expect(localStorage.getItem('refresh_token')).toBeNull()
    })
  })

  describe('logout', () => {
    it('로그아웃 시 토큰과 인증 상태를 초기화해야 한다', () => {
      localStorage.setItem('access_token', 'token')
      localStorage.setItem('refresh_token', 'refresh')
      useAuthStore.setState({
        user: { id: '1', email: 'a@b.c', full_name: 'A', role: 'admin', store_id: null },
        accessToken: 'token',
        isAuthenticated: true,
      })

      useAuthStore.getState().logout()

      const state = useAuthStore.getState()
      expect(state.user).toBeNull()
      expect(state.accessToken).toBeNull()
      expect(state.isAuthenticated).toBe(false)
      expect(localStorage.getItem('access_token')).toBeNull()
    })
  })

  describe('login', () => {
    it('로그인 성공 시 토큰과 사용자 정보를 설정해야 한다', async () => {
      const postSpy = vi.spyOn(apiClient, 'post')
      const getSpy = vi.spyOn(apiClient, 'get')
      postSpy.mockResolvedValueOnce(axiosResponse(MOCK_LOGIN_RESPONSE))
      getSpy.mockResolvedValueOnce(axiosResponse(MOCK_PROFILE))

      await useAuthStore.getState().login('admin@autofit.test', 'password')

      const state = useAuthStore.getState()
      expect(state.isAuthenticated).toBe(true)
      expect(state.accessToken).toBe('test-access-token')
      expect(state.user?.email).toBe('admin@autofit.test')
      expect(state.isLoading).toBe(false)
      expect(localStorage.getItem('access_token')).toBe('test-access-token')
      expect(localStorage.getItem('refresh_token')).toBe('test-refresh-token')
    })

    it('로그인 실패 시 인증 상태를 초기화하고 에러를 throw해야 한다', async () => {
      const postSpy = vi.spyOn(apiClient, 'post')
      postSpy.mockRejectedValueOnce(new Error('인증 실패'))

      await expect(
        useAuthStore.getState().login('wrong@email.com', 'wrong'),
      ).rejects.toThrow('인증 실패')

      const state = useAuthStore.getState()
      expect(state.isAuthenticated).toBe(false)
      expect(state.user).toBeNull()
      expect(state.isLoading).toBe(false)
      expect(localStorage.getItem('access_token')).toBeNull()
    })

    it('알 수 없는 에러 시 기본 에러 메시지를 throw해야 한다', async () => {
      const postSpy = vi.spyOn(apiClient, 'post')
      postSpy.mockRejectedValueOnce('알 수 없는 에러')

      await expect(
        useAuthStore.getState().login('a@b.c', 'pass'),
      ).rejects.toThrow('로그인에 실패했습니다')
    })
  })

  describe('hydrateAuth', () => {
    it('토큰이 없으면 인증 상태를 초기화해야 한다', async () => {
      await useAuthStore.getState().hydrateAuth()

      const state = useAuthStore.getState()
      expect(state.isAuthenticated).toBe(false)
      expect(state.user).toBeNull()
      expect(state.isLoading).toBe(false)
    })

    it('유효한 토큰이 있으면 프로필을 조회하고 인증 상태를 복원해야 한다', async () => {
      localStorage.setItem('access_token', 'valid-token')
      const getSpy = vi.spyOn(apiClient, 'get')
      getSpy.mockResolvedValueOnce(axiosResponse(MOCK_PROFILE))

      await useAuthStore.getState().hydrateAuth()

      const state = useAuthStore.getState()
      expect(state.isAuthenticated).toBe(true)
      expect(state.user?.email).toBe('admin@autofit.test')
      expect(state.isLoading).toBe(false)
    })

    it('토큰이 만료된 경우 인증 상태를 초기화해야 한다', async () => {
      localStorage.setItem('access_token', 'expired-token')
      const getSpy = vi.spyOn(apiClient, 'get')
      getSpy.mockRejectedValueOnce(new Error('401 Unauthorized'))

      await useAuthStore.getState().hydrateAuth()

      const state = useAuthStore.getState()
      expect(state.isAuthenticated).toBe(false)
      expect(state.user).toBeNull()
      expect(state.isLoading).toBe(false)
      expect(localStorage.getItem('access_token')).toBeNull()
    })
  })
})

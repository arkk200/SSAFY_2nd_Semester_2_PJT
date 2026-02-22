import { create } from 'zustand'
import { apiClient } from '@/api/client'
import type { LoginResponse } from '@/api/types'
import type { UserProfile, UserRole } from '@/types'

/** 인증 사용자 정보 */
interface AuthUser {
  id: string
  email: string
  full_name: string
  role: UserRole
  store_id: string | null
}

/** API 사용자 프로필 응답을 스토어 사용자 타입으로 변환한다. */
function toAuthUser(profile: UserProfile): AuthUser {
  return {
    id: profile.id,
    email: profile.email,
    full_name: profile.full_name,
    role: profile.role,
    store_id: profile.store_id,
  }
}

/** 인증 상태 인터페이스 */
interface AuthState {
  user: AuthUser | null
  accessToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  setAuth: (user: AuthUser, token: string) => void
  clearAuth: () => void
  hydrateAuth: () => Promise<void>
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

/**
 * Zustand 인증 상태 스토어
 * JWT 토큰과 사용자 정보를 관리한다.
 * localStorage를 통해 페이지 새로고침 후에도 인증 상태를 유지한다.
 */
export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: localStorage.getItem('access_token'),
  isAuthenticated: !!localStorage.getItem('access_token'),
  isLoading: !!localStorage.getItem('access_token'),

  /**
   * 인증 정보를 설정하고 localStorage에 토큰을 저장한다.
   */
  setAuth: (user: AuthUser, token: string) => {
    localStorage.setItem('access_token', token)
    set({ user, accessToken: token, isAuthenticated: true })
  },

  /**
   * 인증 정보를 초기화하고 localStorage에서 토큰을 제거한다.
   */
  clearAuth: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    set({ user: null, accessToken: null, isAuthenticated: false })
  },

  /**
   * 앱 초기 진입 시 토큰을 재검증해 인증 상태를 복원한다.
   */
  hydrateAuth: async () => {
    const token = localStorage.getItem('access_token')
    if (!token) {
      set({ user: null, accessToken: null, isAuthenticated: false, isLoading: false })
      return
    }

    set({ accessToken: token, isAuthenticated: true, isLoading: true })

    try {
      const profileResponse = await apiClient.get<UserProfile>('/auth/me')
      set({
        user: toAuthUser(profileResponse.data),
        isAuthenticated: true,
        isLoading: false,
      })
    } catch {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      set({ user: null, accessToken: null, isAuthenticated: false, isLoading: false })
    }
  },

  /**
   * 이메일/비밀번호로 로그인 API를 호출하고 토큰을 저장한다.
   * 실패 시 에러를 throw하여 호출 측에서 처리할 수 있도록 한다.
   */
  login: async (email: string, password: string) => {
    set({ isLoading: true })
    try {
      const response = await apiClient.post<LoginResponse>('/auth/login', {
        email,
        password,
      })
      const { access_token, refresh_token } = response.data
      // 액세스 토큰과 리프레시 토큰을 localStorage에 저장
      localStorage.setItem('access_token', access_token)
      localStorage.setItem('refresh_token', refresh_token)

      const profileResponse = await apiClient.get<UserProfile>('/auth/me')
      const user = toAuthUser(profileResponse.data)

      set({
        user,
        accessToken: access_token,
        isAuthenticated: true,
        isLoading: false,
      })
    } catch (error: unknown) {
      localStorage.removeItem('access_token')
      localStorage.removeItem('refresh_token')
      set({
        user: null,
        accessToken: null,
        isAuthenticated: false,
        isLoading: false,
      })

      if (error instanceof Error) {
        throw error
      }

      throw new Error('로그인에 실패했습니다')
    }
  },

  /**
   * 로그아웃 처리: 토큰 제거 및 인증 상태 초기화
   */
  logout: () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    set({ user: null, accessToken: null, isAuthenticated: false })
  },
}))

/** 관리 대시보드 레이아웃 컴포넌트. */

import { Link, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  LayoutDashboard,
  LogOut,
  MonitorDot,
  Shirt,
  User,
} from 'lucide-react'
import { useAuthStore } from '@/stores/auth-store'

/** 사이드바 내비게이션 메뉴 항목 정의 */
const navItems = [
  { path: '/dashboard', label: '대시보드', icon: LayoutDashboard },
  { path: '/garments', label: '의류 관리', icon: Shirt },
  { path: '/sessions', label: '피팅 세션', icon: Activity },
  { path: '/monitoring', label: '모니터링', icon: MonitorDot },
]

/**
 * 공통 레이아웃 컴포넌트
 * 사이드바 내비게이션과 메인 콘텐츠 영역으로 구성된다.
 * React Router의 Outlet을 통해 자식 라우트를 렌더링한다.
 */
export function Layout(): React.ReactElement {
  const location = useLocation()
  const navigate = useNavigate()
  const { user, clearAuth, isAuthenticated } = useAuthStore()

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  /** 로그아웃 처리: 인증 상태 초기화 후 로그인 페이지로 이동 */
  const handleLogout = () => {
    clearAuth()
    navigate('/login')
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 사이드바 */}
      <aside className="flex w-64 flex-col border-r bg-white">
        <div className="flex h-16 items-center border-b px-6">
          <h1 className="text-xl font-bold text-gray-900">AutoFit</h1>
        </div>
        <nav className="flex-1 space-y-1 px-3 py-4">
          {navItems.map(({ path, label, icon: Icon }) => {
            const isActive = location.pathname.startsWith(path)
            return (
              <Link
                key={path}
                to={path}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-gray-100 text-gray-900'
                    : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'
                }`}
              >
                <Icon className="h-5 w-5" />
                {label}
              </Link>
            )
          })}
        </nav>
      </aside>

      {/* 메인 영역 */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* 헤더 */}
        <header className="flex h-16 items-center justify-between border-b bg-white px-6">
          <div />
          <div className="flex items-center gap-4">
            {user && (
              <div className="flex items-center gap-2 text-sm text-gray-600">
                <User className="h-4 w-4" />
                <span>{user.full_name}</span>
                <span className="rounded bg-gray-100 px-2 py-0.5 text-xs">
                  {user.role}
                </span>
              </div>
            )}
            <button
              onClick={handleLogout}
              className="flex items-center gap-1 rounded-lg px-3 py-2 text-sm text-gray-600 hover:bg-gray-100"
            >
              <LogOut className="h-4 w-4" />
              로그아웃
            </button>
          </div>
        </header>

        {/* 콘텐츠 */}
        <main className="flex-1 overflow-auto p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

import { NavLink, Outlet } from 'react-router-dom'
import { cn } from '@/lib/utils'

/** 사이드바 내비게이션 메뉴 항목 정의 */
const navItems = [
  { to: '/dashboard', label: '대시보드', icon: '📊' },
  { to: '/garments', label: '의류 관리', icon: '👕' },
  { to: '/sessions', label: '피팅 세션', icon: '📋' },
  { to: '/monitoring', label: '모니터링', icon: '📡' },
] as const

/**
 * 공통 레이아웃 컴포넌트
 * 사이드바 내비게이션과 메인 콘텐츠 영역으로 구성된다.
 * React Router의 Outlet을 통해 자식 라우트를 렌더링한다.
 */
export function Layout(): React.ReactElement {
  return (
    <div className="flex h-screen bg-gray-50">
      {/* 사이드바 */}
      <aside className="flex w-64 flex-col border-r border-gray-200 bg-white">
        {/* 로고 영역 */}
        <div className="flex h-16 items-center border-b border-gray-200 px-6">
          <h1 className="text-xl font-bold text-gray-900">AutoFit</h1>
          <span className="ml-2 rounded bg-blue-100 px-2 py-0.5 text-xs font-medium text-blue-700">
            Admin
          </span>
        </div>

        {/* 내비게이션 메뉴 */}
        <nav className="flex-1 space-y-1 px-3 py-4">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-gray-700 hover:bg-gray-100 hover:text-gray-900',
                )
              }
            >
              <span>{item.icon}</span>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>

        {/* 하단 버전 정보 */}
        <div className="border-t border-gray-200 p-4">
          <p className="text-xs text-gray-500">AutoFit v0.1.0</p>
        </div>
      </aside>

      {/* 메인 콘텐츠 영역 */}
      <main className="flex-1 overflow-auto">
        {/* 상단 헤더 */}
        <header className="flex h-16 items-center justify-between border-b border-gray-200 bg-white px-6">
          <div />
          <button
            type="button"
            className="rounded-lg px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-100"
          >
            로그아웃
          </button>
        </header>

        {/* 페이지 콘텐츠 (자식 라우트 렌더링 지점) */}
        <div className="p-6">
          <Outlet />
        </div>
      </main>
    </div>
  )
}

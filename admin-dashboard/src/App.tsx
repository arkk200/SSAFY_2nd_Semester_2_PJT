import { useEffect } from 'react'
import { RouterProvider, createBrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from '@/components/Layout'
import { ProtectedRoute } from '@/components/ProtectedRoute'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { QueryErrorBoundary } from '@/components/QueryErrorBoundary'
import { RouteErrorFallback } from '@/components/RouteErrorFallback'
import { DashboardPage } from '@/routes/DashboardPage'
import { GarmentsPage } from '@/routes/GarmentsPage'
import { GarmentDetailPage } from '@/routes/GarmentDetailPage'
import { GarmentCreatePage } from '@/routes/GarmentCreatePage'
import { SessionsPage } from '@/routes/SessionsPage'
import { MonitoringPage } from '@/routes/MonitoringPage'
import { LoginPage } from '@/routes/LoginPage'
import { useAuthStore } from '@/stores/auth-store'
import { registerAuthErrorHandler } from '@/api/client'

// 401 인증 만료 시 Zustand 인증 스토어를 통해 상태를 정리한다
registerAuthErrorHandler(() => {
  useAuthStore.getState().clearAuth()
})

// TanStack Query 클라이언트 설정 (5분 stale, 1회 재시도)
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000,
      retry: 1,
    },
  },
})

// 애플리케이션 라우터 정의
const router = createBrowserRouter([
  {
    // 로그인 페이지 (레이아웃 없이 독립 렌더링)
    path: '/login',
    element: <LoginPage />,
    errorElement: <RouteErrorFallback />,
  },
  {
    // 보호 라우트 진입점
    path: '/',
    element: <ProtectedRoute />,
    errorElement: <RouteErrorFallback />,
    children: [
      {
        element: <Layout />,
        errorElement: <RouteErrorFallback />,
        children: [
          { index: true, element: <DashboardPage /> },
          { path: 'dashboard', element: <DashboardPage /> },
          { path: 'garments', element: <GarmentsPage /> },
          { path: 'garments/new', element: <GarmentCreatePage /> },
          { path: 'garments/:id', element: <GarmentDetailPage /> },
          { path: 'sessions', element: <SessionsPage /> },
          { path: 'monitoring', element: <MonitoringPage /> },
        ],
      },
    ],
  },
])

function AppRouter(): React.ReactElement {
  const hydrateAuth = useAuthStore((state) => state.hydrateAuth)

  useEffect(() => {
    void hydrateAuth()
  }, [hydrateAuth])

  return <RouterProvider router={router} />
}

/**
 * 애플리케이션 루트 컴포넌트
 * 글로벌 에러 바운더리, TanStack Query 프로바이더,
 * 라우터 프로바이더를 최상위에 구성한다.
 */
export function App(): React.ReactElement {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <QueryErrorBoundary>
          <AppRouter />
        </QueryErrorBoundary>
      </QueryClientProvider>
    </ErrorBoundary>
  )
}

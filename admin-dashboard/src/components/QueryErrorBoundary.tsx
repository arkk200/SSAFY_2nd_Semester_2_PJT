/**
 * TanStack Query 에러 리셋과 ErrorBoundary를 결합한 컴포넌트.
 * React Query의 에러 상태를 리셋하면서 에러 바운더리도 리셋한다.
 */
import { QueryErrorResetBoundary } from '@tanstack/react-query'
import { ErrorBoundary } from './ErrorBoundary'
import type { ReactNode } from 'react'

interface QueryErrorBoundaryProps {
  children: ReactNode
  /** 에러 발생 시 표시할 커스텀 폴백 UI */
  fallback?: ReactNode
}

/**
 * Query 에러 바운더리
 * TanStack Query의 QueryErrorResetBoundary와 ErrorBoundary를 결합하여
 * API 에러 발생 시 에러 화면을 표시하고, 다시 시도 시 쿼리 에러 상태도 함께 리셋한다.
 */
export function QueryErrorBoundary({
  children,
  fallback,
}: QueryErrorBoundaryProps): React.ReactElement {
  return (
    <QueryErrorResetBoundary>
      {({ reset }) => (
        <ErrorBoundary onReset={reset} fallback={fallback}>
          {children}
        </ErrorBoundary>
      )}
    </QueryErrorResetBoundary>
  )
}

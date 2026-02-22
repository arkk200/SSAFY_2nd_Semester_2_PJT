/**
 * 글로벌 에러 바운더리 컴포넌트
 * React 렌더링 중 발생하는 에러를 캐치하여 폴백 UI를 표시한다.
 * 함수 컴포넌트에서는 componentDidCatch를 사용할 수 없으므로 클래스 컴포넌트로 구현한다.
 */
import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { AlertTriangle, RotateCcw } from 'lucide-react'

interface ErrorBoundaryProps {
  children: ReactNode
  /** 에러 발생 시 표시할 커스텀 폴백 UI */
  fallback?: ReactNode
  /** 에러 리셋 시 호출되는 콜백 (QueryErrorResetBoundary 연동용) */
  onReset?: () => void
}

interface ErrorBoundaryState {
  hasError: boolean
  error: Error | null
}

/**
 * 글로벌 에러 바운더리
 * 하위 컴포넌트 트리에서 발생한 렌더링 에러를 캐치하여
 * 앱 전체가 크래시되지 않도록 폴백 UI를 표시한다.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    // 에러 정보를 콘솔에 기록 (프로덕션에서는 모니터링 서비스로 전송 가능)
    console.error('[에러 바운더리] 렌더링 중 에러 발생:', error)
    console.error('[에러 바운더리] 컴포넌트 스택:', errorInfo.componentStack)
  }

  /** 에러 상태를 리셋하여 컴포넌트를 다시 렌더링한다. */
  handleReset = (): void => {
    this.props.onReset?.()
    this.setState({ hasError: false, error: null })
  }

  render(): ReactNode {
    if (!this.state.hasError) {
      return this.props.children
    }

    // 커스텀 폴백이 제공된 경우 해당 UI를 표시
    if (this.props.fallback) {
      return this.props.fallback
    }

    // 기본 에러 폴백 UI
    return (
      <div className="flex min-h-[400px] items-center justify-center p-6">
        <div className="w-full max-w-md rounded-lg bg-white p-8 text-center shadow-lg">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-red-100">
            <AlertTriangle className="h-7 w-7 text-red-600" />
          </div>
          <h2 className="mb-2 text-xl font-bold text-gray-900">
            문제가 발생했습니다
          </h2>
          <p className="mb-6 text-sm text-gray-500">
            예상치 못한 오류가 발생했습니다. 다시 시도해 주세요.
          </p>
          {this.state.error && (
            <details className="mb-6 text-left">
              <summary className="cursor-pointer text-xs text-gray-400 hover:text-gray-600">
                오류 상세 정보
              </summary>
              <pre className="mt-2 overflow-auto rounded bg-gray-50 p-3 text-xs text-gray-600">
                {this.state.error.message}
              </pre>
            </details>
          )}
          <button
            type="button"
            onClick={this.handleReset}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700"
          >
            <RotateCcw className="h-4 w-4" />
            다시 시도
          </button>
        </div>
      </div>
    )
  }
}

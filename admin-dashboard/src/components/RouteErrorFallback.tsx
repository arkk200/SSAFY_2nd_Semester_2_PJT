/**
 * React Router 에러 엘리먼트
 * 라우트 렌더링 중 발생하는 에러를 처리하여 사용자 친화적 폴백 UI를 표시한다.
 * createBrowserRouter의 errorElement로 사용된다.
 */
import { useNavigate, useRouteError, isRouteErrorResponse } from 'react-router-dom'
import { AlertTriangle, Home, RotateCcw } from 'lucide-react'

/**
 * 라우트 에러 폴백 컴포넌트
 * React Router에서 발생한 에러를 캐치하여
 * 404, 네트워크 에러 등 상황별 에러 메시지를 표시한다.
 */
export function RouteErrorFallback(): React.ReactElement {
  const error = useRouteError()
  const navigate = useNavigate()

  // HTTP 응답 에러 (404, 500 등) 처리
  const errorInfo = getErrorInfo(error)

  /** 현재 페이지를 새로고침한다. */
  const handleRetry = (): void => {
    navigate(0)
  }

  /** 대시보드 홈으로 이동한다. */
  const handleGoHome = (): void => {
    navigate('/')
  }

  return (
    <div className="flex min-h-[400px] items-center justify-center p-6">
      <div className="w-full max-w-md rounded-lg bg-white p-8 text-center shadow-lg">
        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-red-100">
          <AlertTriangle className="h-7 w-7 text-red-600" />
        </div>
        <h2 className="mb-2 text-xl font-bold text-gray-900">
          {errorInfo.title}
        </h2>
        <p className="mb-6 text-sm text-gray-500">
          {errorInfo.message}
        </p>
        <div className="flex items-center justify-center gap-3">
          <button
            type="button"
            onClick={handleGoHome}
            className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-50"
          >
            <Home className="h-4 w-4" />
            홈으로
          </button>
          <button
            type="button"
            onClick={handleRetry}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700"
          >
            <RotateCcw className="h-4 w-4" />
            다시 시도
          </button>
        </div>
      </div>
    </div>
  )
}

/** 에러 종류에 따른 표시 정보를 반환한다. */
function getErrorInfo(error: unknown): { title: string; message: string } {
  if (isRouteErrorResponse(error)) {
    if (error.status === 404) {
      return {
        title: '페이지를 찾을 수 없습니다',
        message: '요청하신 페이지가 존재하지 않습니다. 주소를 확인해 주세요.',
      }
    }
    return {
      title: `오류 ${String(error.status)}`,
      message: error.statusText || '서버에서 예상치 못한 오류가 발생했습니다.',
    }
  }

  if (error instanceof Error) {
    return {
      title: '문제가 발생했습니다',
      message: error.message,
    }
  }

  return {
    title: '알 수 없는 오류',
    message: '예상치 못한 오류가 발생했습니다. 다시 시도해 주세요.',
  }
}

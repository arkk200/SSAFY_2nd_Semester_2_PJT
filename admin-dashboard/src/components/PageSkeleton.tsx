/**
 * 페이지 로딩 스켈레톤 컴포넌트 모음
 * 데이터를 불러오는 동안 사용자에게 레이아웃 힌트를 제공한다.
 */

/** 통계 카드 스켈레톤 */
export function CardSkeleton(): React.ReactElement {
  return (
    <div className="animate-pulse rounded-lg bg-white p-6 shadow-sm">
      <div className="flex items-center gap-3">
        <div className="h-10 w-10 rounded-lg bg-gray-200" />
        <div className="space-y-2">
          <div className="h-3 w-20 rounded bg-gray-200" />
          <div className="h-6 w-16 rounded bg-gray-200" />
        </div>
      </div>
    </div>
  )
}

/** 테이블 스켈레톤 */
export function TableSkeleton({ rows = 5 }: { rows?: number }): React.ReactElement {
  return (
    <div className="animate-pulse rounded-lg bg-white shadow-sm">
      {/* 테이블 헤더 스켈레톤 */}
      <div className="border-b px-6 py-4">
        <div className="h-5 w-28 rounded bg-gray-200" />
      </div>
      {/* 테이블 행 스켈레톤 */}
      <div className="divide-y">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="flex items-center gap-4 px-6 py-4">
            <div className="h-3 w-16 rounded bg-gray-200" />
            <div className="h-3 w-24 rounded bg-gray-200" />
            <div className="h-3 w-32 rounded bg-gray-200" />
            <div className="h-3 w-20 rounded bg-gray-200" />
            <div className="h-3 w-16 rounded bg-gray-200" />
          </div>
        ))}
      </div>
    </div>
  )
}

/** 상세 페이지 스켈레톤 (헤더 + 카드 2개) */
export function DetailSkeleton(): React.ReactElement {
  return (
    <div className="animate-pulse space-y-6">
      {/* 헤더 스켈레톤 */}
      <div className="flex items-center gap-4">
        <div className="h-9 w-9 rounded-lg bg-gray-200" />
        <div className="space-y-2">
          <div className="h-7 w-48 rounded bg-gray-200" />
          <div className="h-4 w-32 rounded bg-gray-200" />
        </div>
      </div>
      {/* 기본 정보 카드 스켈레톤 */}
      <div className="rounded-lg border bg-white p-6">
        <div className="mb-4 h-5 w-24 rounded bg-gray-200" />
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="space-y-2">
              <div className="h-3 w-16 rounded bg-gray-200" />
              <div className="h-5 w-24 rounded bg-gray-200" />
            </div>
          ))}
        </div>
      </div>
      {/* 테이블 카드 스켈레톤 */}
      <div className="rounded-lg border bg-white p-6">
        <div className="mb-4 h-5 w-28 rounded bg-gray-200" />
        <div className="space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="flex gap-4">
              <div className="h-4 w-12 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200" />
              <div className="h-4 w-16 rounded bg-gray-200" />
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

/** 페이지 전체 스켈레톤 (카드 4개 + 테이블) */
export function PageSkeleton(): React.ReactElement {
  return (
    <div className="space-y-6">
      {/* 제목 스켈레톤 */}
      <div className="h-8 w-32 animate-pulse rounded bg-gray-200" />
      {/* 통계 카드 영역 */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <CardSkeleton key={i} />
        ))}
      </div>
      {/* 테이블 영역 */}
      <TableSkeleton />
    </div>
  )
}

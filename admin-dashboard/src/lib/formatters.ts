/**
 * 날짜/시간 및 숫자 포맷팅 유틸리티.
 * 대시보드, 세션 등 여러 페이지에서 공통으로 사용한다.
 */

/** 날짜를 한국 시간 형식으로 포맷한다. */
export function formatDateTime(dateStr: string): string {
  const date = new Date(dateStr)
  return date.toLocaleString('ko-KR', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** 지속 시간(초)을 사람이 읽기 쉬운 형식으로 변환한다. */
export function formatDuration(seconds: number | null): string {
  if (seconds === null) return '-'
  if (seconds < 60) return String(seconds) + '초'
  const minutes = Math.floor(seconds / 60)
  const remainingSeconds = seconds % 60
  if (minutes < 60) return String(minutes) + '분 ' + String(remainingSeconds) + '초'
  const hours = Math.floor(minutes / 60)
  const remainingMinutes = minutes % 60
  return String(hours) + '시간 ' + String(remainingMinutes) + '분'
}

/** Decimal 값을 안전하게 소수점 포맷한다. */
export function formatDecimal(
  value: number | string | null | undefined,
  digits: number = 1,
): string {
  if (value === null || value === undefined) return '-'
  return Number(value).toFixed(digits)
}

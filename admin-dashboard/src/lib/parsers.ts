/** API 응답 데이터 파싱 유틸리티.
 *
 * 백엔드 응답에서 Decimal 필드가 문자열로 올 수 있는 경우의 안전한 변환을 제공한다.
 */

/** nullable 숫자/문자열을 안전하게 파싱한다 */
export function parseNullableNumber(value: number | string | null): number | null {
  if (value === null) {
    return null
  }
  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : null
  }
  const parsed = Number(value)
  return Number.isFinite(parsed) ? parsed : null
}

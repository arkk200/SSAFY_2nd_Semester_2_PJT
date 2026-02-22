/** 의류 관련 한국어 레이블 상수.
 *
 * GarmentsPage, GarmentDetailPage 등에서 공통으로 사용한다.
 */

/** 카테고리 한국어 레이블 매핑 */
export const CATEGORY_LABELS: Record<string, string> = {
  tshirt: '티셔츠',
  shirt: '셔츠',
  jacket: '재킷',
  pants: '바지',
}

/** 의류 상태 한국어 레이블 매핑 */
export const STATUS_LABELS: Record<string, string> = {
  draft: '초안',
  active: '활성',
  inactive: '비활성',
}

/** 재질 그룹 한국어 레이블 매핑 */
export const MATERIAL_GROUP_LABELS: Record<string, string> = {
  knit: '니트',
  cotton_woven: '면직',
  stretch_blend: '스트레치 혼방',
  default: '기본',
}

/** 품질 등급 한국어 레이블 매핑 */
export const QUALITY_GRADE_LABELS: Record<string, string> = {
  A: 'A등급 (고정밀)',
  B: 'B등급 (표준)',
  C: 'C등급 (추정치)',
}

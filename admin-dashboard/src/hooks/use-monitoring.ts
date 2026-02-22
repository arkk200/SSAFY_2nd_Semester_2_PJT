/** 모니터링 TanStack Query 커스텀 훅.
 *
 * 5초 간격 폴링으로 실시간 모니터링 데이터를 자동 갱신한다.
 */

import { useQuery } from '@tanstack/react-query'
import { fetchMonitoringMetrics } from '@/api/monitoring'

/** 모니터링 폴링 주기 (밀리초) */
const POLLING_INTERVAL_MS = 5000

/** 모니터링 메트릭 조회 훅. 5초 간격 자동 폴링을 수행한다. */
export function useMonitoring() {
  return useQuery({
    queryKey: ['monitoring'],
    queryFn: fetchMonitoringMetrics,
    refetchInterval: POLLING_INTERVAL_MS,
    // 폴링 데이터는 항상 최신이어야 하므로 staleTime을 짧게 설정한다
    staleTime: POLLING_INTERVAL_MS,
  })
}

"""Prometheus 메트릭 계측 모듈.

HTTP 요청과 핵심 비즈니스 이벤트를 계측한다.
"""

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

# ---------- 이벤트 소비자 메트릭 ----------

EVENT_CONSUMER_BATCH_TOTAL = Counter(
    "autofit_event_consumer_batch_total",
    "이벤트 소비자 배치 처리 총합",
    ["status"],  # flushed, error
)

EVENT_CONSUMER_BATCH_SIZE = Histogram(
    "autofit_event_consumer_batch_size",
    "이벤트 소비자 배치 크기 분포",
    buckets=(1, 2, 5, 10, 20, 50),
)

EVENT_CONSUMER_DESERIALIZE_ERROR = Counter(
    "autofit_event_consumer_deserialize_error_total",
    "이벤트 역직렬화 실패 총합",
)

EVENT_CONSUMER_FLUSH_DURATION = Histogram(
    "autofit_event_consumer_flush_duration_seconds",
    "이벤트 소비자 배치 플러시 소요 시간(초)",
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

EVENT_CONSUMER_REDIS_RECONNECTIONS = Counter(
    "autofit_event_consumer_redis_reconnections_total",
    "Redis 재연결 시도 총합",
    ["result"],  # success, failure
)

EVENT_CONSUMER_PENDING_BATCH = Gauge(
    "autofit_event_consumer_pending_batch_size",
    "현재 대기 중인 배치 이벤트 수",
)

METRICS_CONTENT_TYPE = CONTENT_TYPE_LATEST

HTTP_REQUEST_TOTAL = Counter(
    "autofit_http_request_total",
    "HTTP 요청 총합",
    ["method", "path", "status_code"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "autofit_http_request_duration_seconds",
    "HTTP 요청 처리 시간(초)",
    ["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)

AUTH_ATTEMPT_TOTAL = Counter(
    "autofit_auth_attempt_total",
    "인증 시도 총합",
    ["result"],
)

FITTING_SESSION_TOTAL = Counter(
    "autofit_fitting_session_total",
    "피팅 세션 처리 총합",
    ["action"],
)

FITTING_EVENT_TOTAL = Counter(
    "autofit_fitting_event_total",
    "피팅 이벤트 처리 총합",
    ["status"],
)


def record_http_request(method: str, path: str, status_code: int, duration_seconds: float) -> None:
    """HTTP 요청 메트릭을 기록한다."""
    labels = {
        "method": method.upper(),
        "path": path,
        "status_code": str(status_code),
    }
    HTTP_REQUEST_TOTAL.labels(**labels).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=method.upper(), path=path).observe(duration_seconds)


def record_auth_attempt(result: str) -> None:
    """인증 시도 결과를 기록한다."""
    AUTH_ATTEMPT_TOTAL.labels(result=result).inc()


def record_fitting_session(action: str) -> None:
    """피팅 세션 처리 결과를 기록한다."""
    FITTING_SESSION_TOTAL.labels(action=action).inc()


def record_fitting_event(status: str, count: int = 1) -> None:
    """피팅 이벤트 처리 결과를 기록한다."""
    if count <= 0:
        return
    FITTING_EVENT_TOTAL.labels(status=status).inc(count)


def render_metrics() -> bytes:
    """Prometheus 수집용 메트릭 페이로드를 반환한다."""
    return generate_latest()

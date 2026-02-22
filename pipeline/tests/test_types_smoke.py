"""파이프라인 타입 계약 스모크 테스트."""

from core.types import CaptureOutput, FitClass, PipelineMetrics, QoSLevel


def test_types_smoke() -> None:
    """핵심 dataclass 생성이 실패하지 않아야 한다."""
    capture = CaptureOutput(
        frame_rgb=object(),
        frame_depth=object(),
        timestamp_ns=123,
        frame_id=1,
    )
    metrics = PipelineMetrics(frame_id=1, qos_level=QoSLevel.HIGH)

    assert capture.frame_id == 1
    assert metrics.qos_level == QoSLevel.HIGH
    assert FitClass.REGULAR == "regular"

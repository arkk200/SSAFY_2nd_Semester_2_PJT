"""스키마-DB 계약 일치성 검증 테스트."""

import pytest
from pydantic import ValidationError

from app.schemas.fitting import SessionCloseRequest
from app.schemas.garment import GarmentUpdateRequest
from app.schemas.store import DeviceCreateRequest, StoreUpdateRequest


def test_session_close_요청은_avg_fps_0을_거부해야_한다() -> None:
    """DB 제약(>0)과 맞추기 위해 0값을 허용하지 않아야 한다."""

    with pytest.raises(ValidationError):
        SessionCloseRequest(avg_fps=0)


def test_session_close_요청은_p95_latency_0을_거부해야_한다() -> None:
    """DB 제약(>0)과 맞추기 위해 0값을 허용하지 않아야 한다."""

    with pytest.raises(ValidationError):
        SessionCloseRequest(p95_latency_ms=0)


def test_store_update_요청은_location_길이를_제한해야_한다() -> None:
    """매장 location은 DB 스키마와 동일하게 최대 200자를 유지해야 한다."""

    too_long_location = "가" * 201

    with pytest.raises(ValidationError):
        StoreUpdateRequest(location=too_long_location)


def test_store_update_요청은_빈_본문을_거부해야_한다() -> None:
    """부분 업데이트는 최소 1개 이상의 필드를 포함해야 한다."""

    with pytest.raises(ValidationError):
        StoreUpdateRequest()


def test_store_update_요청은_null_필드를_거부해야_한다() -> None:
    """명시적 null은 비즈니스 규칙상 허용되지 않아야 한다."""

    with pytest.raises(ValidationError):
        StoreUpdateRequest(name=None)


def test_device_create_요청은_store_id_중복_필드를_거부해야_한다() -> None:
    """store_id는 경로 파라미터로만 받도록 바디 중복 입력을 차단해야 한다."""

    with pytest.raises(ValidationError):
        DeviceCreateRequest(
            device_code="MIRROR-GN-001",
            gpu_model="RTX 4090",
            store_id="00000000-0000-0000-0000-000000000001",
        )


def test_device_create_요청은_필수_필드로_생성할_수_있어야_한다() -> None:
    """유효한 요청은 정상적으로 모델 인스턴스를 생성해야 한다."""

    request = DeviceCreateRequest(device_code="MIRROR-GN-001", gpu_model="RTX 4090")

    assert request.device_code == "MIRROR-GN-001"
    assert request.gpu_model == "RTX 4090"


def test_garment_update_요청은_빈_본문을_거부해야_한다() -> None:
    """의류 부분 업데이트는 최소 1개 이상의 필드를 포함해야 한다."""

    with pytest.raises(ValidationError):
        GarmentUpdateRequest()


def test_garment_update_요청은_null_필드를_거부해야_한다() -> None:
    """의류 부분 업데이트에서 명시적 null은 허용되지 않아야 한다."""

    with pytest.raises(ValidationError):
        GarmentUpdateRequest(name=None)

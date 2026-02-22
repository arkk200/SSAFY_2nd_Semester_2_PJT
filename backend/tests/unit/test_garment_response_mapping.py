"""의류 응답 매핑 로직 단위 테스트."""

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

from app.api.v1.garments import _to_detail


def _build_complete_material() -> SimpleNamespace:
    """완전한 재질 객체를 생성한다."""
    return SimpleNamespace(
        id=uuid4(),
        material_group="cotton_woven",
        stretch_warp=Decimal("0.05"),
        stretch_weft=Decimal("0.10"),
        bending_stiffness=Decimal("1.20"),
        shear_coeff=Decimal("0.80"),
        areal_density=Decimal("180.0"),
        quality_grade="A",
    )


def _build_garment(material: SimpleNamespace | None) -> SimpleNamespace:
    """상세 변환 테스트용 의류 객체를 생성한다."""
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        sku_code="TS-TST-001",
        brand="AUTOFIT",
        category="tshirt",
        name="테스트 티셔츠",
        description=None,
        texture_uri=None,
        mesh_uri=None,
        thumbnail_uri=None,
        status="active",
        sizes=[],
        material=material,
        created_at=now,
        updated_at=now,
    )


def test_완전한_재질_데이터는_상세_응답으로_매핑되어야_한다() -> None:
    """필수 재질 필드가 모두 존재하면 material DTO가 포함되어야 한다."""
    detail = _to_detail(_build_garment(_build_complete_material()))

    assert detail.material is not None
    assert detail.material.material_group == "cotton_woven"
    assert detail.material.stretch_warp == Decimal("0.05")


def test_불완전한_재질_데이터는_상세_응답에서_생략되어야_한다() -> None:
    """필수 재질 필드가 누락된 경우 material은 None으로 반환되어야 한다."""
    incomplete_material = _build_complete_material()
    incomplete_material.stretch_warp = None

    detail = _to_detail(_build_garment(incomplete_material))

    assert detail.material is None

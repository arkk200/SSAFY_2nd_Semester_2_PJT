"""핏 오버레이 모델 테스트.

FitResult → QML 오버레이 데이터 변환 로직을 검증한다.
색상 매핑, 한국어 라벨, 가시성 제어를 테스트한다.
"""

from __future__ import annotations

from core.types import FitResult
from display.fit_overlay_model import (
    DEFAULT_COLOR,
    FIT_CLASS_COLORS,
    FIT_CLASS_LABELS,
    REGION_LABELS,
    FitOverlayModel,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_fit_result(
    chest: str = "regular",
    shoulder: str = "regular",
    waist: str = "regular",
    sleeve: str = "regular",
    overall: str = "regular",
    confidence: float = 0.85,
    recommendation: str = "M",
) -> FitResult:
    """테스트용 FitResult를 생성한다."""
    return FitResult(
        fit_scores={
            "chest": 0.5,
            "shoulder": 0.5,
            "waist": 0.5,
            "sleeve": 0.5,
        },
        fit_classes={
            "chest": chest,
            "shoulder": shoulder,
            "waist": waist,
            "sleeve": sleeve,
        },
        overall_class=overall,
        confidence=confidence,
        recommendation=recommendation,
    )


# ---------------------------------------------------------------------------
# BDD: 색상 매핑
# ---------------------------------------------------------------------------


class TestFitOverlay색상매핑:
    """핏 클래스 → 색상 매핑을 검증한다."""

    def test_tight_빨강(self) -> None:
        """tight 클래스는 빨강(#FF4444)이어야 한다."""
        assert FitOverlayModel.get_color("tight") == "#FF4444"

    def test_slim_주황(self) -> None:
        """slim 클래스는 주황(#FF8800)이어야 한다."""
        assert FitOverlayModel.get_color("slim") == "#FF8800"

    def test_regular_초록(self) -> None:
        """regular 클래스는 초록(#44CC44)이어야 한다."""
        assert FitOverlayModel.get_color("regular") == "#44CC44"

    def test_relaxed_파랑(self) -> None:
        """relaxed 클래스는 파랑(#4488FF)이어야 한다."""
        assert FitOverlayModel.get_color("relaxed") == "#4488FF"

    def test_oversized_보라(self) -> None:
        """oversized 클래스는 보라(#8844FF)이어야 한다."""
        assert FitOverlayModel.get_color("oversized") == "#8844FF"

    def test_알수없는_클래스_기본색(self) -> None:
        """알 수 없는 클래스는 기본 색상이어야 한다."""
        assert FitOverlayModel.get_color("unknown") == DEFAULT_COLOR

    def test_5개_색상_모두_정의(self) -> None:
        """5개 핏 클래스 색상이 모두 정의되어야 한다."""
        assert len(FIT_CLASS_COLORS) == 5


# ---------------------------------------------------------------------------
# BDD: 한국어 라벨
# ---------------------------------------------------------------------------


class TestFitOverlay라벨:
    """핏 클래스/부위 한국어 라벨을 검증한다."""

    def test_tight_라벨(self) -> None:
        """tight의 한국어 라벨은 '타이트'이어야 한다."""
        assert FitOverlayModel.get_label("tight") == "타이트"

    def test_regular_라벨(self) -> None:
        """regular의 한국어 라벨은 '정사이즈'이어야 한다."""
        assert FitOverlayModel.get_label("regular") == "정사이즈"

    def test_부위_라벨_4개(self) -> None:
        """부위 라벨이 4개 정의되어야 한다."""
        assert len(REGION_LABELS) == 4
        assert "chest" in REGION_LABELS
        assert "shoulder" in REGION_LABELS
        assert "waist" in REGION_LABELS
        assert "sleeve" in REGION_LABELS

    def test_가슴_라벨(self) -> None:
        """chest의 한국어 라벨은 '가슴'이어야 한다."""
        assert REGION_LABELS["chest"] == "가슴"

    def test_5개_클래스_라벨_모두_정의(self) -> None:
        """5개 핏 클래스 라벨이 모두 정의되어야 한다."""
        assert len(FIT_CLASS_LABELS) == 5


# ---------------------------------------------------------------------------
# BDD: 모델 초기 상태
# ---------------------------------------------------------------------------


class TestFitOverlayModel초기상태:
    """FitOverlayModel 초기 상태를 검증한다."""

    def test_초기_visible_False(self) -> None:
        """초기 상태에서 visible은 False이어야 한다."""
        model = FitOverlayModel()
        assert model.visible is False

    def test_초기_regions_비어있음(self) -> None:
        """초기 상태에서 regions는 비어있어야 한다."""
        model = FitOverlayModel()
        assert len(model.regions) == 0

    def test_초기_recommendation_빈문자열(self) -> None:
        """초기 상태에서 recommendation은 빈 문자열이어야 한다."""
        model = FitOverlayModel()
        assert model.recommendation == ""

    def test_초기_update_count_0(self) -> None:
        """초기 상태에서 update_count는 0이어야 한다."""
        model = FitOverlayModel()
        assert model.update_count == 0


# ---------------------------------------------------------------------------
# BDD: FitResult 업데이트
# ---------------------------------------------------------------------------


class TestFitOverlayModel업데이트:
    """FitResult 업데이트 로직을 검증한다."""

    def test_업데이트_후_visible_True(self) -> None:
        """FitResult 업데이트 후 visible이 True이어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())
        assert model.visible is True

    def test_업데이트_후_regions_4개(self) -> None:
        """업데이트 후 4개 부위 정보가 있어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())
        assert len(model.regions) == 4

    def test_부위별_색상_매핑(self) -> None:
        """부위별 핏 클래스에 따라 올바른 색상이 매핑되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(
            _make_fit_result(
                chest="tight",
                shoulder="regular",
                waist="relaxed",
                sleeve="slim",
            )
        )

        regions = {r.region: r for r in model.regions}

        assert regions["chest"].color == "#FF4444"
        assert regions["shoulder"].color == "#44CC44"
        assert regions["waist"].color == "#4488FF"
        assert regions["sleeve"].color == "#FF8800"

    def test_부위별_한국어_라벨(self) -> None:
        """부위별 한국어 라벨이 올바르게 설정되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result(chest="tight"))

        regions = {r.region: r for r in model.regions}

        assert regions["chest"].region_label == "가슴"
        assert regions["chest"].fit_class_label == "타이트"

    def test_추천사이즈_업데이트(self) -> None:
        """추천 사이즈가 올바르게 업데이트되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result(recommendation="L"))
        assert model.recommendation == "L"

    def test_신뢰도_퍼센트_변환(self) -> None:
        """신뢰도가 퍼센트로 변환되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result(confidence=0.85))
        assert model.confidence_percent == 85

    def test_신뢰도_반올림(self) -> None:
        """신뢰도가 반올림되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result(confidence=0.876))
        assert model.confidence_percent == 88

    def test_종합_핏_클래스(self) -> None:
        """종합 핏 클래스가 올바르게 설정되어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result(overall="relaxed"))
        assert model.overall_class == "relaxed"
        assert model.overall_color == "#4488FF"

    def test_update_count_증가(self) -> None:
        """업데이트마다 카운터가 증가해야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())
        assert model.update_count == 1
        model.update_fit(_make_fit_result())
        assert model.update_count == 2

    def test_연속_업데이트_시_데이터_교체(self) -> None:
        """연속 업데이트 시 이전 데이터가 새 데이터로 교체되어야 한다."""
        model = FitOverlayModel()

        model.update_fit(_make_fit_result(recommendation="M"))
        assert model.recommendation == "M"

        model.update_fit(_make_fit_result(recommendation="L"))
        assert model.recommendation == "L"


# ---------------------------------------------------------------------------
# BDD: clear 동작
# ---------------------------------------------------------------------------


class TestFitOverlayModel초기화:
    """clear() 호출 시 모델 초기화를 검증한다."""

    def test_clear_후_visible_False(self) -> None:
        """clear() 후 visible이 False이어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())
        assert model.visible is True

        model.clear()
        assert model.visible is False

    def test_clear_후_regions_비어있음(self) -> None:
        """clear() 후 regions가 비어있어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())

        model.clear()
        assert len(model.regions) == 0


# ---------------------------------------------------------------------------
# BDD: QML 딕셔너리 변환
# ---------------------------------------------------------------------------


class TestFitOverlayModelQML변환:
    """to_qml_dict() 변환을 검증한다."""

    def test_qml_dict_키_존재(self) -> None:
        """QML 딕셔너리에 필수 키가 있어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())

        d = model.to_qml_dict()

        assert "visible" in d
        assert "overallClass" in d
        assert "overallLabel" in d
        assert "overallColor" in d
        assert "recommendation" in d
        assert "confidencePercent" in d
        assert "regions" in d

    def test_qml_dict_regions_구조(self) -> None:
        """QML regions에 region, color, fitClassLabel 등이 있어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())

        regions = model.to_qml_dict()["regions"]
        assert len(regions) == 4

        first = regions[0]
        assert "region" in first
        assert "regionLabel" in first
        assert "fitClass" in first
        assert "fitClassLabel" in first
        assert "score" in first
        assert "color" in first

    def test_qml_dict_camelCase(self) -> None:
        """QML 딕셔너리 키가 camelCase이어야 한다."""
        model = FitOverlayModel()
        model.update_fit(_make_fit_result())

        d = model.to_qml_dict()

        # snake_case가 아닌 camelCase 확인
        assert "overall_class" not in d
        assert "overallClass" in d

"""Fit Engine 단위 테스트.

BDD 시나리오(pipeline/tests/features/fit_engine.feature)를 일반 pytest로 구현한다.
3가지 체형(표준/마른/큰) × 4가지 사이즈(S/M/L/XL) = 12개 핵심 케이스와
신축성 효과, 동작 효과, 사이즈 추천, 엣지 케이스를 검증한다.
"""

from __future__ import annotations

import pytest

from core.types import FitClass, FitResult
from physics.fit_engine import REGIONS, WEIGHTS, FitEngine

# ---------------------------------------------------------------------------
# 테스트 픽스처: 재질 파라미터
# ---------------------------------------------------------------------------

COTTON_WOVEN: dict[str, float] = {
    "stretch_warp": 0.03,
    "stretch_weft": 0.04,
    "bending_stiffness": 0.020,
    "shear_coeff": 0.025,
    "areal_density": 180.0,
}

KNIT: dict[str, float] = {
    "stretch_warp": 0.15,
    "stretch_weft": 0.18,
    "bending_stiffness": 0.005,
    "shear_coeff": 0.01,
    "areal_density": 150.0,
}

STRETCH_BLEND: dict[str, float] = {
    "stretch_warp": 0.25,
    "stretch_weft": 0.28,
    "bending_stiffness": 0.008,
    "shear_coeff": 0.015,
    "areal_density": 160.0,
}

# ---------------------------------------------------------------------------
# 테스트 픽스처: 체형 (신체 치수)
# ---------------------------------------------------------------------------

# 표준 체형
BODY_STANDARD: dict[str, float] = {
    "chest_cm": 95.0,
    "shoulder_cm": 43.0,
    "waist_cm": 82.0,
    "sleeve_cm": 58.0,
}

# 마른 체형
BODY_SLIM: dict[str, float] = {
    "chest_cm": 85.0,
    "shoulder_cm": 40.0,
    "waist_cm": 72.0,
    "sleeve_cm": 55.0,
}

# 큰 체형
BODY_LARGE: dict[str, float] = {
    "chest_cm": 105.0,
    "shoulder_cm": 47.0,
    "waist_cm": 92.0,
    "sleeve_cm": 62.0,
}

# ---------------------------------------------------------------------------
# 테스트 픽스처: 의류 사이즈
# ---------------------------------------------------------------------------

SIZE_S: dict[str, float] = {
    "chest_cm": 90.0,
    "shoulder_cm": 41.0,
    "waist_cm": 78.0,
    "sleeve_cm": 56.0,
}

SIZE_M: dict[str, float] = {
    "chest_cm": 98.0,
    "shoulder_cm": 44.0,
    "waist_cm": 85.0,
    "sleeve_cm": 59.0,
}

SIZE_L: dict[str, float] = {
    "chest_cm": 108.0,
    "shoulder_cm": 48.0,
    "waist_cm": 94.0,
    "sleeve_cm": 63.0,
}

SIZE_XL: dict[str, float] = {
    "chest_cm": 115.0,
    "shoulder_cm": 50.0,
    "waist_cm": 100.0,
    "sleeve_cm": 66.0,
}

ALL_SIZES: dict[str, dict[str, float]] = {
    "S": SIZE_S,
    "M": SIZE_M,
    "L": SIZE_L,
    "XL": SIZE_XL,
}

# 유효한 FitClass 값 목록
VALID_FIT_CLASSES: set[str] = {fc.value for fc in FitClass}


# ---------------------------------------------------------------------------
# 헬퍼 함수
# ---------------------------------------------------------------------------


def _assert_scores_in_range(result: FitResult) -> None:
    """모든 부위별 핏 점수가 0~1 범위인지 검증한다."""
    for region in REGIONS:
        score = result.fit_scores[region]
        assert 0.0 <= score <= 1.0, f"{region} 핏 점수가 범위를 벗어남: {score}"


def _assert_valid_fit_classes(result: FitResult) -> None:
    """모든 부위별 핏 클래스가 유효한 FitClass 값인지 검증한다."""
    for region in REGIONS:
        cls = result.fit_classes[region]
        assert cls in VALID_FIT_CLASSES, f"{region} 핏 클래스가 유효하지 않음: {cls}"
    assert result.overall_class in VALID_FIT_CLASSES, (
        f"종합 핏 클래스가 유효하지 않음: {result.overall_class}"
    )


# ===========================================================================
# 12개 핵심 테스트 케이스: 체형별 사이즈 핏 판정
# ===========================================================================


class TestFitEngine핏판정:
    """체형별 사이즈 핏 판정 시나리오 테스트.

    3체형 × 4사이즈 = 12개 케이스를 검증한다.
    """

    # -----------------------------------------------------------------------
    # 표준 체형 (가슴95 / 어깨43 / 허리82 / 소매58) + cotton_woven
    # -----------------------------------------------------------------------

    def test_표준체형_S사이즈_tight(self) -> None:
        """표준 체형이 S사이즈를 입으면 tight로 판정되어야 한다.

        근거: 가슴 ease=-5cm, 어깨 ease=-2cm → 전반적으로 작음
        """
        result = FitEngine.compute(BODY_STANDARD, SIZE_S, COTTON_WOVEN)

        assert result.overall_class == FitClass.TIGHT.value, (
            f"표준+S: 예상 tight, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_표준체형_M사이즈_regular(self) -> None:
        """표준 체형이 M사이즈를 입으면 regular로 판정되어야 한다.

        근거: 가슴 ease=+3cm, 어깨 ease=+1cm → 적절한 여유
        """
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)

        assert result.overall_class == FitClass.REGULAR.value, (
            f"표준+M: 예상 regular, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_표준체형_L사이즈_oversized(self) -> None:
        """표준 체형이 L사이즈를 입으면 oversized로 판정되어야 한다.

        근거: 가슴 ease=+13cm, 어깨 ease=+5cm → 상당히 큼
        """
        result = FitEngine.compute(BODY_STANDARD, SIZE_L, COTTON_WOVEN)

        assert result.overall_class == FitClass.OVERSIZED.value, (
            f"표준+L: 예상 oversized, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_표준체형_XL사이즈_oversized(self) -> None:
        """표준 체형이 XL사이즈를 입으면 oversized로 판정되어야 한다.

        근거: 가슴 ease=+20cm, 어깨 ease=+7cm → 매우 큼
        """
        result = FitEngine.compute(BODY_STANDARD, SIZE_XL, COTTON_WOVEN)

        assert result.overall_class == FitClass.OVERSIZED.value, (
            f"표준+XL: 예상 oversized, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    # -----------------------------------------------------------------------
    # 마른 체형 (가슴85 / 어깨40 / 허리72 / 소매55) + knit
    # -----------------------------------------------------------------------

    def test_마른체형_S사이즈_regular(self) -> None:
        """마른 체형이 S사이즈(knit)를 입으면 regular로 판정되어야 한다.

        근거: 가슴 ease=+5cm이지만 기대 여유량 보정 후 적절, knit 신축성 추가
        """
        result = FitEngine.compute(BODY_SLIM, SIZE_S, KNIT)

        assert result.overall_class == FitClass.REGULAR.value, (
            f"마른+S(knit): 예상 regular, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_마른체형_M사이즈_oversized(self) -> None:
        """마른 체형이 M사이즈(knit)를 입으면 oversized로 판정되어야 한다.

        근거: 가슴 ease=+13cm → 매우 여유로움
        """
        result = FitEngine.compute(BODY_SLIM, SIZE_M, KNIT)

        assert result.overall_class == FitClass.OVERSIZED.value, (
            f"마른+M(knit): 예상 oversized, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_마른체형_L사이즈_oversized(self) -> None:
        """마른 체형이 L사이즈(knit)를 입으면 oversized로 판정되어야 한다.

        근거: 가슴 ease=+23cm → 과도하게 큼
        """
        result = FitEngine.compute(BODY_SLIM, SIZE_L, KNIT)

        assert result.overall_class == FitClass.OVERSIZED.value, (
            f"마른+L(knit): 예상 oversized, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_마른체형_XL사이즈_oversized(self) -> None:
        """마른 체형이 XL사이즈(knit)를 입으면 oversized로 판정되어야 한다.

        근거: 가슴 ease=+30cm → 극도로 큼
        """
        result = FitEngine.compute(BODY_SLIM, SIZE_XL, KNIT)

        assert result.overall_class == FitClass.OVERSIZED.value, (
            f"마른+XL(knit): 예상 oversized, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    # -----------------------------------------------------------------------
    # 큰 체형 (가슴105 / 어깨47 / 허리92 / 소매62) + stretch_blend
    # -----------------------------------------------------------------------

    def test_큰체형_S사이즈_tight(self) -> None:
        """큰 체형이 S사이즈(stretch_blend)를 입으면 tight로 판정되어야 한다.

        근거: 가슴 ease=-15cm → 신축성이 있어도 매우 작음
        """
        result = FitEngine.compute(BODY_LARGE, SIZE_S, STRETCH_BLEND)

        assert result.overall_class == FitClass.TIGHT.value, (
            f"큰+S(stretch): 예상 tight, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_큰체형_M사이즈_tight(self) -> None:
        """큰 체형이 M사이즈(stretch_blend)를 입으면 tight로 판정되어야 한다.

        근거: 가슴 ease=-7cm → 신축성으로 약간 보정되나 여전히 작음
        """
        result = FitEngine.compute(BODY_LARGE, SIZE_M, STRETCH_BLEND)

        assert result.overall_class == FitClass.TIGHT.value, (
            f"큰+M(stretch): 예상 tight, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_큰체형_L사이즈_regular(self) -> None:
        """큰 체형이 L사이즈(stretch_blend)를 입으면 regular로 판정되어야 한다.

        근거: 가슴 ease=+3cm → 신축 소재와 함께 적절한 여유
        """
        result = FitEngine.compute(BODY_LARGE, SIZE_L, STRETCH_BLEND)

        assert result.overall_class == FitClass.REGULAR.value, (
            f"큰+L(stretch): 예상 regular, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)

    def test_큰체형_XL사이즈_relaxed(self) -> None:
        """큰 체형이 XL사이즈(stretch_blend)를 입으면 relaxed로 판정되어야 한다.

        근거: 가슴 ease=+10cm → 여유 있지만 oversized까지는 아님
        """
        result = FitEngine.compute(BODY_LARGE, SIZE_XL, STRETCH_BLEND)

        assert result.overall_class == FitClass.RELAXED.value, (
            f"큰+XL(stretch): 예상 relaxed, 실제 {result.overall_class}"
        )
        _assert_scores_in_range(result)
        _assert_valid_fit_classes(result)


# ===========================================================================
# 재질 신축성 효과 테스트
# ===========================================================================


class TestFitEngine신축성효과:
    """동일한 신체/의류 치수에서 재질에 따른 핏 점수 변화를 검증한다."""

    def test_니트가_면직물보다_핏점수가_높아야_한다(self) -> None:
        """같은 조건에서 신축성 높은 니트의 핏 점수가 면직물보다 높아야 한다.

        신축성이 높으면 유효 여유량이 증가하여 핏 점수가 상승한다.
        """
        result_cotton = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        result_knit = FitEngine.compute(BODY_STANDARD, SIZE_M, KNIT)

        overall_cotton = sum(result_cotton.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        overall_knit = sum(result_knit.fit_scores[r] * WEIGHTS[r] for r in REGIONS)

        assert overall_knit > overall_cotton, (
            f"니트({overall_knit:.4f})가 면직물({overall_cotton:.4f})보다 높아야 함"
        )

    def test_부위별로도_니트가_면직물보다_높아야_한다(self) -> None:
        """모든 부위에서 니트의 핏 점수가 면직물보다 높아야 한다."""
        result_cotton = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        result_knit = FitEngine.compute(BODY_STANDARD, SIZE_M, KNIT)

        for region in REGIONS:
            assert result_knit.fit_scores[region] > result_cotton.fit_scores[region], (
                f"{region}: 니트({result_knit.fit_scores[region]}) > "
                f"면직물({result_cotton.fit_scores[region]}) 이어야 함"
            )

    def test_stretch_blend가_가장_높은_핏점수(self) -> None:
        """stretch_blend가 세 재질 중 가장 높은 핏 점수를 가져야 한다."""
        result_cotton = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        result_knit = FitEngine.compute(BODY_STANDARD, SIZE_M, KNIT)
        result_stretch = FitEngine.compute(BODY_STANDARD, SIZE_M, STRETCH_BLEND)

        overall_cotton = sum(result_cotton.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        overall_knit = sum(result_knit.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        overall_stretch = sum(result_stretch.fit_scores[r] * WEIGHTS[r] for r in REGIONS)

        assert overall_stretch > overall_knit > overall_cotton, (
            f"stretch({overall_stretch:.4f}) > knit({overall_knit:.4f}) > "
            f"cotton({overall_cotton:.4f}) 이어야 함"
        )


# ===========================================================================
# 동작 진폭 효과 테스트
# ===========================================================================


class TestFitEngine동작효과:
    """동작 진폭이 핏 점수에 미치는 영향을 검증한다."""

    def test_활발한_동작이_핏점수를_낮춰야_한다(self) -> None:
        """활발한 동작(0.8)의 핏 점수가 정지 상태(0.0)보다 낮아야 한다.

        움직임이 클수록 의류가 더 타이트하게 느껴진다.
        """
        result_still = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.0)
        result_active = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.8)

        overall_still = sum(result_still.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        overall_active = sum(result_active.fit_scores[r] * WEIGHTS[r] for r in REGIONS)

        assert overall_active < overall_still, (
            f"활발({overall_active:.4f}) < 정지({overall_still:.4f}) 이어야 함"
        )

    def test_부위별로도_동작이_핏점수를_낮춰야_한다(self) -> None:
        """모든 부위에서 활발한 동작의 핏 점수가 정지보다 낮아야 한다."""
        result_still = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.0)
        result_active = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.8)

        for region in REGIONS:
            assert result_active.fit_scores[region] < result_still.fit_scores[region], (
                f"{region}: 활발({result_active.fit_scores[region]}) < "
                f"정지({result_still.fit_scores[region]}) 이어야 함"
            )

    def test_동작이_없으면_핏점수에_영향이_없어야_한다(self) -> None:
        """motion=0.0일 때 동작 페널티가 0이어야 한다."""
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.0)
        # 정지 상태에서 M사이즈는 regular 범위
        assert result.overall_class == FitClass.REGULAR.value


# ===========================================================================
# 사이즈 추천 테스트
# ===========================================================================


class TestFitEngine사이즈추천:
    """Fit Engine의 사이즈 추천 기능을 검증한다."""

    def test_표준체형_추천사이즈_M(self) -> None:
        """표준 체형에게 M사이즈가 추천되어야 한다.

        M사이즈의 종합 핏 점수가 0.5에 가장 가깝기 때문이다.
        """
        result = FitEngine.recommend(BODY_STANDARD, ALL_SIZES, COTTON_WOVEN)

        assert result.recommendation == "M", f"표준 체형 추천: 예상 M, 실제 {result.recommendation}"

    def test_추천사이즈가_0점5에_가장_가까워야_한다(self) -> None:
        """추천된 사이즈의 종합 점수가 0.5에 가장 가까운지 검증한다."""
        result = FitEngine.recommend(BODY_STANDARD, ALL_SIZES, COTTON_WOVEN)

        # 추천된 사이즈의 종합 점수
        recommended_overall = sum(result.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        recommended_diff = abs(recommended_overall - 0.5)

        # 다른 모든 사이즈의 종합 점수와 비교
        for size_label, garment in ALL_SIZES.items():
            other_result = FitEngine.compute(BODY_STANDARD, garment, COTTON_WOVEN)
            other_overall = sum(other_result.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
            other_diff = abs(other_overall - 0.5)

            assert recommended_diff <= other_diff, (
                f"추천({result.recommendation}, diff={recommended_diff:.4f})이 "
                f"{size_label}(diff={other_diff:.4f})보다 0.5에 가까워야 함"
            )

    def test_큰체형_추천사이즈_L(self) -> None:
        """큰 체형에게 L사이즈가 추천되어야 한다.

        L사이즈의 종합 핏 점수가 0.5에 가장 가깝기 때문이다.
        """
        result = FitEngine.recommend(BODY_LARGE, ALL_SIZES, STRETCH_BLEND)

        assert result.recommendation == "L", f"큰 체형 추천: 예상 L, 실제 {result.recommendation}"

    def test_추천결과에_핏정보가_포함되어야_한다(self) -> None:
        """추천 결과에 핏 점수, 클래스, 신뢰도가 포함되어야 한다."""
        result = FitEngine.recommend(BODY_STANDARD, ALL_SIZES, COTTON_WOVEN)

        assert len(result.fit_scores) == len(REGIONS), "핏 점수 개수가 부위 수와 일치해야 함"
        assert len(result.fit_classes) == len(REGIONS), "핏 클래스 개수가 부위 수와 일치해야 함"
        assert result.overall_class in VALID_FIT_CLASSES
        assert 0.0 <= result.confidence <= 1.0
        assert result.recommendation != ""


# ===========================================================================
# 엣지 케이스 테스트
# ===========================================================================


class TestFitEngine엣지케이스:
    """엣지 케이스를 검증한다."""

    def test_빈_garment_sizes_추천불가_반환(self) -> None:
        """garment_sizes가 비어 있으면 추천 불가 상태를 반환해야 한다."""
        result = FitEngine.recommend(BODY_STANDARD, {}, COTTON_WOVEN)

        assert result.recommendation == "", "빈 garment_sizes에서 추천 사이즈는 비어 있어야 함"
        assert result.fit_scores == {}
        assert result.fit_classes == {}

    def test_motion_범위_초과_클램핑(self) -> None:
        """motion이 1.0을 초과하면 1.0으로 클램핑되어야 한다."""
        result_clamped = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=1.5)
        result_max = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=1.0)

        assert result_clamped.fit_scores == result_max.fit_scores, (
            "motion=1.5와 motion=1.0의 결과가 동일해야 함"
        )

    def test_motion_음수_클램핑(self) -> None:
        """motion이 음수이면 0.0으로 클램핑되어야 한다."""
        result_negative = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=-0.5)
        result_zero = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN, motion=0.0)

        assert result_negative.fit_scores == result_zero.fit_scores, (
            "motion=-0.5와 motion=0.0의 결과가 동일해야 함"
        )

    def test_측정값_0이면_신뢰도_저하(self) -> None:
        """신체 치수가 0이면 해당 부위의 신뢰도가 반영되지 않아야 한다."""
        body_with_zero = {
            "chest_cm": 0.0,  # 유효하지 않은 측정값
            "shoulder_cm": 43.0,
            "waist_cm": 82.0,
            "sleeve_cm": 58.0,
        }
        result = FitEngine.compute(body_with_zero, SIZE_M, COTTON_WOVEN)

        # 4개 부위 중 1개가 유효하지 않으므로 신뢰도 = 3/4 = 0.75
        assert result.confidence == 0.75, f"신뢰도: 예상 0.75, 실제 {result.confidence}"

    def test_모든_측정값_0이면_신뢰도_0(self) -> None:
        """모든 신체 치수가 0이면 신뢰도가 0이어야 한다."""
        body_zero = {
            "chest_cm": 0.0,
            "shoulder_cm": 0.0,
            "waist_cm": 0.0,
            "sleeve_cm": 0.0,
        }
        result = FitEngine.compute(body_zero, SIZE_M, COTTON_WOVEN)

        assert result.confidence == 0.0, f"신뢰도: 예상 0.0, 실제 {result.confidence}"

    def test_의류_측정값_0이면_신뢰도_저하(self) -> None:
        """의류 치수가 0인 부위가 있으면 신뢰도가 저하되어야 한다."""
        garment_with_zero = {
            "chest_cm": 98.0,
            "shoulder_cm": 0.0,  # 유효하지 않은 측정값
            "waist_cm": 85.0,
            "sleeve_cm": 59.0,
        }
        result = FitEngine.compute(BODY_STANDARD, garment_with_zero, COTTON_WOVEN)

        assert result.confidence == 0.75, f"신뢰도: 예상 0.75, 실제 {result.confidence}"

    def test_재질_파라미터_누락시_기본값_0(self) -> None:
        """재질 파라미터가 없으면 신축성 0으로 계산되어야 한다."""
        result_empty = FitEngine.compute(
            BODY_STANDARD,
            SIZE_M,
            {},  # 빈 재질
        )
        result_zero_stretch = FitEngine.compute(
            BODY_STANDARD,
            SIZE_M,
            {"stretch_warp": 0.0, "stretch_weft": 0.0},
        )

        assert result_empty.fit_scores == result_zero_stretch.fit_scores, (
            "빈 재질과 신축성 0 재질의 결과가 동일해야 함"
        )


# ===========================================================================
# FitResult 구조 검증 테스트
# ===========================================================================


class TestFitResult구조:
    """FitResult 반환 구조의 일관성을 검증한다."""

    def test_핏_점수_키가_모든_부위를_포함해야_한다(self) -> None:
        """fit_scores에 chest, shoulder, waist, sleeve 키가 모두 있어야 한다."""
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)

        for region in REGIONS:
            assert region in result.fit_scores, f"fit_scores에 {region} 키가 없음"
            assert region in result.fit_classes, f"fit_classes에 {region} 키가 없음"

    def test_신뢰도_범위_0_1(self) -> None:
        """신뢰도는 0.0~1.0 범위여야 한다."""
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        assert 0.0 <= result.confidence <= 1.0

    def test_유효한_입력이면_신뢰도_1(self) -> None:
        """모든 측정값이 양수이면 신뢰도가 1.0이어야 한다."""
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        assert result.confidence == 1.0, f"신뢰도: 예상 1.0, 실제 {result.confidence}"

    def test_단일_사이즈_계산시_추천_비어있음(self) -> None:
        """compute()는 추천 사이즈를 반환하지 않아야 한다."""
        result = FitEngine.compute(BODY_STANDARD, SIZE_M, COTTON_WOVEN)
        assert result.recommendation == "", (
            f"단일 사이즈 추천: 예상 빈 문자열, 실제 '{result.recommendation}'"
        )


# ===========================================================================
# 분류 경계 테스트
# ===========================================================================


class TestFitEngine분류경계:
    """핏 클래스 경계값 분류가 올바른지 검증한다."""

    @pytest.mark.parametrize(
        ("score", "expected_class"),
        [
            (0.0, "tight"),
            (0.10, "tight"),
            (0.24, "tight"),
            (0.25, "slim"),
            (0.39, "slim"),
            (0.40, "regular"),
            (0.50, "regular"),
            (0.59, "regular"),
            (0.60, "relaxed"),
            (0.74, "relaxed"),
            (0.75, "oversized"),
            (0.90, "oversized"),
            (1.0, "oversized"),
        ],
    )
    def test_점수별_핏클래스_분류(self, score: float, expected_class: str) -> None:
        """핏 점수에 따른 핏 클래스 분류가 올바른지 검증한다."""
        result = FitEngine._classify(score)
        assert result == expected_class, f"점수 {score}: 예상 {expected_class}, 실제 {result}"

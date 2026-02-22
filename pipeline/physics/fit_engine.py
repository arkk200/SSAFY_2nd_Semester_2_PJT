"""핏 계산 엔진 모듈.

신체 치수와 의류 사이즈를 비교하여 부위별/종합 적합도를 산출한다.
Fit Engine은 파이프라인의 핵심 알고리즘으로, 실시간 핏 분석에 사용된다.

알고리즘:
1. ease_r = garment_r - body_r - expected_ease_r  (기대 여유량 보정 여유량, cm)
2. effective_ease_r = ease_r + α × stretch_r × garment_r - β × motion  (유효 여유량)
3. fit_score_r = sigmoid(k_r × effective_ease_r)  (0~1 핏 점수)
4. overall = Σ(w_r × fit_score_r)  (가중 평균)
5. recommendation = argmin_size(|overall - 0.5|)  (최적 사이즈)

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
"""

from __future__ import annotations

import math

from core.types import FitClass, FitResult

# ---------------------------------------------------------------------------
# 상수 정의
# ---------------------------------------------------------------------------

# 부위별 가중치 (합계 = 1.0)
WEIGHTS: dict[str, float] = {
    "chest": 0.35,
    "shoulder": 0.25,
    "waist": 0.25,
    "sleeve": 0.15,
}

# 핏 클래스 경계 (점수 상한)
# score < threshold → 해당 핏 클래스
THRESHOLDS: list[tuple[float, FitClass]] = [
    (0.25, FitClass.TIGHT),
    (0.40, FitClass.SLIM),
    (0.60, FitClass.REGULAR),
    (0.75, FitClass.RELAXED),
]
# 0.75 이상 → OVERSIZED

# 부위별 시그모이드 기울기 (민감도)
# 어깨/소매는 절대 범위가 좁아 더 높은 민감도 적용
SLOPE: dict[str, float] = {
    "chest": 0.20,
    "shoulder": 0.30,
    "waist": 0.22,
    "sleeve": 0.22,
}

# 기대 여유량 (cm)
# 의류가 신체보다 이 정도 커야 '딱 맞는(regular)' 상태로 판정
# 가슴/허리는 둘레 측정이므로 여유가 더 필요하고,
# 어깨/소매는 직선 측정이므로 여유가 적게 필요
EXPECTED_EASE: dict[str, float] = {
    "chest": 4.0,
    "shoulder": 1.5,
    "waist": 4.0,
    "sleeve": 1.5,
}

# 재질 신축성 스케일링 계수
# 재질의 평균 신축률에 의류 치수를 곱하여 유효 여유량에 보정
ALPHA: float = 0.01

# 동작 진폭 페널티 계수 (cm)
# 동작이 클수록 의류가 더 타이트하게 느껴지는 효과를 모델링
BETA: float = 5.0

# 측정 부위 키 목록
REGIONS: tuple[str, ...] = ("chest", "shoulder", "waist", "sleeve")


class FitEngine:
    """핏 계산 엔진.

    신체 치수와 의류 사이즈를 비교하여 적합도를 산출한다.
    단일 사이즈 분석과 다중 사이즈 추천을 지원한다.

    사용 예시::

        result = FitEngine.compute(
            body={"chest_cm": 95, "shoulder_cm": 43, "waist_cm": 82, "sleeve_cm": 58},
            garment={"chest_cm": 98, "shoulder_cm": 44, "waist_cm": 85, "sleeve_cm": 59},
            material={"stretch_warp": 0.03, "stretch_weft": 0.04, ...},
        )
        print(result.overall_class)  # "regular"
    """

    @staticmethod
    def compute(
        body: dict[str, float],
        garment: dict[str, float],
        material: dict[str, float],
        motion: float = 0.0,
    ) -> FitResult:
        """단일 사이즈 핏을 계산한다.

        Args:
            body: 신체 치수 {chest_cm, shoulder_cm, waist_cm, sleeve_cm}
            garment: 의류 치수 {chest_cm, shoulder_cm, waist_cm, sleeve_cm}
            material: 재질 파라미터 {stretch_warp, stretch_weft, ...}
            motion: 동작 진폭 (0.0=정지 ~ 1.0=최대, 범위 초과 시 클램핑)

        Returns:
            FitResult: 부위별/종합 핏 점수, 핏 클래스, 신뢰도
        """
        # 재질 평균 신축성 (경사/위사 방향의 평균)
        avg_stretch = (material.get("stretch_warp", 0.0) + material.get("stretch_weft", 0.0)) / 2

        fit_scores: dict[str, float] = {}
        fit_classes: dict[str, str] = {}
        confidence_sum = 0.0

        for region in REGIONS:
            body_val = body.get(f"{region}_cm", 0.0)
            garment_val = garment.get(f"{region}_cm", 0.0)

            # 1단계: 기대 여유량 보정 여유량
            # 양수 = 여유 있음, 0 = 딱 맞음, 음수 = 타이트
            ease = garment_val - body_val - EXPECTED_EASE[region]

            # 2단계: 유효 여유량 = 보정 여유량 + 신축 보정 - 동작 페널티
            stretch_bonus = ALPHA * avg_stretch * garment_val
            motion_penalty = BETA * max(0.0, min(1.0, motion))
            effective_ease = ease + stretch_bonus - motion_penalty

            # 3단계: 시그모이드 변환 → 핏 점수 (0~1)
            k = SLOPE[region]
            score = 1.0 / (1.0 + math.exp(-k * effective_ease))

            fit_scores[region] = round(score, 4)
            fit_classes[region] = FitEngine._classify(score)

            # 신뢰도: 측정값이 양수(합리적 범위)이면 유효
            if body_val > 0 and garment_val > 0:
                confidence_sum += 1.0

        # 4단계: 가중 평균으로 종합 핏 점수 산출
        overall = sum(fit_scores[r] * WEIGHTS[r] for r in REGIONS)
        overall = round(overall, 4)

        # 5단계: 신뢰도 (유효한 측정 부위 비율)
        confidence = confidence_sum / len(REGIONS)

        return FitResult(
            fit_scores=fit_scores,
            fit_classes=fit_classes,
            overall_class=FitEngine._classify(overall),
            confidence=round(confidence, 2),
            recommendation="",  # 단일 사이즈에서는 추천 없음
        )

    @staticmethod
    def recommend(
        body: dict[str, float],
        garment_sizes: dict[str, dict[str, float]],
        material: dict[str, float],
        motion: float = 0.0,
    ) -> FitResult:
        """최적 사이즈를 추천한다.

        모든 사이즈에 대해 핏을 계산하고,
        종합 점수가 0.5(regular 중심)에 가장 가까운 사이즈를 추천한다.

        Args:
            body: 신체 치수
            garment_sizes: 사이즈별 의류 치수 {"S": {...}, "M": {...}, ...}
            material: 재질 파라미터
            motion: 동작 진폭

        Returns:
            FitResult: 추천 사이즈가 포함된 핏 결과 (추천 사이즈 기준)
        """
        best_result: FitResult | None = None
        best_size = ""
        best_diff = float("inf")

        for size_label, garment in garment_sizes.items():
            result = FitEngine.compute(body, garment, material, motion)

            # 종합 점수 재계산 (FitResult의 overall_class가 아닌 원시 점수 사용)
            overall = sum(result.fit_scores[r] * WEIGHTS[r] for r in REGIONS)
            diff = abs(overall - 0.5)

            if diff < best_diff:
                best_diff = diff
                best_size = size_label
                best_result = result

        # 빈 garment_sizes → 추천 불가 상태 반환
        if best_result is None:
            return FitResult(recommendation="")

        return FitResult(
            fit_scores=best_result.fit_scores,
            fit_classes=best_result.fit_classes,
            overall_class=best_result.overall_class,
            confidence=best_result.confidence,
            recommendation=best_size,
        )

    @staticmethod
    def _classify(score: float) -> str:
        """핏 점수를 클래스로 분류한다.

        Args:
            score: 핏 점수 (0.0~1.0)

        Returns:
            핏 클래스 문자열 ("tight", "slim", "regular", "relaxed", "oversized")
        """
        for threshold, fit_class in THRESHOLDS:
            if score < threshold:
                return fit_class.value
        return FitClass.OVERSIZED.value

"""핏 오버레이 Python-QML 바인딩 모델.

FitResult 데이터를 QML 오버레이에 전달하기 위한 브릿지 모델.
PySide6 미설치 환경에서도 동작하도록 스텁을 제공한다.

핏 클래스별 색상 매핑:
    tight    → #FF4444 (빨강)
    slim     → #FF8800 (주황)
    regular  → #44CC44 (초록)
    relaxed  → #4488FF (파랑)
    oversized → #8844FF (보라)

사용법:
    model = FitOverlayModel()
    model.update_fit(fit_result)
    # QML에서 model 속성 바인딩
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.types import FitResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# 핏 클래스 → 색상 매핑
# ---------------------------------------------------------------------------

FIT_CLASS_COLORS: dict[str, str] = {
    "tight": "#FF4444",
    "slim": "#FF8800",
    "regular": "#44CC44",
    "relaxed": "#4488FF",
    "oversized": "#8844FF",
}

# 핏 클래스 → 한국어 라벨
FIT_CLASS_LABELS: dict[str, str] = {
    "tight": "타이트",
    "slim": "슬림",
    "regular": "정사이즈",
    "relaxed": "여유",
    "oversized": "오버사이즈",
}

# 부위 → 한국어 라벨
REGION_LABELS: dict[str, str] = {
    "chest": "가슴",
    "shoulder": "어깨",
    "waist": "허리",
    "sleeve": "소매",
}

# 기본 색상 (알 수 없는 핏 클래스)
DEFAULT_COLOR = "#888888"
DEFAULT_LABEL = "측정 중"


# ---------------------------------------------------------------------------
# 부위별 핏 정보
# ---------------------------------------------------------------------------


@dataclass
class RegionFitInfo:
    """단일 부위의 핏 정보."""

    region: str  # 영어 키 (chest, shoulder, ...)
    region_label: str  # 한국어 라벨
    fit_class: str  # tight, slim, ...
    fit_class_label: str  # 한국어 라벨
    score: float  # 0.0~1.0
    color: str  # hex 색상


# ---------------------------------------------------------------------------
# 오버레이 모델
# ---------------------------------------------------------------------------


@dataclass
class FitOverlayData:
    """QML 오버레이에 전달할 전체 핏 데이터."""

    regions: list[RegionFitInfo] = field(default_factory=list)
    overall_class: str = ""
    overall_label: str = ""
    overall_color: str = DEFAULT_COLOR
    recommendation: str = ""
    confidence: float = 0.0
    confidence_percent: int = 0
    visible: bool = False


class FitOverlayModel:
    """FitResult → QML 오버레이 데이터 변환 모델.

    PySide6 환경에서는 QObject로 래핑하여 Signal/Slot 바인딩을 제공한다.
    PySide6 미설치 환경에서는 순수 Python 모델로 동작한다.
    """

    def __init__(self) -> None:
        self._data = FitOverlayData()
        self._update_count = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_fit(self, fit_result: FitResult) -> None:
        """FitResult를 오버레이 데이터로 변환한다.

        Args:
            fit_result: 핏 판정 결과
        """
        regions: list[RegionFitInfo] = []

        for region_key in ["chest", "shoulder", "waist", "sleeve"]:
            fit_class = fit_result.fit_classes.get(region_key, "")
            score = fit_result.fit_scores.get(region_key, 0.0)

            regions.append(
                RegionFitInfo(
                    region=region_key,
                    region_label=REGION_LABELS.get(region_key, region_key),
                    fit_class=fit_class,
                    fit_class_label=FIT_CLASS_LABELS.get(fit_class, DEFAULT_LABEL),
                    score=score,
                    color=FIT_CLASS_COLORS.get(fit_class, DEFAULT_COLOR),
                )
            )

        overall = fit_result.overall_class
        confidence = fit_result.confidence

        self._data = FitOverlayData(
            regions=regions,
            overall_class=overall,
            overall_label=FIT_CLASS_LABELS.get(overall, DEFAULT_LABEL),
            overall_color=FIT_CLASS_COLORS.get(overall, DEFAULT_COLOR),
            recommendation=fit_result.recommendation,
            confidence=confidence,
            confidence_percent=int(round(confidence * 100)),
            visible=True,
        )

        self._update_count += 1
        logger.debug(
            "오버레이 갱신 #%d: %s (신뢰도 %d%%)",
            self._update_count,
            overall,
            self._data.confidence_percent,
        )

    def clear(self) -> None:
        """오버레이 데이터를 초기화한다."""
        self._data = FitOverlayData()

    # ------------------------------------------------------------------
    # 속성
    # ------------------------------------------------------------------

    @property
    def data(self) -> FitOverlayData:
        """현재 오버레이 데이터."""
        return self._data

    @property
    def visible(self) -> bool:
        """오버레이 표시 여부."""
        return self._data.visible

    @property
    def regions(self) -> list[RegionFitInfo]:
        """부위별 핏 정보 리스트."""
        return self._data.regions

    @property
    def recommendation(self) -> str:
        """추천 사이즈."""
        return self._data.recommendation

    @property
    def confidence_percent(self) -> int:
        """신뢰도 (0~100%)."""
        return self._data.confidence_percent

    @property
    def overall_class(self) -> str:
        """종합 핏 클래스."""
        return self._data.overall_class

    @property
    def overall_color(self) -> str:
        """종합 핏 색상."""
        return self._data.overall_color

    @property
    def update_count(self) -> int:
        """업데이트 횟수."""
        return self._update_count

    # ------------------------------------------------------------------
    # 유틸리티 (정적)
    # ------------------------------------------------------------------

    @staticmethod
    def get_color(fit_class: str) -> str:
        """핏 클래스에 해당하는 색상을 반환한다."""
        return FIT_CLASS_COLORS.get(fit_class, DEFAULT_COLOR)

    @staticmethod
    def get_label(fit_class: str) -> str:
        """핏 클래스에 해당하는 한국어 라벨을 반환한다."""
        return FIT_CLASS_LABELS.get(fit_class, DEFAULT_LABEL)

    def to_qml_dict(self) -> dict:
        """QML에 전달 가능한 딕셔너리로 변환한다."""
        return {
            "visible": self._data.visible,
            "overallClass": self._data.overall_class,
            "overallLabel": self._data.overall_label,
            "overallColor": self._data.overall_color,
            "recommendation": self._data.recommendation,
            "confidencePercent": self._data.confidence_percent,
            "regions": [
                {
                    "region": r.region,
                    "regionLabel": r.region_label,
                    "fitClass": r.fit_class,
                    "fitClassLabel": r.fit_class_label,
                    "score": r.score,
                    "color": r.color,
                }
                for r in self._data.regions
            ],
        }

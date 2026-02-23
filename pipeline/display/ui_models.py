"""QML UI 컴포넌트 Python 바인딩 모델.

SizeSelector, GarmentInfo, StatusBar QML 컴포넌트에
데이터를 전달하고 이벤트를 수신하기 위한 브릿지 모델.

PySide6 미설치 환경에서도 동작하도록 순수 Python 모델로 구현한다.
PySide6 환경에서는 QObject로 래핑하여 Signal/Slot 바인딩을 제공한다.

사용법:
    size_model = SizeSelectorModel()
    size_model.on_size_changed = lambda size: print(f"선택: {size}")
    size_model.select_size("L")

    garment_model = GarmentInfoModel()
    garment_model.update(sku="TSHIRT-001", brand="Cotton Basic")

    status_model = StatusBarModel()
    status_model.update(fps=24.0, qos_level=QoSLevel.HIGH)
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from core.types import QoSLevel

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# QoS 레벨 한국어 라벨
# ---------------------------------------------------------------------------

QOS_LEVEL_LABELS: dict[QoSLevel, str] = {
    QoSLevel.ULTRA: "최고",
    QoSLevel.HIGH: "높음",
    QoSLevel.MEDIUM: "보통",
    QoSLevel.LOW: "낮음",
    QoSLevel.MINIMAL: "최소",
}

# 기본 사이즈 목록
DEFAULT_SIZES: list[str] = ["S", "M", "L", "XL"]


# ---------------------------------------------------------------------------
# SizeSelectorModel
# ---------------------------------------------------------------------------


class SizeSelectorModel:
    """사이즈 선택 바 Python 모델.

    QML SizeSelector 컴포넌트에 사이즈 목록을 전달하고,
    사용자 선택 이벤트를 Python 콜백으로 수신한다.
    """

    def __init__(
        self,
        sizes: list[str] | None = None,
        initial_size: str = "M",
    ) -> None:
        """SizeSelectorModel을 초기화한다.

        Args:
            sizes: 사이즈 목록 (기본: S, M, L, XL)
            initial_size: 초기 선택 사이즈
        """
        self._sizes = sizes or list(DEFAULT_SIZES)
        self._selected = initial_size
        self._on_size_changed: Callable[[str], None] | None = None

    def select_size(self, size: str) -> None:
        """사이즈를 선택한다.

        Args:
            size: 선택할 사이즈 라벨 (예: "M", "L")
        """
        if size not in self._sizes:
            logger.warning("유효하지 않은 사이즈: %s (가능: %s)", size, self._sizes)
            return

        old = self._selected
        self._selected = size

        if old != size and self._on_size_changed is not None:
            self._on_size_changed(size)
            logger.debug("사이즈 변경: %s → %s", old, size)

    @property
    def selected_size(self) -> str:
        """현재 선택된 사이즈."""
        return self._selected

    @property
    def sizes(self) -> list[str]:
        """사이즈 목록."""
        return list(self._sizes)

    @property
    def on_size_changed(self) -> Callable[[str], None] | None:
        """사이즈 변경 콜백."""
        return self._on_size_changed

    @on_size_changed.setter
    def on_size_changed(self, callback: Callable[[str], None] | None) -> None:
        self._on_size_changed = callback

    def to_qml_dict(self) -> dict:
        """QML에 전달 가능한 딕셔너리로 변환한다."""
        return {
            "sizes": self._sizes,
            "selectedSize": self._selected,
        }


# ---------------------------------------------------------------------------
# GarmentInfoModel
# ---------------------------------------------------------------------------


class GarmentInfoModel:
    """의류 정보 카드 Python 모델.

    QML GarmentInfo 컴포넌트에 SKU, 브랜드, 신뢰도 등을 전달한다.
    """

    def __init__(self) -> None:
        self._sku: str = ""
        self._brand: str = ""
        self._category: str = ""
        self._confidence: float = 0.0
        self._visible: bool = False

    def update(
        self,
        sku: str = "",
        brand: str = "",
        category: str = "",
        confidence: float = 0.0,
    ) -> None:
        """의류 정보를 업데이트한다.

        Args:
            sku: 의류 SKU 코드
            brand: 브랜드명
            category: 카테고리 (예: "티셔츠", "셔츠")
            confidence: 핏 판정 신뢰도 (0.0~1.0)
        """
        self._sku = sku
        self._brand = brand
        self._category = category
        self._confidence = confidence
        self._visible = bool(sku)

    def clear(self) -> None:
        """의류 정보를 초기화한다."""
        self._sku = ""
        self._brand = ""
        self._category = ""
        self._confidence = 0.0
        self._visible = False

    @property
    def sku(self) -> str:
        """의류 SKU 코드."""
        return self._sku

    @property
    def brand(self) -> str:
        """브랜드명."""
        return self._brand

    @property
    def category(self) -> str:
        """카테고리."""
        return self._category

    @property
    def confidence_percent(self) -> int:
        """신뢰도 (0~100%)."""
        return int(round(self._confidence * 100))

    @property
    def visible(self) -> bool:
        """표시 여부."""
        return self._visible

    def to_qml_dict(self) -> dict:
        """QML에 전달 가능한 딕셔너리로 변환한다."""
        return {
            "visible": self._visible,
            "sku": self._sku,
            "brand": self._brand,
            "category": self._category,
            "confidencePercent": self.confidence_percent,
        }


# ---------------------------------------------------------------------------
# StatusBarModel
# ---------------------------------------------------------------------------


class StatusBarModel:
    """상태바 Python 모델.

    QML StatusBar 컴포넌트에 FPS, QoS 레벨 등을 전달한다.
    """

    def __init__(self) -> None:
        self._fps: float = 0.0
        self._qos_level: QoSLevel = QoSLevel.HIGH
        self._pipeline_active: bool = False

    def update(
        self,
        fps: float = 0.0,
        qos_level: QoSLevel = QoSLevel.HIGH,
        pipeline_active: bool = True,
    ) -> None:
        """상태바 데이터를 업데이트한다.

        Args:
            fps: 현재 FPS
            qos_level: 현재 QoS 레벨
            pipeline_active: 파이프라인 활성 여부
        """
        self._fps = fps
        self._qos_level = qos_level
        self._pipeline_active = pipeline_active

    @property
    def fps(self) -> float:
        """현재 FPS."""
        return self._fps

    @property
    def fps_display(self) -> str:
        """표시용 FPS 문자열."""
        return f"{self._fps:.0f}fps"

    @property
    def qos_level(self) -> QoSLevel:
        """현재 QoS 레벨."""
        return self._qos_level

    @property
    def qos_label(self) -> str:
        """QoS 레벨 한국어 라벨."""
        return QOS_LEVEL_LABELS.get(self._qos_level, "알 수 없음")

    @property
    def pipeline_active(self) -> bool:
        """파이프라인 활성 여부."""
        return self._pipeline_active

    @staticmethod
    def get_qos_label(level: QoSLevel) -> str:
        """QoS 레벨의 한국어 라벨을 반환한다."""
        return QOS_LEVEL_LABELS.get(level, "알 수 없음")

    def to_qml_dict(self) -> dict:
        """QML에 전달 가능한 딕셔너리로 변환한다."""
        return {
            "fps": self._fps,
            "fpsDisplay": self.fps_display,
            "qosLevel": self._qos_level.value,
            "qosLabel": self.qos_label,
            "pipelineActive": self._pipeline_active,
        }

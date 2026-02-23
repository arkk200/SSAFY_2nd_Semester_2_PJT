"""QML UI 컴포넌트 Python 모델 테스트.

SizeSelector, GarmentInfo, StatusBar 모델의 로직을 검증한다.
"""

from __future__ import annotations

from core.types import QoSLevel
from display.ui_models import (
    DEFAULT_SIZES,
    QOS_LEVEL_LABELS,
    GarmentInfoModel,
    SizeSelectorModel,
    StatusBarModel,
)

# ---------------------------------------------------------------------------
# BDD: SizeSelectorModel
# ---------------------------------------------------------------------------


class TestSizeSelector초기상태:
    """SizeSelectorModel 초기 상태를 검증한다."""

    def test_기본_사이즈_목록(self) -> None:
        """기본 사이즈 목록은 S, M, L, XL이어야 한다."""
        model = SizeSelectorModel()
        assert model.sizes == ["S", "M", "L", "XL"]

    def test_기본_선택_M(self) -> None:
        """기본 선택 사이즈는 M이어야 한다."""
        model = SizeSelectorModel()
        assert model.selected_size == "M"

    def test_커스텀_사이즈_목록(self) -> None:
        """커스텀 사이즈 목록이 설정되어야 한다."""
        model = SizeSelectorModel(sizes=["XS", "S", "M", "L"])
        assert model.sizes == ["XS", "S", "M", "L"]

    def test_커스텀_초기_사이즈(self) -> None:
        """커스텀 초기 사이즈가 설정되어야 한다."""
        model = SizeSelectorModel(initial_size="L")
        assert model.selected_size == "L"

    def test_DEFAULT_SIZES_상수(self) -> None:
        """DEFAULT_SIZES가 4개 정의되어야 한다."""
        assert len(DEFAULT_SIZES) == 4


class TestSizeSelector선택:
    """SizeSelectorModel 사이즈 선택 로직을 검증한다."""

    def test_사이즈_선택(self) -> None:
        """유효한 사이즈를 선택하면 변경되어야 한다."""
        model = SizeSelectorModel()
        model.select_size("L")
        assert model.selected_size == "L"

    def test_무효_사이즈_무시(self) -> None:
        """유효하지 않은 사이즈는 무시되어야 한다."""
        model = SizeSelectorModel()
        model.select_size("XXL")
        assert model.selected_size == "M"  # 변경되지 않음

    def test_콜백_호출(self) -> None:
        """사이즈 변경 시 콜백이 호출되어야 한다."""
        model = SizeSelectorModel()
        called_with: list[str] = []
        model.on_size_changed = lambda size: called_with.append(size)

        model.select_size("L")

        assert called_with == ["L"]

    def test_동일_사이즈_선택_시_콜백_미호출(self) -> None:
        """동일 사이즈 재선택 시 콜백이 호출되지 않아야 한다."""
        model = SizeSelectorModel(initial_size="M")
        called_with: list[str] = []
        model.on_size_changed = lambda size: called_with.append(size)

        model.select_size("M")

        assert called_with == []

    def test_콜백_미등록_시_안전(self) -> None:
        """콜백 미등록 상태에서도 선택이 안전해야 한다."""
        model = SizeSelectorModel()
        model.select_size("L")  # 예외 없이 동작
        assert model.selected_size == "L"

    def test_연속_선택(self) -> None:
        """연속 사이즈 변경이 올바르게 추적되어야 한다."""
        model = SizeSelectorModel()
        called_with: list[str] = []
        model.on_size_changed = lambda size: called_with.append(size)

        model.select_size("S")
        model.select_size("XL")
        model.select_size("M")

        assert called_with == ["S", "XL", "M"]
        assert model.selected_size == "M"


class TestSizeSelectorQML:
    """SizeSelectorModel QML 변환을 검증한다."""

    def test_qml_dict_키(self) -> None:
        """QML 딕셔너리에 sizes와 selectedSize가 있어야 한다."""
        model = SizeSelectorModel()
        d = model.to_qml_dict()
        assert "sizes" in d
        assert "selectedSize" in d

    def test_qml_dict_값(self) -> None:
        """QML 딕셔너리 값이 올바라야 한다."""
        model = SizeSelectorModel()
        model.select_size("L")
        d = model.to_qml_dict()
        assert d["selectedSize"] == "L"


# ---------------------------------------------------------------------------
# BDD: GarmentInfoModel
# ---------------------------------------------------------------------------


class TestGarmentInfo초기상태:
    """GarmentInfoModel 초기 상태를 검증한다."""

    def test_초기_visible_False(self) -> None:
        """초기 상태에서 visible은 False이어야 한다."""
        model = GarmentInfoModel()
        assert model.visible is False

    def test_초기_sku_빈문자열(self) -> None:
        """초기 SKU는 빈 문자열이어야 한다."""
        model = GarmentInfoModel()
        assert model.sku == ""

    def test_초기_신뢰도_0(self) -> None:
        """초기 신뢰도는 0%이어야 한다."""
        model = GarmentInfoModel()
        assert model.confidence_percent == 0


class TestGarmentInfo업데이트:
    """GarmentInfoModel 업데이트 로직을 검증한다."""

    def test_업데이트_후_visible_True(self) -> None:
        """SKU가 있으면 visible이 True이어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="TSHIRT-001")
        assert model.visible is True

    def test_SKU_업데이트(self) -> None:
        """SKU가 올바르게 업데이트되어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="TSHIRT-001", brand="Cotton Basic")
        assert model.sku == "TSHIRT-001"
        assert model.brand == "Cotton Basic"

    def test_신뢰도_퍼센트(self) -> None:
        """신뢰도가 퍼센트로 변환되어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="X", confidence=0.88)
        assert model.confidence_percent == 88

    def test_카테고리_업데이트(self) -> None:
        """카테고리가 올바르게 업데이트되어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="X", category="티셔츠")
        assert model.category == "티셔츠"

    def test_clear_초기화(self) -> None:
        """clear() 후 모든 필드가 초기화되어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="X", brand="Y", confidence=0.9)
        model.clear()
        assert model.visible is False
        assert model.sku == ""
        assert model.confidence_percent == 0


class TestGarmentInfoQML:
    """GarmentInfoModel QML 변환을 검증한다."""

    def test_qml_dict_키(self) -> None:
        """QML 딕셔너리에 필수 키가 있어야 한다."""
        model = GarmentInfoModel()
        model.update(sku="TEST")
        d = model.to_qml_dict()
        assert "visible" in d
        assert "sku" in d
        assert "brand" in d
        assert "confidencePercent" in d


# ---------------------------------------------------------------------------
# BDD: StatusBarModel
# ---------------------------------------------------------------------------


class TestStatusBar초기상태:
    """StatusBarModel 초기 상태를 검증한다."""

    def test_초기_fps_0(self) -> None:
        """초기 FPS는 0이어야 한다."""
        model = StatusBarModel()
        assert model.fps == 0.0

    def test_초기_qos_HIGH(self) -> None:
        """초기 QoS 레벨은 HIGH이어야 한다."""
        model = StatusBarModel()
        assert model.qos_level == QoSLevel.HIGH

    def test_초기_pipeline_비활성(self) -> None:
        """초기 파이프라인 상태는 비활성이어야 한다."""
        model = StatusBarModel()
        assert model.pipeline_active is False


class TestStatusBar업데이트:
    """StatusBarModel 업데이트 로직을 검증한다."""

    def test_FPS_업데이트(self) -> None:
        """FPS가 올바르게 업데이트되어야 한다."""
        model = StatusBarModel()
        model.update(fps=24.5)
        assert model.fps == 24.5

    def test_FPS_표시_형식(self) -> None:
        """FPS 표시 형식이 '{n}fps'이어야 한다."""
        model = StatusBarModel()
        model.update(fps=24.7)
        assert model.fps_display == "25fps"

    def test_QoS_레벨_업데이트(self) -> None:
        """QoS 레벨이 올바르게 업데이트되어야 한다."""
        model = StatusBarModel()
        model.update(qos_level=QoSLevel.MEDIUM)
        assert model.qos_level == QoSLevel.MEDIUM

    def test_QoS_한국어_라벨(self) -> None:
        """QoS 레벨의 한국어 라벨이 올바라야 한다."""
        model = StatusBarModel()
        model.update(qos_level=QoSLevel.HIGH)
        assert model.qos_label == "높음"

    def test_파이프라인_활성_상태(self) -> None:
        """파이프라인 활성 상태가 업데이트되어야 한다."""
        model = StatusBarModel()
        model.update(pipeline_active=True)
        assert model.pipeline_active is True


class TestStatusBarQoS라벨:
    """QoS 레벨별 한국어 라벨을 검증한다."""

    def test_ULTRA_최고(self) -> None:
        """ULTRA의 한국어 라벨은 '최고'이어야 한다."""
        assert StatusBarModel.get_qos_label(QoSLevel.ULTRA) == "최고"

    def test_HIGH_높음(self) -> None:
        """HIGH의 한국어 라벨은 '높음'이어야 한다."""
        assert StatusBarModel.get_qos_label(QoSLevel.HIGH) == "높음"

    def test_MEDIUM_보통(self) -> None:
        """MEDIUM의 한국어 라벨은 '보통'이어야 한다."""
        assert StatusBarModel.get_qos_label(QoSLevel.MEDIUM) == "보통"

    def test_LOW_낮음(self) -> None:
        """LOW의 한국어 라벨은 '낮음'이어야 한다."""
        assert StatusBarModel.get_qos_label(QoSLevel.LOW) == "낮음"

    def test_MINIMAL_최소(self) -> None:
        """MINIMAL의 한국어 라벨은 '최소'이어야 한다."""
        assert StatusBarModel.get_qos_label(QoSLevel.MINIMAL) == "최소"

    def test_5개_라벨_모두_정의(self) -> None:
        """5개 QoS 라벨이 모두 정의되어야 한다."""
        assert len(QOS_LEVEL_LABELS) == 5


class TestStatusBarQML:
    """StatusBarModel QML 변환을 검증한다."""

    def test_qml_dict_키(self) -> None:
        """QML 딕셔너리에 필수 키가 있어야 한다."""
        model = StatusBarModel()
        model.update(fps=30.0, qos_level=QoSLevel.ULTRA)
        d = model.to_qml_dict()
        assert "fps" in d
        assert "fpsDisplay" in d
        assert "qosLevel" in d
        assert "qosLabel" in d
        assert "pipelineActive" in d

    def test_qml_dict_값(self) -> None:
        """QML 딕셔너리 값이 올바라야 한다."""
        model = StatusBarModel()
        model.update(fps=24.0, qos_level=QoSLevel.HIGH, pipeline_active=True)
        d = model.to_qml_dict()
        assert d["fps"] == 24.0
        assert d["qosLabel"] == "높음"
        assert d["pipelineActive"] is True

"""재질 프리셋 정의 및 로더 모듈.

data/material_presets/presets.json에 정의된 재질 프리셋을 로드하여
XPBD 물리 시뮬레이션에 필요한 파라미터를 제공한다.

각 재질 프리셋은 다음 파라미터를 포함한다:
- stretch_warp / stretch_weft: 경사/위사 방향 신축률 (0.0~1.0)
- bending_stiffness: 굽힘 강성 계수
- shear_coeff: 전단 강성 계수
- areal_density: 면적 밀도 (g/m^2)

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# 프리셋 JSON 기본 경로
# ---------------------------------------------------------------------------
_DEFAULT_PRESETS_PATH = (
    Path(__file__).resolve().parent.parent.parent / "data" / "material_presets" / "presets.json"
)


@dataclass(frozen=True, slots=True)
class MaterialPreset:
    """재질 프리셋 데이터 클래스.

    의류 재질의 물리적 특성을 정의한다.
    XPBD 솔버에서 제약 강성 및 입자 질량 계산에 사용된다.

    Attributes:
        name: 재질 이름 (예: "cotton_woven", "knit")
        description: 재질 설명
        stretch_warp: 경사 방향 신축률 (0.0~1.0, 클수록 잘 늘어남)
        stretch_weft: 위사 방향 신축률 (0.0~1.0, 클수록 잘 늘어남)
        bending_stiffness: 굽힘 강성 계수 (클수록 잘 안 굽힘)
        shear_coeff: 전단 강성 계수 (클수록 변형에 저항)
        areal_density: 면적 밀도 (g/m^2)
    """

    name: str
    description: str
    stretch_warp: float
    stretch_weft: float
    bending_stiffness: float
    shear_coeff: float
    areal_density: float

    # XPBD 매핑 상수
    # 신축률 → 거리 제약 컴플라이언스 스케일 (높은 stretch → 높은 compliance → 약한 제약)
    # 물리적으로 compliance = alpha * dt^2 형태로 사용되므로,
    # 서브스텝 dt에 대해 적절한 범위(1e-6 ~ 1e-3)를 생성하도록 스케일 조정
    _STRETCH_TO_COMPLIANCE_SCALE: ClassVar[float] = 0.001
    # 면적 밀도 기준값 (g/m^2) - 이 값에서 입자 질량 = 1.0
    _REFERENCE_DENSITY: ClassVar[float] = 200.0

    @property
    def avg_stretch(self) -> float:
        """경사/위사 평균 신축률을 반환한다."""
        return (self.stretch_warp + self.stretch_weft) / 2.0

    @property
    def distance_compliance(self) -> float:
        """거리 제약 컴플라이언스를 계산한다.

        높은 신축성 → 높은 컴플라이언스 → 약한 제약 (더 늘어남)
        낮은 신축성 → 낮은 컴플라이언스 → 강한 제약 (덜 늘어남)

        Returns:
            거리 제약 컴플라이언스 (0에 가까울수록 강한 제약)
        """
        return self.avg_stretch * self._STRETCH_TO_COMPLIANCE_SCALE

    @property
    def bending_compliance(self) -> float:
        """굽힘 제약 컴플라이언스를 계산한다.

        높은 bending_stiffness → 낮은 컴플라이언스 → 강한 굽힘 저항
        낮은 bending_stiffness → 높은 컴플라이언스 → 약한 굽힘 저항

        Returns:
            굽힘 제약 컴플라이언스
        """
        # bending_stiffness가 강성이므로, 역수 관계로 컴플라이언스 계산
        # 스케일: 일반적인 bending_stiffness 범위(0.005~0.02)에서
        # 컴플라이언스가 0.005~0.02 범위를 생성하도록 조정
        if self.bending_stiffness < 1e-8:
            return 1.0  # 강성이 거의 0이면 매우 유연 (높은 컴플라이언스)
        return 0.001 / self.bending_stiffness

    @property
    def shear_compliance(self) -> float:
        """전단 제약 컴플라이언스를 계산한다.

        높은 shear_coeff → 낮은 컴플라이언스 → 강한 전단 저항
        낮은 shear_coeff → 높은 컴플라이언스 → 약한 전단 저항

        Returns:
            전단 제약 컴플라이언스
        """
        if self.shear_coeff < 1e-8:
            return 1.0
        return 0.001 / self.shear_coeff

    @property
    def particle_mass_scale(self) -> float:
        """입자 질량 스케일을 계산한다.

        면적 밀도에 비례하여 입자 질량을 결정한다.
        기준 밀도(200 g/m^2)에서 스케일 = 1.0.

        Returns:
            입자 질량 스케일 팩터
        """
        return self.areal_density / self._REFERENCE_DENSITY


def load_presets(path: Path | None = None) -> dict[str, MaterialPreset]:
    """프리셋 JSON 파일에서 재질 프리셋을 로드한다.

    Args:
        path: 프리셋 JSON 파일 경로 (None이면 기본 경로 사용)

    Returns:
        재질 이름을 키로 하는 MaterialPreset 딕셔너리

    Raises:
        FileNotFoundError: 프리셋 파일이 존재하지 않을 때
        ValueError: JSON 파싱 또는 필수 필드 누락 시
    """
    preset_path = path or _DEFAULT_PRESETS_PATH

    if not preset_path.exists():
        msg = f"재질 프리셋 파일을 찾을 수 없습니다: {preset_path}"
        raise FileNotFoundError(msg)

    with open(preset_path, encoding="utf-8") as f:
        raw = json.load(f)

    presets: dict[str, MaterialPreset] = {}
    required_keys = {
        "stretch_warp",
        "stretch_weft",
        "bending_stiffness",
        "shear_coeff",
        "areal_density",
    }

    for name, data in raw.items():
        missing = required_keys - set(data.keys())
        if missing:
            msg = f"재질 '{name}'에 필수 필드가 누락되었습니다: {missing}"
            raise ValueError(msg)

        presets[name] = MaterialPreset(
            name=name,
            description=data.get("description", ""),
            stretch_warp=float(data["stretch_warp"]),
            stretch_weft=float(data["stretch_weft"]),
            bending_stiffness=float(data["bending_stiffness"]),
            shear_coeff=float(data["shear_coeff"]),
            areal_density=float(data["areal_density"]),
        )

    logger.info("재질 프리셋 로드 완료", count=len(presets), names=list(presets.keys()))
    return presets


def get_preset(name: str, path: Path | None = None) -> MaterialPreset:
    """이름으로 단일 재질 프리셋을 가져온다.

    Args:
        name: 재질 이름 (예: "cotton_woven")
        path: 프리셋 JSON 파일 경로 (None이면 기본 경로 사용)

    Returns:
        해당 재질의 MaterialPreset

    Raises:
        KeyError: 해당 이름의 프리셋이 존재하지 않을 때
    """
    presets = load_presets(path)
    if name not in presets:
        msg = f"재질 프리셋 '{name}'을 찾을 수 없습니다. 사용 가능: {list(presets.keys())}"
        raise KeyError(msg)
    return presets[name]


# ---------------------------------------------------------------------------
# 내장 프리셋 (JSON 파일 없이도 사용 가능한 기본값)
# ---------------------------------------------------------------------------

BUILTIN_PRESETS: dict[str, MaterialPreset] = {
    "knit": MaterialPreset(
        name="knit",
        description="니트 (저지, 리브 등): 높은 신축성, 낮은 굽힘 강성",
        stretch_warp=0.15,
        stretch_weft=0.18,
        bending_stiffness=0.005,
        shear_coeff=0.01,
        areal_density=150.0,
    ),
    "cotton_woven": MaterialPreset(
        name="cotton_woven",
        description="면 직물 (포플린, 트윌 등): 낮은 신축성, 중간 굽힘 강성",
        stretch_warp=0.03,
        stretch_weft=0.04,
        bending_stiffness=0.020,
        shear_coeff=0.025,
        areal_density=180.0,
    ),
    "stretch_blend": MaterialPreset(
        name="stretch_blend",
        description="스트레치 혼방 (폴리/스판덱스 등): 높은 신축성, 낮은 강성",
        stretch_warp=0.25,
        stretch_weft=0.28,
        bending_stiffness=0.008,
        shear_coeff=0.015,
        areal_density=160.0,
    ),
}

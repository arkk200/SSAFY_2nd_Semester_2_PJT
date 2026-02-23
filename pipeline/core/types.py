"""파이프라인 모듈 간 타입 계약 정의.

각 파이프라인 스테이지(캡처→비전→바디→물리→렌더) 간의
입출력 데이터 구조를 정의한다. 모든 모듈은 이 타입 계약을 준수해야 한다.

참조: docs/TECH_STACK_AND_ARCHITECTURE.md §4.3
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, StrEnum


class FitClass(StrEnum):
    """핏 클래스 열거형.

    의류의 착용감을 5단계로 분류한다.
    """

    TIGHT = "tight"
    SLIM = "slim"
    REGULAR = "regular"
    RELAXED = "relaxed"
    OVERSIZED = "oversized"


class QoSLevel(int, Enum):
    """QoS 품질 레벨 열거형.

    FPS 기반 5단계 품질 자동 조절에 사용된다.
    값이 높을수록 품질이 낮고 성능이 우선된다.
    """

    ULTRA = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3
    MINIMAL = 4


@dataclass(frozen=True, slots=True)
class CameraIntrinsics:
    """카메라 내부 파라미터 (핀홀 모델).

    2D 픽셀 좌표를 3D 실세계 좌표로 역투영할 때 사용하는
    카메라 내부 파라미터를 정의한다.

    참고: Intel RealSense D435i 1920x1080 기준 예시 값은
    DepthDeprojector.DEFAULT_INTRINSICS를 참조한다.

    Attributes:
        fx: 초점 거리 x (픽셀 단위)
        fy: 초점 거리 y (픽셀 단위)
        cx: 주점 x (픽셀 단위)
        cy: 주점 y (픽셀 단위)
        width: 이미지 폭 (픽셀)
        height: 이미지 높이 (픽셀)
    """

    fx: float
    fy: float
    cx: float
    cy: float
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class CaptureOutput:
    """캡처 모듈 출력.

    RGB 카메라와 Intel RealSense D435i로부터 획득한 프레임 데이터.
    GPU 텐서를 직접 전달하여 CPU-GPU 간 데이터 복사를 최소화한다.

    Attributes:
        frame_rgb: RGB 프레임 텐서 [H, W, 3], GPU, uint8
        frame_depth: 깊이 프레임 텐서 [H, W, 1], GPU, float32 (미터 단위)
        timestamp_ns: 캡처 시각 (나노초, monotonic clock)
        frame_id: 프레임 순번 (0부터 단조 증가)
    """

    # 타입 힌트만 정의 (torch 의존성은 런타임에만 필요)
    frame_rgb: object  # torch.Tensor [H, W, 3]
    frame_depth: object  # torch.Tensor [H, W, 1]
    timestamp_ns: int
    frame_id: int


@dataclass(frozen=True, slots=True)
class VisionOutput:
    """비전 추정 모듈 출력.

    RTMPose를 통한 2D 관절 추정, 바운딩 박스, 인체 세그멘테이션 결과.

    Attributes:
        keypoints_2d: 2D 관절 좌표 텐서 [K, 3] (x, y, confidence)
        bbox: 바운딩 박스 텐서 [4] (x1, y1, x2, y2)
        segmentation: 인체 세그멘테이션 마스크 [H, W], 이진
        confidence: 전체 추정 신뢰도 (0.0~1.0)
    """

    keypoints_2d: object  # torch.Tensor [K, 3]
    bbox: object  # torch.Tensor [4]
    segmentation: object  # torch.Tensor [H, W]
    confidence: float


@dataclass(frozen=True, slots=True)
class BodyState:
    """신체 상태 데이터.

    비전 모듈과 HMR 2.0 캘리브레이션 결과를 결합한 3D 신체 상태.
    물리 엔진에 바디 파라미터를 전달하는 핵심 데이터 구조이다.

    Attributes:
        joint_positions: 3D 관절 위치 텐서 [17, 3] (미터 단위)
        joint_velocities: 관절 속도 텐서 [17, 3] (m/s)
        measurements: 신체 치수 딕셔너리 {chest_cm, shoulder_cm, waist_cm, sleeve_cm}
        motion_amplitude: 동작 크기 (0.0: 정지 ~ 1.0: 최대)
        person_detected: 인물 검출 여부
        timestamp: 추정 시각 (초 단위, monotonic clock)
    """

    joint_positions: object  # np.ndarray 또는 torch.Tensor [17, 3]
    joint_velocities: object  # np.ndarray 또는 torch.Tensor [17, 3]
    measurements: dict[str, float] = field(default_factory=dict)
    motion_amplitude: float = 0.0
    person_detected: bool = True
    timestamp: float = 0.0


@dataclass(frozen=True, slots=True)
class PhysicsOutput:
    """물리 엔진 출력.

    Warp XPBD 솔버를 통한 의류 시뮬레이션 결과.
    렌더러에 메쉬 데이터를 전달한다.

    Attributes:
        garment_vertices: 의류 메쉬 정점 텐서 [V, 3]
        garment_normals: 정점 법선 벡터 텐서 [V, 3]
        penetration_ratio: 관통 비율 (0.0~1.0, 낮을수록 양호)
    """

    garment_vertices: object  # torch.Tensor [V, 3]
    garment_normals: object  # torch.Tensor [V, 3]
    penetration_ratio: float


@dataclass(frozen=True, slots=True)
class FitResult:
    """핏 계산 결과.

    신체 치수와 의류 사이즈를 비교하여 산출한 적합도 결과.

    Attributes:
        fit_scores: 부위별 핏 점수 {chest: 0.72, shoulder: 0.85, ...}
        fit_classes: 부위별 핏 클래스 {chest: "regular", shoulder: "slim", ...}
        overall_class: 종합 핏 클래스 (예: "regular")
        confidence: 핏 판정 신뢰도 (0.0~1.0)
        recommendation: 추천 사이즈 라벨 (예: "M")
    """

    fit_scores: dict[str, float] = field(default_factory=dict)
    fit_classes: dict[str, str] = field(default_factory=dict)
    overall_class: str = "regular"
    confidence: float = 0.0
    recommendation: str = "M"


@dataclass(frozen=True, slots=True)
class PipelineMetrics:
    """파이프라인 성능 메트릭.

    QoS 컨트롤러와 Prometheus 모니터링에 사용되는 프레임별 성능 지표.

    Attributes:
        frame_id: 프레임 순번
        capture_ms: 캡처 단계 소요 시간 (ms)
        vision_ms: 비전 단계 소요 시간 (ms)
        physics_ms: 물리 단계 소요 시간 (ms)
        render_ms: 렌더링 단계 소요 시간 (ms)
        total_ms: 전체 파이프라인 소요 시간 (ms)
        qos_level: 현재 QoS 레벨
        person_detected: 인물 검출 여부
    """

    frame_id: int
    capture_ms: float = 0.0
    vision_ms: float = 0.0
    physics_ms: float = 0.0
    render_ms: float = 0.0
    total_ms: float = 0.0
    qos_level: QoSLevel = QoSLevel.HIGH
    person_detected: bool = False


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    """파이프라인 설정.

    E2E 프레임 루프 실행에 필요한 설정값을 정의한다.
    각 모듈의 활성화 여부와 모델 경로 등을 포함한다.

    Attributes:
        camera_id: 카메라 장치 ID (기본값: 0)
        det_model_path: RTMDet-nano 모델 파일 경로
        pose_model_path: RTMPose-m 모델 파일 경로
        target_fps: 목표 FPS (기본값: 30.0)
        enable_physics: 물리 시뮬레이션 활성화 여부
        enable_compositor: 합성기 활성화 여부
    """

    camera_id: int = 0
    det_model_path: str = ""
    pose_model_path: str = ""
    target_fps: float = 30.0
    enable_physics: bool = True
    enable_compositor: bool = True


# PipelineMetrics와 동일 — 하위 호환용 별칭
FrameMetrics = PipelineMetrics

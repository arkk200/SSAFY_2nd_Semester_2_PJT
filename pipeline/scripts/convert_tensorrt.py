"""RTMPose ONNX → TensorRT FP16 변환 스크립트.

RTMDet-nano(인물 검출)와 RTMPose-m(포즈 추정) ONNX 모델을
TensorRT FP16 엔진으로 변환한다.

필요 패키지:
    - tensorrt >= 8.6
    - pycuda (선택, 검증용)

사용법:
    cd pipeline && uv run python scripts/convert_tensorrt.py
    cd pipeline && uv run python scripts/convert_tensorrt.py --force

참조:
    - NVIDIA TensorRT 개발자 가이드
    - DATA-006 (ONNX 모델 다운로드)
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("convert_tensorrt")

# TensorRT 조건부 import
try:
    import tensorrt as trt

    _HAS_TENSORRT = True
except ImportError:
    _HAS_TENSORRT = False

# ---------------------------------------------------------------------------
# 변환 대상 정의
# ---------------------------------------------------------------------------

CONVERSIONS: list[dict[str, object]] = [
    {
        "name": "RTMDet-nano (인물 검출)",
        "onnx_file": "rtmdet-nano.onnx",
        "engine_file": "rtmdet-nano-fp16.engine",
        "input_shape": (1, 3, 416, 416),
        "description": "YOLOX-X 인물 검출 엔진 (FP16)",
    },
    {
        "name": "RTMPose-m (포즈 추정)",
        "onnx_file": "rtmpose-m.onnx",
        "engine_file": "rtmpose-m-fp16.engine",
        "input_shape": (1, 3, 256, 192),
        "description": "RTMPose-m body7 포즈 추정 엔진 (FP16)",
    },
]

# 모델 디렉토리
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"

# TensorRT 빌더 설정
MAX_WORKSPACE_SIZE = 1 << 30  # 1 GB
FP16_ENABLED = True


# ---------------------------------------------------------------------------
# 변환 함수
# ---------------------------------------------------------------------------


def convert_onnx_to_engine(
    onnx_path: Path,
    engine_path: Path,
    input_shape: tuple[int, ...],
    fp16: bool = FP16_ENABLED,
) -> bool:
    """ONNX 모델을 TensorRT 엔진으로 변환한다.

    Args:
        onnx_path: 입력 ONNX 파일 경로
        engine_path: 출력 .engine 파일 경로
        input_shape: 입력 텐서 형태 (N, C, H, W)
        fp16: FP16 정밀도 활성화 여부

    Returns:
        성공 여부
    """
    if not _HAS_TENSORRT:
        logger.error("TensorRT 미설치 — 변환 불가 (pip install tensorrt)")
        return False

    if not onnx_path.exists():
        logger.error("ONNX 파일 없음: %s", onnx_path)
        return False

    try:
        start_time = time.monotonic()

        trt_logger = trt.Logger(trt.Logger.WARNING)
        builder = trt.Builder(trt_logger)
        network = builder.create_network(
            1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH)
        )
        parser = trt.OnnxParser(network, trt_logger)

        # ONNX 파싱
        logger.info("ONNX 파싱 시작: %s", onnx_path.name)
        with open(onnx_path, "rb") as f:
            if not parser.parse(f.read()):
                for i in range(parser.num_errors):
                    logger.error("파싱 에러: %s", parser.get_error(i))
                return False

        # 빌더 설정
        config = builder.create_builder_config()
        config.set_memory_pool_limit(
            trt.MemoryPoolType.WORKSPACE, MAX_WORKSPACE_SIZE
        )

        if fp16 and builder.platform_has_fast_fp16:
            config.set_flag(trt.BuilderFlag.FP16)
            logger.info("FP16 모드 활성화")
        elif fp16:
            logger.warning("GPU가 FP16을 지원하지 않음 — FP32로 진행")

        # 엔진 빌드
        logger.info("엔진 빌드 시작 (수 분 소요 가능)...")
        serialized_engine = builder.build_serialized_network(network, config)

        if serialized_engine is None:
            logger.error("엔진 빌드 실패")
            return False

        # 저장
        with open(engine_path, "wb") as f:
            f.write(serialized_engine)

        elapsed = time.monotonic() - start_time
        size_mb = engine_path.stat().st_size / 1e6

        logger.info(
            "변환 완료: %s (%.1f MB, %.1f초)",
            engine_path.name,
            size_mb,
            elapsed,
        )
        return True

    except Exception as e:
        logger.error("변환 실패: %s — %s", onnx_path.name, e)
        if engine_path.exists():
            engine_path.unlink()
        return False


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------


def convert_all(force: bool = False) -> int:
    """모든 ONNX 모델을 TensorRT 엔진으로 변환한다.

    Args:
        force: True이면 기존 엔진 파일을 덮어씀

    Returns:
        실패한 변환 수
    """
    failures = 0

    for conv in CONVERSIONS:
        onnx_path = MODELS_DIR / str(conv["onnx_file"])
        engine_path = MODELS_DIR / str(conv["engine_file"])
        input_shape = conv["input_shape"]

        if engine_path.exists() and not force:
            size_mb = engine_path.stat().st_size / 1e6
            logger.info(
                "이미 존재: %s (%.1f MB)", engine_path.name, size_mb
            )
            continue

        if not _HAS_TENSORRT:
            logger.error(
                "TensorRT 미설치 — %s 변환 불가", conv["name"]
            )
            failures += 1
            continue

        if not onnx_path.exists():
            logger.warning(
                "ONNX 파일 없음: %s (DATA-006 실행 필요)", onnx_path.name
            )
            failures += 1
            continue

        success = convert_onnx_to_engine(
            onnx_path, engine_path, input_shape
        )
        if not success:
            failures += 1

    return failures


def main() -> int:
    """메인 진입점."""
    logger.info("=" * 60)
    logger.info("AutoFit RTMPose TensorRT 변환")
    logger.info("  모델 디렉토리: %s", MODELS_DIR)
    logger.info("  TensorRT 설치: %s", _HAS_TENSORRT)
    logger.info("=" * 60)

    force = "--force" in sys.argv
    failures = convert_all(force=force)

    if failures:
        logger.error("%d개 모델 변환 실패", failures)
        return 1

    logger.info("모든 모델 TensorRT 변환 완료")
    logger.info("다음 단계: DATA-009 (RTMPose 추론 래퍼)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""RTMPose/RTMDet ONNX 모델 다운로드 스크립트.

MMPose 모델 저장소에서 RTMDet-nano(인물 검출)와 RTMPose-m(포즈 추정)
ONNX 모델을 다운로드하여 pipeline/models/ 에 저장한다.

사용법:
    cd pipeline && uv run python scripts/download_models.py

모델 목록:
    - RTMDet-nano: 인물 검출 (COCO, 416x416)
    - RTMPose-m: 포즈 추정 (COCO 17 keypoints, 256x192)

참조:
    - https://github.com/open-mmlab/mmpose/tree/main/projects/rtmpose
    - https://github.com/Tau-J/rtmlib
"""

from __future__ import annotations

import hashlib
import logging
import sys
import urllib.request
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("download_models")

# ---------------------------------------------------------------------------
# 모델 정의
# ---------------------------------------------------------------------------

# rtmlib 공식 저장소의 ONNX 모델 URL
# 참조: https://github.com/Tau-J/rtmlib#-models
MODELS: list[dict[str, str]] = [
    {
        "name": "RTMDet-nano (인물 검출)",
        "filename": "rtmdet-nano.onnx",
        "url": (
            "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/"
            "onnx_sdk/yolox_x_8xb8-300e_humanart-a39d44ed.zip"
        ),
        "alt_url": (
            "https://github.com/Tau-J/rtmlib/releases/download/v0.0.1/"
            "yolox_x_8xb8-300e_humanart-a39d44ed.zip"
        ),
        "description": "COCO 인물 검출 모델 (YOLOX-X variant from rtmlib)",
    },
    {
        "name": "RTMPose-m (포즈 추정)",
        "filename": "rtmpose-m.onnx",
        "url": (
            "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/"
            "onnx_sdk/rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0.zip"
        ),
        "alt_url": (
            "https://github.com/Tau-J/rtmlib/releases/download/v0.0.1/"
            "rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0.zip"
        ),
        "description": "COCO 17 keypoints 포즈 추정 모델 (RTMPose-m body7)",
    },
]

# 다운로드 대상 디렉토리
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"


# ---------------------------------------------------------------------------
# 유틸리티
# ---------------------------------------------------------------------------


def _download_file(url: str, dest: Path, description: str) -> bool:
    """URL에서 파일을 다운로드한다.

    Args:
        url: 다운로드 URL
        dest: 저장 경로
        description: 로그용 모델 설명

    Returns:
        성공 여부
    """
    logger.info("다운로드 시작: %s", description)
    logger.info("  URL: %s", url)
    logger.info("  저장: %s", dest)

    try:
        urllib.request.urlretrieve(url, str(dest), reporthook=_progress_hook)
        logger.info("다운로드 완료: %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)
        return True
    except Exception as e:
        logger.error("다운로드 실패: %s — %s", description, e)
        if dest.exists():
            dest.unlink()
        return False


def _progress_hook(block_num: int, block_size: int, total_size: int) -> None:
    """다운로드 진행률을 표시한다."""
    if total_size > 0:
        downloaded = block_num * block_size
        percent = min(downloaded / total_size * 100, 100.0)
        mb = downloaded / 1e6
        total_mb = total_size / 1e6
        print(f"\r  진행: {percent:5.1f}% ({mb:.1f}/{total_mb:.1f} MB)", end="", flush=True)
        if percent >= 100:
            print()


def _verify_onnx(path: Path) -> bool:
    """ONNX 파일이 유효한지 간단히 검증한다.

    Args:
        path: ONNX 파일 경로

    Returns:
        유효 여부
    """
    try:
        import onnxruntime as ort

        session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
        inputs = session.get_inputs()
        outputs = session.get_outputs()
        logger.info(
            "ONNX 검증 성공: %s (입력: %d, 출력: %d)",
            path.name,
            len(inputs),
            len(outputs),
        )
        return True
    except ImportError:
        logger.warning("onnxruntime 미설치 — ONNX 검증 건너뜀 (파일 크기로 확인)")
        # 최소 1MB 이상이면 유효로 간주
        return path.stat().st_size > 1_000_000
    except Exception as e:
        logger.error("ONNX 검증 실패: %s — %s", path.name, e)
        return False


def _file_md5(path: Path) -> str:
    """파일의 MD5 해시를 계산한다."""
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------


def download_all(force: bool = False) -> int:
    """모든 모델을 다운로드한다.

    Args:
        force: True이면 기존 파일을 덮어씀

    Returns:
        실패한 모델 수
    """
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0

    for model in MODELS:
        dest = MODELS_DIR / model["filename"]

        if dest.exists() and not force:
            logger.info("이미 존재: %s (%.1f MB)", dest.name, dest.stat().st_size / 1e6)
            continue

        # 기본 URL 시도
        success = _download_file(model["url"], dest, model["name"])

        # 실패 시 대체 URL 시도
        if not success and model.get("alt_url"):
            logger.info("대체 URL로 재시도: %s", model["name"])
            success = _download_file(model["alt_url"], dest, model["name"])

        if not success:
            failures += 1
            continue

        # ONNX 검증 (.zip이 아닌 .onnx 파일만)
        if dest.suffix == ".onnx" and not _verify_onnx(dest):
            logger.error("검증 실패로 삭제: %s", dest.name)
            dest.unlink()
            failures += 1

    return failures


def main() -> int:
    """메인 진입점."""
    logger.info("=" * 60)
    logger.info("AutoFit RTMPose 모델 다운로드")
    logger.info("  대상 디렉토리: %s", MODELS_DIR)
    logger.info("=" * 60)

    force = "--force" in sys.argv

    failures = download_all(force=force)

    if failures:
        logger.error("%d개 모델 다운로드 실패", failures)
        return 1

    logger.info("모든 모델 다운로드 완료")
    logger.info("다음 단계: DATA-007 (TensorRT 변환) 또는 DATA-009 (추론 래퍼)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

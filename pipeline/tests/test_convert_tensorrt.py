"""RTMPose TensorRT 변환 스크립트 테스트.

실제 TensorRT 없이 스크립트의 구조와 로직을 검증한다.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from scripts.convert_tensorrt import (
    CONVERSIONS,
    MODELS_DIR,
    convert_all,
    convert_onnx_to_engine,
)

# ---------------------------------------------------------------------------
# 변환 대상 정의 검증
# ---------------------------------------------------------------------------


class TestConversions정의:
    """TensorRT 변환 대상 정의의 유효성을 검증한다."""

    def test_2개_모델_정의(self) -> None:
        """RTMDet + RTMPose 2개 변환 대상이 정의되어야 한다."""
        assert len(CONVERSIONS) == 2

    def test_필수_필드_존재(self) -> None:
        """각 대상에 name, onnx_file, engine_file, input_shape이 있어야 한다."""
        for conv in CONVERSIONS:
            assert "name" in conv, f"name 누락: {conv}"
            assert "onnx_file" in conv, f"onnx_file 누락: {conv}"
            assert "engine_file" in conv, f"engine_file 누락: {conv}"
            assert "input_shape" in conv, f"input_shape 누락: {conv}"

    def test_onnx_파일_확장자(self) -> None:
        """ONNX 파일이 .onnx 확장자여야 한다."""
        for conv in CONVERSIONS:
            assert str(conv["onnx_file"]).endswith(".onnx")

    def test_engine_파일_확장자(self) -> None:
        """엔진 파일이 .engine 확장자여야 한다."""
        for conv in CONVERSIONS:
            assert str(conv["engine_file"]).endswith(".engine")

    def test_input_shape_4차원(self) -> None:
        """입력 형태가 (N, C, H, W) 4차원이어야 한다."""
        for conv in CONVERSIONS:
            shape = conv["input_shape"]
            assert len(shape) == 4, f"4차원이 아님: {shape}"
            assert shape[0] == 1, "배치 크기는 1이어야 함"
            assert shape[1] == 3, "채널 수는 3이어야 함"

    def test_RTMDet_포함(self) -> None:
        """RTMDet 변환 대상이 포함되어야 한다."""
        names = [str(c["name"]) for c in CONVERSIONS]
        assert any("RTMDet" in n for n in names)

    def test_RTMPose_포함(self) -> None:
        """RTMPose 변환 대상이 포함되어야 한다."""
        names = [str(c["name"]) for c in CONVERSIONS]
        assert any("RTMPose" in n for n in names)

    def test_engine_파일명에_fp16_포함(self) -> None:
        """엔진 파일명에 fp16이 포함되어야 한다."""
        for conv in CONVERSIONS:
            assert "fp16" in str(conv["engine_file"])


# ---------------------------------------------------------------------------
# 디렉토리 설정 검증
# ---------------------------------------------------------------------------


class TestConversions디렉토리:
    """모델 디렉토리 설정을 검증한다."""

    def test_MODELS_DIR이_pipeline_models_경로(self) -> None:
        """MODELS_DIR이 pipeline/models/ 경로여야 한다."""
        assert MODELS_DIR.name == "models"
        assert MODELS_DIR.parent.name == "pipeline"


# ---------------------------------------------------------------------------
# TensorRT 미설치 환경 테스트
# ---------------------------------------------------------------------------


class TestTensorRT미설치:
    """TensorRT 미설치 환경에서의 동작을 검증한다."""

    def test_미설치_시_convert_실패(self) -> None:
        """TensorRT 미설치 시 convert_onnx_to_engine()이 False를 반환해야 한다."""
        with patch("scripts.convert_tensorrt._HAS_TENSORRT", False):
            result = convert_onnx_to_engine(
                Path("fake.onnx"),
                Path("out.engine"),
                (1, 3, 256, 192),
            )
            assert result is False

    def test_미설치_시_convert_all_전체_실패(self) -> None:
        """TensorRT 미설치 시 convert_all()이 전체 실패를 반환해야 한다."""
        with patch("scripts.convert_tensorrt._HAS_TENSORRT", False):
            failures = convert_all()
            assert failures == len(CONVERSIONS)


# ---------------------------------------------------------------------------
# 변환 로직 (목 기반)
# ---------------------------------------------------------------------------


class TestConvertAll:
    """convert_all() 함수의 로직을 검증한다."""

    def test_이미_존재하는_엔진_건너뜀(self, tmp_path: Path) -> None:
        """기존 엔진 파일이 있으면 건너뛰어야 한다."""
        for conv in CONVERSIONS:
            (tmp_path / str(conv["engine_file"])).write_bytes(b"fake engine")

        with patch("scripts.convert_tensorrt.MODELS_DIR", tmp_path):
            failures = convert_all(force=False)

        assert failures == 0

    def test_force_옵션으로_재변환_시도(self, tmp_path: Path) -> None:
        """force=True이면 기존 엔진을 덮어쓰기 시도해야 한다."""
        for conv in CONVERSIONS:
            (tmp_path / str(conv["onnx_file"])).write_bytes(b"fake onnx")
            (tmp_path / str(conv["engine_file"])).write_bytes(b"old engine")

        with (
            patch("scripts.convert_tensorrt.MODELS_DIR", tmp_path),
            patch("scripts.convert_tensorrt._HAS_TENSORRT", True),
            patch(
                "scripts.convert_tensorrt.convert_onnx_to_engine",
                return_value=True,
            ),
        ):
            failures = convert_all(force=True)

        assert failures == 0

    def test_onnx_없으면_실패(self, tmp_path: Path) -> None:
        """ONNX 파일이 없으면 실패 카운트해야 한다."""
        with (
            patch("scripts.convert_tensorrt.MODELS_DIR", tmp_path),
            patch("scripts.convert_tensorrt._HAS_TENSORRT", True),
        ):
            failures = convert_all()

        assert failures == len(CONVERSIONS)

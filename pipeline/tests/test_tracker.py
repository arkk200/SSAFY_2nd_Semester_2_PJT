"""RTMPose 추론 래퍼(VisionTracker) 테스트.

BDD 시나리오 기반 + 단위 테스트로 VisionTracker 모듈의 동작을 검증한다.
실제 GPU/모델 없이 rtmlib Body 클래스를 목(mock)하여 테스트한다.
"""

from __future__ import annotations

import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from core.types import CaptureOutput, VisionOutput

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------

# rtmlib가 미설치인 환경에서도 테스트할 수 있도록 임포트 전에 Body를 mock 등록
# vision.tracker 모듈이 rtmlib를 조건부 임포트하므로 mock으로 대체


def _make_capture(
    width: int = 640,
    height: int = 480,
    frame_id: int = 0,
) -> CaptureOutput:
    """테스트용 CaptureOutput을 생성한다."""
    frame_rgb = np.random.randint(0, 255, (height, width, 3), dtype=np.uint8)
    frame_depth = np.zeros((height, width, 1), dtype=np.float32)
    return CaptureOutput(
        frame_rgb=frame_rgb,
        frame_depth=frame_depth,
        timestamp_ns=time.monotonic_ns(),
        frame_id=frame_id,
    )


def _make_keypoints_scores(
    num_persons: int = 1,
    num_keypoints: int = 17,
    *,
    base_confidence: float = 0.8,
) -> tuple[np.ndarray, np.ndarray]:
    """테스트용 keypoints, scores 쌍을 생성한다.

    Returns:
        (keypoints [N, K, 2], scores [N, K])
    """
    keypoints = np.random.uniform(50, 600, (num_persons, num_keypoints, 2)).astype(
        np.float32
    )
    scores = np.full(
        (num_persons, num_keypoints), base_confidence, dtype=np.float32
    )
    # 약간의 변동 추가
    scores += np.random.uniform(-0.1, 0.1, scores.shape).astype(np.float32)
    scores = np.clip(scores, 0.0, 1.0)
    return keypoints, scores


def _make_empty_keypoints() -> tuple[np.ndarray, np.ndarray]:
    """인물 미검출 시의 빈 결과를 생성한다."""
    return np.array([]).reshape(0, 17, 2), np.array([]).reshape(0, 17)


# ---------------------------------------------------------------------------
# rtmlib mock 설정을 위한 픽스처
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_rtmlib():
    """rtmlib.Body를 목하여 테스트 환경을 구성한다."""
    mock_body_cls = MagicMock()
    mock_body_instance = MagicMock()
    mock_body_cls.return_value = mock_body_instance

    with (
        patch("vision.tracker._HAS_RTMLIB", True),
        patch("vision.tracker.Body", mock_body_cls),
    ):
        yield mock_body_instance


@pytest.fixture()
def det_model_path(tmp_path: Path) -> str:
    """테스트용 검출 모델 파일 경로를 생성한다."""
    model_file = tmp_path / "rtmdet-nano-fp16.engine"
    model_file.write_bytes(b"fake-det-model")
    return str(model_file)


@pytest.fixture()
def pose_model_path(tmp_path: Path) -> str:
    """테스트용 포즈 모델 파일 경로를 생성한다."""
    model_file = tmp_path / "rtmpose-m-fp16.engine"
    model_file.write_bytes(b"fake-pose-model")
    return str(model_file)


@pytest.fixture()
def tracker(mock_rtmlib, det_model_path: str, pose_model_path: str):
    """초기화된 VisionTracker 인스턴스를 반환한다."""
    from vision.tracker import VisionTracker

    return VisionTracker(
        det_model_path=det_model_path,
        pose_model_path=pose_model_path,
    )


# ---------------------------------------------------------------------------
# BDD: 인물 검출 및 포즈 추정 성공
# ---------------------------------------------------------------------------


class TestVisionTracker포즈추정성공:
    """인물 검출 및 포즈 추정 성공 시나리오를 검증한다."""

    def test_infer_성공_시_VisionOutput_반환(
        self, tracker, mock_rtmlib
    ) -> None:
        """Given VisionTracker가 초기화된 상태
        And 인물이 포함된 CaptureOutput이 주어졌을 때
        When infer()를 호출하면
        Then VisionOutput이 반환되어야 한다.
        """
        keypoints, scores = _make_keypoints_scores()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result is not None
        assert isinstance(result, VisionOutput)

    def test_keypoints_2d_형태는_K3이어야_한다(
        self, tracker, mock_rtmlib
    ) -> None:
        """keypoints_2d의 형태는 [K, 3]이어야 한다."""
        num_keypoints = 17
        keypoints, scores = _make_keypoints_scores(num_keypoints=num_keypoints)
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        kpts = result.keypoints_2d
        assert isinstance(kpts, np.ndarray)
        assert kpts.shape == (num_keypoints, 3)
        assert kpts.dtype == np.float32

    def test_keypoints_2d는_xy좌표와_confidence를_포함한다(
        self, tracker, mock_rtmlib
    ) -> None:
        """keypoints_2d의 각 행은 (x, y, confidence) 형식이어야 한다."""
        keypoints, scores = _make_keypoints_scores(base_confidence=0.9)
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        kpts = result.keypoints_2d
        # x, y 좌표는 양수
        assert np.all(kpts[:, :2] > 0)
        # confidence는 0~1 범위
        assert np.all(kpts[:, 2] >= 0.0)
        assert np.all(kpts[:, 2] <= 1.0)

    def test_bbox_형태는_4이어야_한다(
        self, tracker, mock_rtmlib
    ) -> None:
        """bbox의 형태는 [4]이어야 한다."""
        keypoints, scores = _make_keypoints_scores()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        bbox = result.bbox
        assert isinstance(bbox, np.ndarray)
        assert bbox.shape == (4,)
        assert bbox.dtype == np.float32

    def test_bbox는_x1y1x2y2_형식이어야_한다(
        self, tracker, mock_rtmlib
    ) -> None:
        """bbox는 x1 < x2, y1 < y2를 만족해야 한다."""
        keypoints, scores = _make_keypoints_scores()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        bbox = result.bbox
        assert bbox[0] < bbox[2]  # x1 < x2
        assert bbox[1] < bbox[3]  # y1 < y2

    def test_confidence는_0보다_커야_한다(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 검출 성공 시 confidence는 0.0보다 커야 한다."""
        keypoints, scores = _make_keypoints_scores(base_confidence=0.85)
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result.confidence > 0.0


# ---------------------------------------------------------------------------
# BDD: 인물 미검출 시 빈 VisionOutput 반환
# ---------------------------------------------------------------------------


class TestVisionTracker인물미검출:
    """인물 미검출 시 빈 VisionOutput 반환 시나리오를 검증한다."""

    def test_인물_미검출_시_VisionOutput_반환(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물이 없는 프레임에서도 VisionOutput이 반환되어야 한다."""
        keypoints, scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result is not None
        assert isinstance(result, VisionOutput)

    def test_인물_미검출_시_confidence는_0(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 미검출 시 confidence는 0.0이어야 한다."""
        keypoints, scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result.confidence == 0.0

    def test_인물_미검출_시_keypoints_2d는_빈_배열(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 미검출 시 keypoints_2d는 빈 배열이어야 한다."""
        keypoints, scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert isinstance(result.keypoints_2d, np.ndarray)
        assert result.keypoints_2d.shape == (0, 3)

    def test_인물_미검출_시_bbox는_빈_배열(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 미검출 시 bbox는 빈 배열이어야 한다."""
        keypoints, scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert isinstance(result.bbox, np.ndarray)
        assert result.bbox.shape == (0,)

    def test_rtmlib_None_반환_시_빈_결과(
        self, tracker, mock_rtmlib
    ) -> None:
        """rtmlib가 None을 반환하는 경우에도 빈 VisionOutput이어야 한다."""
        mock_rtmlib.return_value = (None, None)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result.confidence == 0.0
        assert result.keypoints_2d.shape == (0, 3)


# ---------------------------------------------------------------------------
# BDD: segmentation 마스크 반환
# ---------------------------------------------------------------------------


class TestVisionTracker세그멘테이션:
    """segmentation 마스크 반환 시나리오를 검증한다."""

    def test_인물_검출_시_segmentation_형태는_HW(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 검출 시 segmentation의 형태는 [H, W]이어야 한다."""
        keypoints, scores = _make_keypoints_scores()
        mock_rtmlib.return_value = (keypoints, scores)

        width, height = 640, 480
        capture = _make_capture(width=width, height=height)
        result = tracker.infer(capture)

        seg = result.segmentation
        assert isinstance(seg, np.ndarray)
        assert seg.shape == (height, width)

    def test_인물_미검출_시_segmentation_형태는_HW(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 미검출 시에도 segmentation의 형태는 [H, W]이어야 한다."""
        keypoints, scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (keypoints, scores)

        width, height = 320, 240
        capture = _make_capture(width=width, height=height)
        result = tracker.infer(capture)

        seg = result.segmentation
        assert isinstance(seg, np.ndarray)
        assert seg.shape == (height, width)


# ---------------------------------------------------------------------------
# BDD: rtmlib 미설치 시 예외 발생
# ---------------------------------------------------------------------------


class TestVisionTrackerRtmlib미설치:
    """rtmlib 미설치 시 예외 발생 시나리오를 검증한다."""

    def test_rtmlib_미설치_시_RuntimeError(
        self, det_model_path: str, pose_model_path: str
    ) -> None:
        """rtmlib가 설치되지 않은 환경에서 초기화 시 RuntimeError가 발생해야 한다."""
        with (
            patch("vision.tracker._HAS_RTMLIB", False),
            pytest.raises(RuntimeError, match="rtmlib가 설치되지 않았습니다"),
        ):
            from vision.tracker import VisionTracker

            VisionTracker(
                det_model_path=det_model_path,
                pose_model_path=pose_model_path,
            )


# ---------------------------------------------------------------------------
# BDD: 잘못된 모델 경로 처리
# ---------------------------------------------------------------------------


class TestVisionTracker모델경로:
    """잘못된 모델 경로 처리 시나리오를 검증한다."""

    def test_검출_모델_경로_미존재_시_FileNotFoundError(
        self, mock_rtmlib, pose_model_path: str
    ) -> None:
        """존재하지 않는 검출 모델 경로가 주어지면 FileNotFoundError가 발생해야 한다."""
        from vision.tracker import VisionTracker

        with pytest.raises(FileNotFoundError, match="검출 모델"):
            VisionTracker(
                det_model_path="/nonexistent/rtmdet.engine",
                pose_model_path=pose_model_path,
            )

    def test_포즈_모델_경로_미존재_시_FileNotFoundError(
        self, mock_rtmlib, det_model_path: str
    ) -> None:
        """존재하지 않는 포즈 모델 경로가 주어지면 FileNotFoundError가 발생해야 한다."""
        from vision.tracker import VisionTracker

        with pytest.raises(FileNotFoundError, match="포즈 모델"):
            VisionTracker(
                det_model_path=det_model_path,
                pose_model_path="/nonexistent/rtmpose.engine",
            )


# ---------------------------------------------------------------------------
# BDD: 다중 프레임 연속 추론
# ---------------------------------------------------------------------------


class TestVisionTracker다중프레임:
    """다중 프레임 연속 추론 시나리오를 검증한다."""

    def test_3개_프레임_연속_추론(
        self, tracker, mock_rtmlib
    ) -> None:
        """3개의 CaptureOutput으로 연속 추론 시 3개의 VisionOutput이 반환되어야 한다."""
        results = []
        for i in range(3):
            keypoints, scores = _make_keypoints_scores()
            mock_rtmlib.return_value = (keypoints, scores)

            capture = _make_capture(frame_id=i)
            result = tracker.infer(capture)
            results.append(result)

        assert len(results) == 3
        for result in results:
            assert isinstance(result, VisionOutput)
            assert result.confidence > 0.0

    def test_검출_실패_후_성공_복구(
        self, tracker, mock_rtmlib
    ) -> None:
        """인물 미검출 후 다음 프레임에서 다시 검출되어야 한다."""
        # 1번째: 인물 검출
        kpts1, scores1 = _make_keypoints_scores()
        mock_rtmlib.return_value = (kpts1, scores1)
        r1 = tracker.infer(_make_capture(frame_id=0))
        assert r1.confidence > 0.0

        # 2번째: 인물 미검출
        empty_kpts, empty_scores = _make_empty_keypoints()
        mock_rtmlib.return_value = (empty_kpts, empty_scores)
        r2 = tracker.infer(_make_capture(frame_id=1))
        assert r2.confidence == 0.0

        # 3번째: 인물 다시 검출
        kpts3, scores3 = _make_keypoints_scores()
        mock_rtmlib.return_value = (kpts3, scores3)
        r3 = tracker.infer(_make_capture(frame_id=2))
        assert r3.confidence > 0.0


# ---------------------------------------------------------------------------
# BDD: 최고 confidence bbox 선택
# ---------------------------------------------------------------------------


class TestVisionTracker최고Confidence선택:
    """여러 인물 중 최고 confidence 선택 시나리오를 검증한다."""

    def test_여러_인물_중_최고_confidence_선택(
        self, tracker, mock_rtmlib
    ) -> None:
        """여러 인물이 검출된 경우 가장 높은 confidence의 인물이 선택되어야 한다."""
        # 2명의 인물: 첫 번째는 낮은 confidence, 두 번째는 높은 confidence
        num_persons = 2
        keypoints = np.random.uniform(50, 600, (num_persons, 17, 2)).astype(
            np.float32
        )
        scores = np.array(
            [
                np.full(17, 0.3, dtype=np.float32),  # 1번 인물: 낮은 점수
                np.full(17, 0.9, dtype=np.float32),  # 2번 인물: 높은 점수
            ]
        )
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        # 2번 인물(confidence=0.9)이 선택되어야 한다
        assert result.confidence == pytest.approx(0.9, abs=0.01)

    def test_단일_인물_검출_시_해당_인물_선택(
        self, tracker, mock_rtmlib
    ) -> None:
        """단일 인물만 검출된 경우 해당 인물이 선택되어야 한다."""
        keypoints, scores = _make_keypoints_scores(
            num_persons=1, base_confidence=0.75
        )
        mock_rtmlib.return_value = (keypoints, scores)

        capture = _make_capture()
        result = tracker.infer(capture)

        assert result.confidence > 0.0
        assert result.keypoints_2d.shape[0] == 17


# ---------------------------------------------------------------------------
# 추가 단위 테스트: 속성 및 표현
# ---------------------------------------------------------------------------


class TestVisionTracker속성:
    """VisionTracker 객체의 속성 접근을 검증한다."""

    def test_backend_속성_반환(
        self, tracker
    ) -> None:
        """backend 속성이 초기화 값을 반환해야 한다."""
        assert tracker.backend == "onnxruntime"

    def test_device_속성_반환(
        self, tracker
    ) -> None:
        """device 속성이 초기화 값을 반환해야 한다."""
        assert tracker.device == "cuda"

    def test_repr_형식(
        self, tracker
    ) -> None:
        """__repr__이 유의미한 문자열을 반환해야 한다."""
        repr_str = repr(tracker)

        assert "VisionTracker" in repr_str
        assert "rtmdet-nano-fp16.engine" in repr_str
        assert "rtmpose-m-fp16.engine" in repr_str
        assert "onnxruntime" in repr_str
        assert "cuda" in repr_str


# ---------------------------------------------------------------------------
# 추가 단위 테스트: _compute_bbox
# ---------------------------------------------------------------------------


class TestComputeBbox:
    """_compute_bbox 메서드의 동작을 검증한다."""

    def test_유효_키포인트_기반_bbox_계산(
        self, tracker, mock_rtmlib
    ) -> None:
        """유효 키포인트로부터 바운딩 박스가 올바르게 계산되어야 한다."""
        keypoints = np.array(
            [[100, 50], [200, 150], [300, 250]], dtype=np.float32
        )
        scores = np.array([0.9, 0.8, 0.7], dtype=np.float32)

        bbox = tracker._compute_bbox(keypoints, scores)

        assert bbox.shape == (4,)
        # padding 적용으로 x1 < 100, y1 < 50, x2 > 300, y2 > 250
        assert bbox[0] < 100  # x1
        assert bbox[1] < 50  # y1
        assert bbox[2] > 300  # x2
        assert bbox[3] > 250  # y2

    def test_모든_키포인트_낮은_confidence_시_빈_bbox(
        self, tracker, mock_rtmlib
    ) -> None:
        """모든 키포인트의 confidence가 threshold 이하이면 빈 bbox를 반환해야 한다."""
        keypoints = np.array(
            [[100, 50], [200, 150]], dtype=np.float32
        )
        scores = np.array([0.1, 0.2], dtype=np.float32)

        bbox = tracker._compute_bbox(keypoints, scores, score_threshold=0.3)

        assert bbox.shape == (0,)


# ---------------------------------------------------------------------------
# 추가 단위 테스트: torch Tensor 호환
# ---------------------------------------------------------------------------


class TestVisionTrackerTorchTensor호환:
    """frame_rgb가 torch.Tensor인 경우의 호환성을 검증한다."""

    def test_torch_like_객체_cpu_numpy_변환(
        self, tracker, mock_rtmlib
    ) -> None:
        """frame_rgb에 cpu().numpy() 메서드가 있으면 자동 변환되어야 한다."""
        keypoints, scores = _make_keypoints_scores()
        mock_rtmlib.return_value = (keypoints, scores)

        # torch.Tensor를 모방하는 목 객체
        fake_tensor = MagicMock()
        fake_rgb = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        fake_tensor.cpu.return_value.numpy.return_value = fake_rgb

        capture = CaptureOutput(
            frame_rgb=fake_tensor,
            frame_depth=np.zeros((480, 640, 1), dtype=np.float32),
            timestamp_ns=time.monotonic_ns(),
            frame_id=0,
        )

        result = tracker.infer(capture)

        assert isinstance(result, VisionOutput)
        fake_tensor.cpu.assert_called_once()

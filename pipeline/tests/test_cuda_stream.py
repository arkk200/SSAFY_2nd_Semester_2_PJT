"""CUDA 스트림 파이프라이닝 테스트 (DATA-026).

CudaStreamManager와 PipelinedExecutor의 동작을 mock 기반으로 검증한다.
실제 GPU 없이 CPU fallback 경로와 CUDA 경로를 모두 테스트한다.

BDD 시나리오:
    - 기본 3개 스트림으로 초기화
    - 커스텀 스트림 개수로 초기화
    - CUDA 사용 가능 여부 확인
    - 스테이지별 스트림 반환
    - 잘못된 스테이지 이름으로 스트림 요청
    - 스테이지 완료 이벤트 기록
    - 특정 스테이지 동기화
    - 모든 스트림 동기화
    - 스트림 간 이벤트 대기
    - CPU fallback 동작
    - PipelinedExecutor 스테이지 제출
    - 파이프라인 순서 보장
    - 에러 처리
"""

from __future__ import annotations

import contextlib
from unittest.mock import MagicMock, patch

import pytest

from core.cuda_stream import (
    CudaStreamManager,
    PipelinedExecutor,
    _CpuFallbackEvent,
    _CpuFallbackStream,
)

# ---------------------------------------------------------------------------
# 테스트 헬퍼
# ---------------------------------------------------------------------------


def _make_cpu_stream_manager(num_streams: int = 3) -> CudaStreamManager:
    """CUDA 비활성 상태의 CudaStreamManager를 생성한다.

    테스트 환경에서 CUDA가 없어도 CPU fallback으로 동작하는
    매니저를 반환한다.
    """
    # _HAS_CUDA를 False로 패치하여 CPU fallback 강제
    with patch("core.cuda_stream._HAS_CUDA", False):
        manager = CudaStreamManager(num_streams=num_streams)
    return manager


def _make_executor(
    stream_manager: CudaStreamManager | None = None,
) -> PipelinedExecutor:
    """PipelinedExecutor를 생성한다."""
    if stream_manager is None:
        stream_manager = _make_cpu_stream_manager()
    return PipelinedExecutor(stream_manager=stream_manager)


# ---------------------------------------------------------------------------
# BDD: CudaStreamManager 초기화
# ---------------------------------------------------------------------------


class TestCudaStreamManager초기화:
    """CudaStreamManager 초기화 동작을 검증한다."""

    def test_기본_3개_스트림으로_초기화(self) -> None:
        """기본값으로 생성 시 vision, physics, render 3개 스트림이 존재해야 한다."""
        manager = _make_cpu_stream_manager()

        assert manager.num_streams == 3
        assert "vision" in manager.stages
        assert "physics" in manager.stages
        assert "render" in manager.stages

    def test_기본_스테이지_순서(self) -> None:
        """기본 스테이지 순서가 vision, physics, render이어야 한다."""
        manager = _make_cpu_stream_manager()

        assert manager.stages == ("vision", "physics", "render")

    def test_커스텀_스트림_개수_5(self) -> None:
        """num_streams=5로 생성 시 5개 스트림이 존재해야 한다."""
        manager = _make_cpu_stream_manager(num_streams=5)

        assert manager.num_streams == 5
        assert len(manager.stages) == 5

    def test_커스텀_스트림_개수_5_기본_스테이지_포함(self) -> None:
        """num_streams=5 시 기본 3개 스테이지가 포함되어야 한다."""
        manager = _make_cpu_stream_manager(num_streams=5)

        assert "vision" in manager.stages
        assert "physics" in manager.stages
        assert "render" in manager.stages

    def test_커스텀_스트림_개수_5_추가_스테이지_이름(self) -> None:
        """num_streams=5 시 추가 스테이지가 stream_3, stream_4이어야 한다."""
        manager = _make_cpu_stream_manager(num_streams=5)

        assert "stream_3" in manager.stages
        assert "stream_4" in manager.stages

    def test_커스텀_스테이지_이름(self) -> None:
        """커스텀 stages 튜플을 전달할 수 있어야 한다."""
        with patch("core.cuda_stream._HAS_CUDA", False):
            manager = CudaStreamManager(
                num_streams=2,
                stages=("alpha", "beta"),
            )

        assert manager.stages == ("alpha", "beta")
        assert manager.num_streams == 2

    def test_num_streams_1(self) -> None:
        """num_streams=1로 생성 시 1개 스트림만 존재해야 한다."""
        manager = _make_cpu_stream_manager(num_streams=1)

        assert manager.num_streams == 1
        assert len(manager.stages) == 1


# ---------------------------------------------------------------------------
# BDD: CUDA 사용 가능 여부 확인
# ---------------------------------------------------------------------------


class TestCudaStreamManagerCUDA가용성:
    """CUDA 사용 가능 여부 확인을 검증한다."""

    def test_is_available_반환_타입(self) -> None:
        """is_available은 bool을 반환해야 한다."""
        manager = _make_cpu_stream_manager()

        result = manager.is_available

        assert isinstance(result, bool)

    def test_CUDA_미설치_시_is_available_False(self) -> None:
        """CUDA가 없으면 is_available이 False이어야 한다."""
        manager = _make_cpu_stream_manager()

        assert manager.is_available is False

    def test_CUDA_가용_시_is_available_True(self) -> None:
        """CUDA가 있으면 is_available이 True이어야 한다."""
        with patch("core.cuda_stream._HAS_CUDA", True):
            # torch.cuda.Stream/Event도 mock 필요
            mock_torch = MagicMock()
            with patch("core.cuda_stream.torch", mock_torch):
                manager = CudaStreamManager()

        assert manager.is_available is True


# ---------------------------------------------------------------------------
# BDD: 스트림 관리
# ---------------------------------------------------------------------------


class TestCudaStreamManager스트림관리:
    """스테이지별 스트림 관리를 검증한다."""

    def test_get_stream_vision(self) -> None:
        """get_stream('vision')이 스트림 객체를 반환해야 한다."""
        manager = _make_cpu_stream_manager()

        stream = manager.get_stream("vision")

        assert stream is not None

    def test_get_stream_physics(self) -> None:
        """get_stream('physics')이 스트림 객체를 반환해야 한다."""
        manager = _make_cpu_stream_manager()

        stream = manager.get_stream("physics")

        assert stream is not None

    def test_get_stream_render(self) -> None:
        """get_stream('render')이 스트림 객체를 반환해야 한다."""
        manager = _make_cpu_stream_manager()

        stream = manager.get_stream("render")

        assert stream is not None

    def test_get_stream_잘못된_이름_시_KeyError(self) -> None:
        """존재하지 않는 스테이지 이름이면 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError, match="invalid_stage"):
            manager.get_stream("invalid_stage")

    def test_get_event_vision(self) -> None:
        """get_event('vision')이 이벤트 객체를 반환해야 한다."""
        manager = _make_cpu_stream_manager()

        event = manager.get_event("vision")

        assert event is not None

    def test_get_event_잘못된_이름_시_KeyError(self) -> None:
        """존재하지 않는 스테이지 이름이면 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError, match="nonexistent"):
            manager.get_event("nonexistent")

    def test_각_스테이지_스트림이_독립적(self) -> None:
        """각 스테이지의 스트림이 서로 다른 객체여야 한다."""
        manager = _make_cpu_stream_manager()

        vision = manager.get_stream("vision")
        physics = manager.get_stream("physics")
        render = manager.get_stream("render")

        assert vision is not physics
        assert physics is not render
        assert vision is not render


# ---------------------------------------------------------------------------
# BDD: 이벤트 기록 및 동기화
# ---------------------------------------------------------------------------


class TestCudaStreamManager이벤트동기화:
    """이벤트 기록 및 스트림 동기화를 검증한다."""

    def test_record_event_호출_성공(self) -> None:
        """record_event()가 에러 없이 호출되어야 한다."""
        manager = _make_cpu_stream_manager()

        # 에러 없이 실행되어야 함
        manager.record_event("vision")

    def test_record_event_잘못된_스테이지_시_KeyError(self) -> None:
        """존재하지 않는 스테이지에 이벤트 기록 시 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError):
            manager.record_event("nonexistent")

    def test_synchronize_단일_스테이지(self) -> None:
        """synchronize()가 에러 없이 호출되어야 한다."""
        manager = _make_cpu_stream_manager()

        # 에러 없이 실행되어야 함
        manager.synchronize("vision")

    def test_synchronize_잘못된_스테이지_시_KeyError(self) -> None:
        """존재하지 않는 스테이지 동기화 시 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError):
            manager.synchronize("nonexistent")

    def test_synchronize_all(self) -> None:
        """synchronize_all()이 에러 없이 호출되어야 한다."""
        manager = _make_cpu_stream_manager()

        # 에러 없이 실행되어야 함
        manager.synchronize_all()

    def test_wait_event_정상_호출(self) -> None:
        """wait_event()가 에러 없이 호출되어야 한다."""
        manager = _make_cpu_stream_manager()
        manager.record_event("vision")

        # 물리 스트림이 비전 이벤트를 대기
        manager.wait_event("physics", "vision")

    def test_wait_event_잘못된_stream_stage_시_KeyError(self) -> None:
        """존재하지 않는 stream_stage로 wait_event 시 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError):
            manager.wait_event("nonexistent", "vision")

    def test_wait_event_잘못된_event_stage_시_KeyError(self) -> None:
        """존재하지 않는 event_stage로 wait_event 시 KeyError가 발생해야 한다."""
        manager = _make_cpu_stream_manager()

        with pytest.raises(KeyError):
            manager.wait_event("vision", "nonexistent")


# ---------------------------------------------------------------------------
# BDD: CPU fallback
# ---------------------------------------------------------------------------


class TestCpuFallback:
    """CUDA 미설치 환경의 CPU fallback 동작을 검증한다."""

    def test_CPU_fallback_스트림_타입(self) -> None:
        """CUDA 미설치 시 _CpuFallbackStream이 반환되어야 한다."""
        manager = _make_cpu_stream_manager()

        stream = manager.get_stream("vision")

        assert isinstance(stream, _CpuFallbackStream)

    def test_CPU_fallback_이벤트_타입(self) -> None:
        """CUDA 미설치 시 _CpuFallbackEvent가 반환되어야 한다."""
        manager = _make_cpu_stream_manager()

        event = manager.get_event("vision")

        assert isinstance(event, _CpuFallbackEvent)

    def test_CPU_fallback_스트림_synchronize(self) -> None:
        """CPU fallback 스트림의 synchronize()가 에러 없이 즉시 반환되어야 한다."""
        stream = _CpuFallbackStream()

        # no-op으로 즉시 반환
        stream.synchronize()

    def test_CPU_fallback_이벤트_record(self) -> None:
        """CPU fallback 이벤트의 record()가 에러 없이 호출되어야 한다."""
        event = _CpuFallbackEvent()

        event.record()

        assert event.is_recorded is True

    def test_CPU_fallback_이벤트_초기_상태(self) -> None:
        """CPU fallback 이벤트의 초기 is_recorded가 False이어야 한다."""
        event = _CpuFallbackEvent()

        assert event.is_recorded is False

    def test_CPU_fallback_이벤트_synchronize(self) -> None:
        """CPU fallback 이벤트의 synchronize()가 에러 없이 즉시 반환되어야 한다."""
        event = _CpuFallbackEvent()

        # no-op으로 즉시 반환
        event.synchronize()

    def test_CPU_fallback에서_모든_연산_순차_실행(self) -> None:
        """CPU fallback에서 스테이지 제출이 순차적으로 실행되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)

        # 실행 순서 기록
        order: list[str] = []

        def vision_fn() -> str:
            order.append("vision")
            return "vision_result"

        def physics_fn() -> str:
            order.append("physics")
            return "physics_result"

        def render_fn() -> str:
            order.append("render")
            return "render_result"

        executor.submit_vision(vision_fn)
        executor.submit_physics(physics_fn)
        executor.submit_render(render_fn)

        assert order == ["vision", "physics", "render"]


# ---------------------------------------------------------------------------
# BDD: PipelinedExecutor 초기화
# ---------------------------------------------------------------------------


class TestPipelinedExecutor초기화:
    """PipelinedExecutor 초기화를 검증한다."""

    def test_정상_초기화(self) -> None:
        """PipelinedExecutor가 에러 없이 초기화되어야 한다."""
        executor = _make_executor()

        assert executor is not None

    def test_stream_manager_속성(self) -> None:
        """stream_manager 속성이 주입된 매니저를 반환해야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)

        assert executor.stream_manager is manager

    def test_초기_submitted_count_0(self) -> None:
        """초기 submitted_count가 0이어야 한다."""
        executor = _make_executor()

        assert executor.submitted_count == 0


# ---------------------------------------------------------------------------
# BDD: PipelinedExecutor 스테이지 제출
# ---------------------------------------------------------------------------


class TestPipelinedExecutor스테이지제출:
    """PipelinedExecutor의 스테이지 제출을 검증한다."""

    def test_submit_vision_함수_실행(self) -> None:
        """submit_vision()이 전달된 함수를 실행해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="vision_result")

        result = executor.submit_vision(mock_fn)

        mock_fn.assert_called_once()
        assert result == "vision_result"

    def test_submit_vision_인자_전달(self) -> None:
        """submit_vision()이 함수에 인자를 전달해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="result")

        executor.submit_vision(mock_fn, "arg1", "arg2")

        mock_fn.assert_called_once_with("arg1", "arg2")

    def test_submit_physics_함수_실행(self) -> None:
        """submit_physics()가 전달된 함수를 실행해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="physics_result")

        result = executor.submit_physics(mock_fn)

        mock_fn.assert_called_once()
        assert result == "physics_result"

    def test_submit_physics_인자_전달(self) -> None:
        """submit_physics()가 함수에 인자를 전달해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="result")

        executor.submit_physics(mock_fn, "arg1")

        mock_fn.assert_called_once_with("arg1")

    def test_submit_render_함수_실행(self) -> None:
        """submit_render()가 전달된 함수를 실행해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="render_result")

        result = executor.submit_render(mock_fn)

        mock_fn.assert_called_once()
        assert result == "render_result"

    def test_submit_render_인자_전달(self) -> None:
        """submit_render()가 함수에 인자를 전달해야 한다."""
        executor = _make_executor()
        mock_fn = MagicMock(return_value="result")

        executor.submit_render(mock_fn, 42, "value")

        mock_fn.assert_called_once_with(42, "value")

    def test_submitted_count_증가(self) -> None:
        """스테이지 제출마다 submitted_count가 증가해야 한다."""
        executor = _make_executor()
        noop = MagicMock()

        executor.submit_vision(noop)
        assert executor.submitted_count == 1

        executor.submit_physics(noop)
        assert executor.submitted_count == 2

        executor.submit_render(noop)
        assert executor.submitted_count == 3

    def test_submit_vision_이벤트_기록(self) -> None:
        """submit_vision() 후 vision 이벤트가 기록되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)
        noop = MagicMock()

        executor.submit_vision(noop)

        event = manager.get_event("vision")
        assert event.is_recorded is True

    def test_submit_physics_이벤트_기록(self) -> None:
        """submit_physics() 후 physics 이벤트가 기록되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)
        noop = MagicMock()

        executor.submit_physics(noop)

        event = manager.get_event("physics")
        assert event.is_recorded is True

    def test_submit_render_이벤트_기록(self) -> None:
        """submit_render() 후 render 이벤트가 기록되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)
        noop = MagicMock()

        executor.submit_render(noop)

        event = manager.get_event("render")
        assert event.is_recorded is True


# ---------------------------------------------------------------------------
# BDD: PipelinedExecutor 파이프라이닝 순서 보장
# ---------------------------------------------------------------------------


class TestPipelinedExecutor파이프라이닝:
    """파이프라인 순서 보장을 검증한다."""

    def test_flush_모든_스트림_동기화(self) -> None:
        """flush()가 에러 없이 모든 스트림을 동기화해야 한다."""
        executor = _make_executor()
        noop = MagicMock()

        executor.submit_vision(noop)
        executor.submit_physics(noop)
        executor.submit_render(noop)

        # 에러 없이 실행
        executor.flush()

    def test_비전_물리_순서_보장(self) -> None:
        """물리 스테이지가 비전 완료 후 실행되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)

        execution_order: list[str] = []

        def vision_fn() -> None:
            execution_order.append("vision")

        def physics_fn() -> None:
            execution_order.append("physics")

        executor.submit_vision(vision_fn)
        executor.submit_physics(physics_fn)

        assert execution_order == ["vision", "physics"]

    def test_물리_렌더_순서_보장(self) -> None:
        """렌더 스테이지가 물리 완료 후 실행되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)

        execution_order: list[str] = []

        def physics_fn() -> None:
            execution_order.append("physics")

        def render_fn() -> None:
            execution_order.append("render")

        executor.submit_vision(MagicMock())  # 비전 이벤트 기록 필요
        executor.submit_physics(physics_fn)
        executor.submit_render(render_fn)

        assert execution_order == ["physics", "render"]

    def test_전체_파이프라인_순서_vision_physics_render(self) -> None:
        """전체 파이프라인이 vision -> physics -> render 순서로 실행되어야 한다."""
        manager = _make_cpu_stream_manager()
        executor = PipelinedExecutor(stream_manager=manager)

        execution_order: list[str] = []

        executor.submit_vision(lambda: execution_order.append("vision"))
        executor.submit_physics(lambda: execution_order.append("physics"))
        executor.submit_render(lambda: execution_order.append("render"))

        assert execution_order == ["vision", "physics", "render"]

    def test_flush_후_submitted_count_유지(self) -> None:
        """flush() 후에도 submitted_count가 유지되어야 한다."""
        executor = _make_executor()
        noop = MagicMock()

        executor.submit_vision(noop)
        executor.submit_physics(noop)
        executor.submit_render(noop)
        executor.flush()

        assert executor.submitted_count == 3

    def test_다중_프레임_연속_처리(self) -> None:
        """여러 프레임을 연속으로 처리할 수 있어야 한다."""
        executor = _make_executor()
        noop = MagicMock()

        for _ in range(3):
            executor.submit_vision(noop)
            executor.submit_physics(noop)
            executor.submit_render(noop)
            executor.flush()

        assert executor.submitted_count == 9


# ---------------------------------------------------------------------------
# BDD: 에러 처리
# ---------------------------------------------------------------------------


class TestPipelinedExecutor에러처리:
    """에러 처리 동작을 검증한다."""

    def test_submit_vision_예외_전파(self) -> None:
        """submit_vision에서 예외 발생 시 호출자에게 전파되어야 한다."""
        executor = _make_executor()

        def failing_fn() -> None:
            raise RuntimeError("비전 처리 실패")

        with pytest.raises(RuntimeError, match="비전 처리 실패"):
            executor.submit_vision(failing_fn)

    def test_submit_physics_예외_전파(self) -> None:
        """submit_physics에서 예외 발생 시 호출자에게 전파되어야 한다."""
        executor = _make_executor()

        def failing_fn() -> None:
            raise ValueError("물리 시뮬레이션 오류")

        with pytest.raises(ValueError, match="물리 시뮬레이션 오류"):
            executor.submit_physics(failing_fn)

    def test_submit_render_예외_전파(self) -> None:
        """submit_render에서 예외 발생 시 호출자에게 전파되어야 한다."""
        executor = _make_executor()

        def failing_fn() -> None:
            raise TypeError("렌더 데이터 타입 오류")

        with pytest.raises(TypeError, match="렌더 데이터 타입 오류"):
            executor.submit_render(failing_fn)

    def test_예외_후_submitted_count_미증가(self) -> None:
        """스테이지 예외 시 submitted_count가 증가하지 않아야 한다."""
        executor = _make_executor()

        def failing_fn() -> None:
            raise RuntimeError("실패")

        with contextlib.suppress(RuntimeError):
            executor.submit_vision(failing_fn)

        assert executor.submitted_count == 0

    def test_예외_후_다음_스테이지_정상_제출(self) -> None:
        """한 스테이지에서 예외 발생 후 다음 스테이지가 정상 제출되어야 한다."""
        executor = _make_executor()

        def failing_fn() -> None:
            raise RuntimeError("실패")

        with contextlib.suppress(RuntimeError):
            executor.submit_vision(failing_fn)

        # 다음 제출은 정상
        result = executor.submit_vision(MagicMock(return_value="ok"))
        assert result == "ok"
        assert executor.submitted_count == 1


# ---------------------------------------------------------------------------
# BDD: CUDA 경로 mock 테스트
# ---------------------------------------------------------------------------


class TestCudaStreamManagerCUDA경로:
    """CUDA 사용 가능 시 경로를 mock으로 검증한다."""

    def test_CUDA_스트림_생성(self) -> None:
        """CUDA 사용 가능 시 torch.cuda.Stream()이 호출되어야 한다."""
        mock_torch = MagicMock()
        mock_stream = MagicMock()
        mock_event = MagicMock()
        mock_torch.cuda.Stream.return_value = mock_stream
        mock_torch.cuda.Event.return_value = mock_event

        with (
            patch("core.cuda_stream._HAS_CUDA", True),
            patch("core.cuda_stream.torch", mock_torch),
        ):
                manager = CudaStreamManager()

        assert manager.is_available is True
        # 3개 스트림 생성 확인
        assert mock_torch.cuda.Stream.call_count == 3
        assert mock_torch.cuda.Event.call_count == 3

    def test_CUDA_record_event_호출(self) -> None:
        """CUDA 사용 가능 시 event.record(stream)이 호출되어야 한다."""
        mock_torch = MagicMock()
        mock_stream = MagicMock()
        mock_event = MagicMock()
        mock_torch.cuda.Stream.return_value = mock_stream
        mock_torch.cuda.Event.return_value = mock_event

        with (
            patch("core.cuda_stream._HAS_CUDA", True),
            patch("core.cuda_stream.torch", mock_torch),
        ):
                manager = CudaStreamManager()
                manager.record_event("vision")

        mock_event.record.assert_called()

    def test_CUDA_wait_event_호출(self) -> None:
        """CUDA 사용 가능 시 stream.wait_event(event)가 호출되어야 한다."""
        mock_torch = MagicMock()
        mock_streams: dict[str, MagicMock] = {}
        mock_events: dict[str, MagicMock] = {}

        # 각 스테이지별로 다른 mock 생성
        call_count = 0

        def make_stream() -> MagicMock:
            nonlocal call_count
            stage_names = ["vision", "physics", "render"]
            name = stage_names[call_count] if call_count < 3 else f"stream_{call_count}"
            s = MagicMock(name=f"stream_{name}")
            mock_streams[name] = s
            call_count += 1
            return s

        event_count = 0

        def make_event() -> MagicMock:
            nonlocal event_count
            stage_names = ["vision", "physics", "render"]
            name = stage_names[event_count] if event_count < 3 else f"event_{event_count}"
            e = MagicMock(name=f"event_{name}")
            mock_events[name] = e
            event_count += 1
            return e

        mock_torch.cuda.Stream.side_effect = make_stream
        mock_torch.cuda.Event.side_effect = make_event

        with (
            patch("core.cuda_stream._HAS_CUDA", True),
            patch("core.cuda_stream.torch", mock_torch),
        ):
                manager = CudaStreamManager()
                manager.wait_event("physics", "vision")

        # physics 스트림이 vision 이벤트를 대기해야 함
        mock_streams["physics"].wait_event.assert_called_once_with(mock_events["vision"])

    def test_CUDA_synchronize_호출(self) -> None:
        """CUDA 사용 가능 시 stream.synchronize()가 호출되어야 한다."""
        mock_torch = MagicMock()
        mock_stream = MagicMock()
        mock_torch.cuda.Stream.return_value = mock_stream
        mock_torch.cuda.Event.return_value = MagicMock()

        with (
            patch("core.cuda_stream._HAS_CUDA", True),
            patch("core.cuda_stream.torch", mock_torch),
        ):
                manager = CudaStreamManager()
                manager.synchronize("vision")

        mock_stream.synchronize.assert_called()

    def test_CUDA_PipelinedExecutor_스트림_컨텍스트(self) -> None:
        """CUDA 사용 가능 시 torch.cuda.stream() 컨텍스트에서 실행되어야 한다."""
        mock_torch = MagicMock()
        mock_stream = MagicMock()
        mock_event = MagicMock()
        mock_torch.cuda.Stream.return_value = mock_stream
        mock_torch.cuda.Event.return_value = mock_event

        with (
            patch("core.cuda_stream._HAS_CUDA", True),
            patch("core.cuda_stream.torch", mock_torch),
        ):
                manager = CudaStreamManager()
                executor = PipelinedExecutor(stream_manager=manager)

                mock_fn = MagicMock(return_value="result")
                executor.submit_vision(mock_fn)

        # torch.cuda.stream() 컨텍스트 매니저 호출 확인
        mock_torch.cuda.stream.assert_called()
        mock_fn.assert_called_once()


# ---------------------------------------------------------------------------
# BDD: 통합 시나리오
# ---------------------------------------------------------------------------


class TestPipelinedExecutor통합:
    """실제 사용 패턴에 가까운 통합 시나리오를 검증한다."""

    def test_단일_프레임_전체_파이프라인(self) -> None:
        """단일 프레임의 전체 파이프라인 실행이 정상 동작해야 한다."""
        executor = _make_executor()

        # 비전 -> 물리 -> 렌더 전체 파이프라인
        vision_result = executor.submit_vision(lambda: {"keypoints": [1, 2, 3]})
        physics_result = executor.submit_physics(lambda: {"vertices": [4, 5, 6]})
        render_result = executor.submit_render(lambda: {"frame": "rendered"})

        executor.flush()

        assert vision_result == {"keypoints": [1, 2, 3]}
        assert physics_result == {"vertices": [4, 5, 6]}
        assert render_result == {"frame": "rendered"}

    def test_반환값_체이닝(self) -> None:
        """이전 스테이지의 반환값을 다음 스테이지에 전달할 수 있어야 한다."""
        executor = _make_executor()

        vision_data = executor.submit_vision(lambda: [1, 2, 3])
        physics_data = executor.submit_physics(lambda: [x * 2 for x in vision_data])
        render_data = executor.submit_render(lambda: sum(physics_data))

        executor.flush()

        assert vision_data == [1, 2, 3]
        assert physics_data == [2, 4, 6]
        assert render_data == 12

    def test_빈_flush(self) -> None:
        """작업 없이 flush()를 호출해도 에러가 없어야 한다."""
        executor = _make_executor()

        # 에러 없이 실행
        executor.flush()

        assert executor.submitted_count == 0

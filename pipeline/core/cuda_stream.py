"""CUDA 스트림 파이프라이닝 모듈 (DATA-026).

3개 CUDA 스트림(vision, physics, render)으로 파이프라인 스테이지를
오버래핑하여 GPU 활용률과 FPS를 향상시킨다.

파이프라이닝 패턴:
    Time ->
    Stream 0 (Vision):  [Frame N]       [Frame N+1]     [Frame N+2]
    Stream 1 (Physics):          [Frame N]       [Frame N+1]
    Stream 2 (Render):                   [Frame N]       [Frame N+1]

CUDA 미설치 환경에서는 CPU fallback 스트림으로 순차 실행한다.

참조:
    - DATA-025 (메인 파이프라인 루프)
    - docs/TECH_STACK_AND_ARCHITECTURE.md §4.3 (CUDA 스트림 파이프라이닝)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

try:
    from core.logging import get_logger
except ModuleNotFoundError:
    from pipeline.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# CUDA 조건부 임포트
# ---------------------------------------------------------------------------

_HAS_CUDA = False

try:
    import torch

    if torch.cuda.is_available():
        _HAS_CUDA = True
except ModuleNotFoundError:
    torch = None  # type: ignore[assignment]

# ---------------------------------------------------------------------------
# 기본 스테이지 이름
# ---------------------------------------------------------------------------

_DEFAULT_STAGES = ("vision", "physics", "render")


class _CpuFallbackStream:
    """CUDA 미설치 환경용 CPU fallback 스트림.

    동기 실행만 지원하며, CUDA 스트림 인터페이스를 모방한다.
    모든 동기화 메서드는 no-op으로 즉시 반환된다.
    """

    def synchronize(self) -> None:
        """동기화 (CPU에서는 no-op)."""


class _CpuFallbackEvent:
    """CUDA 미설치 환경용 CPU fallback 이벤트.

    CUDA Event 인터페이스를 모방한다.
    """

    def __init__(self) -> None:
        """이벤트를 초기화한다."""
        self._recorded = False

    def record(self, stream: Any = None) -> None:
        """이벤트를 기록한다 (CPU에서는 플래그만 설정).

        Args:
            stream: CUDA 스트림 (CPU fallback에서는 무시)
        """
        self._recorded = True

    def synchronize(self) -> None:
        """이벤트 완료를 대기한다 (CPU에서는 no-op)."""

    @property
    def is_recorded(self) -> bool:
        """이벤트가 기록되었는지 반환한다."""
        return self._recorded


class CudaStreamManager:
    """3개 CUDA 스트림으로 파이프라인 스테이지를 오버래핑.

    각 스테이지(vision, physics, render)에 독립적인 CUDA 스트림을 할당하여
    GPU 커널을 동시에 실행할 수 있도록 한다. CUDA Event를 통해
    스테이지 간 의존성(비전 -> 물리 -> 렌더)을 보장한다.

    CUDA 미설치 환경에서는 CPU fallback 스트림으로 순차 실행된다.

    Attributes:
        stages: 스테이지 이름 튜플
    """

    def __init__(
        self,
        num_streams: int = 3,
        stages: tuple[str, ...] | None = None,
    ) -> None:
        """CUDA 스트림 매니저를 초기화한다.

        Args:
            num_streams: 생성할 스트림 개수 (기본값: 3)
            stages: 스테이지 이름 튜플. None이면 기본값 사용.
                    num_streams > len(stages)이면 추가 스테이지는
                    "stream_N" 형태로 자동 생성된다.
        """
        if stages is not None:
            self._stages = stages
        elif num_streams == 3:
            self._stages = _DEFAULT_STAGES
        else:
            # 기본 3개 + 추가 스트림
            extra = tuple(f"stream_{i}" for i in range(3, num_streams))
            self._stages = _DEFAULT_STAGES[:num_streams] if num_streams <= 3 else (
                _DEFAULT_STAGES + extra
            )

        self._num_streams = max(num_streams, len(self._stages))
        self._cuda_available = _HAS_CUDA

        # 스트림 및 이벤트 생성
        self._streams: dict[str, Any] = {}
        self._events: dict[str, Any] = {}

        self._init_streams()

        logger.info(
            "CUDA 스트림 매니저 초기화 완료",
            num_streams=self._num_streams,
            cuda_available=self._cuda_available,
            stages=list(self._stages),
        )

    def _init_streams(self) -> None:
        """스트림과 이벤트를 생성한다."""
        for stage in self._stages:
            if self._cuda_available and torch is not None:
                self._streams[stage] = torch.cuda.Stream()
                self._events[stage] = torch.cuda.Event()
            else:
                self._streams[stage] = _CpuFallbackStream()
                self._events[stage] = _CpuFallbackEvent()

    def get_stream(self, stage: str) -> Any:
        """지정된 스테이지의 CUDA 스트림을 반환한다.

        Args:
            stage: 스테이지 이름 ("vision", "physics", "render")

        Returns:
            CUDA 스트림 객체 또는 CPU fallback 스트림

        Raises:
            KeyError: 존재하지 않는 스테이지 이름
        """
        if stage not in self._streams:
            raise KeyError(f"존재하지 않는 스테이지: '{stage}'. 사용 가능: {list(self._stages)}")
        return self._streams[stage]

    def get_event(self, stage: str) -> Any:
        """지정된 스테이지의 CUDA 이벤트를 반환한다.

        Args:
            stage: 스테이지 이름

        Returns:
            CUDA 이벤트 객체 또는 CPU fallback 이벤트

        Raises:
            KeyError: 존재하지 않는 스테이지 이름
        """
        if stage not in self._events:
            raise KeyError(f"존재하지 않는 스테이지: '{stage}'. 사용 가능: {list(self._stages)}")
        return self._events[stage]

    def record_event(self, stage: str) -> None:
        """스테이지 완료 이벤트를 기록한다.

        해당 스테이지의 CUDA 스트림에서 현재 시점의 이벤트를 기록한다.
        다른 스트림이 이 이벤트를 wait_event()로 대기할 수 있다.

        Args:
            stage: 이벤트를 기록할 스테이지 이름

        Raises:
            KeyError: 존재하지 않는 스테이지 이름
        """
        event = self.get_event(stage)
        stream = self.get_stream(stage)

        if self._cuda_available and torch is not None:
            event.record(stream)
        else:
            event.record(stream)

        logger.debug("이벤트 기록", stage=stage)

    def wait_event(self, stream_stage: str, event_stage: str) -> None:
        """stream_stage 스트림이 event_stage 이벤트 완료를 대기한다.

        stream_stage의 CUDA 스트림이 event_stage에서 기록된 이벤트가
        완료될 때까지 대기하도록 설정한다. 이를 통해 스테이지 간
        데이터 의존성을 보장한다.

        Args:
            stream_stage: 대기할 스트림의 스테이지 이름
            event_stage: 완료를 기다릴 이벤트의 스테이지 이름

        Raises:
            KeyError: 존재하지 않는 스테이지 이름
        """
        stream = self.get_stream(stream_stage)
        event = self.get_event(event_stage)

        if self._cuda_available and torch is not None:
            stream.wait_event(event)
        # CPU fallback에서는 이미 동기 실행이므로 대기 불필요

        logger.debug(
            "스트림 간 이벤트 대기 설정",
            stream_stage=stream_stage,
            event_stage=event_stage,
        )

    def synchronize(self, stage: str) -> None:
        """특정 스테이지의 스트림을 동기화한다.

        해당 스트림의 모든 작업이 완료될 때까지 호스트에서 대기한다.

        Args:
            stage: 동기화할 스테이지 이름

        Raises:
            KeyError: 존재하지 않는 스테이지 이름
        """
        stream = self.get_stream(stage)

        if self._cuda_available and torch is not None:
            stream.synchronize()
        else:
            stream.synchronize()

        logger.debug("스트림 동기화 완료", stage=stage)

    def synchronize_all(self) -> None:
        """모든 스트림을 동기화한다.

        모든 스테이지의 CUDA 스트림에서 대기 중인 작업이 완료될 때까지
        호스트에서 대기한다.
        """
        for stage in self._stages:
            self.synchronize(stage)

        logger.debug("모든 스트림 동기화 완료")

    @property
    def is_available(self) -> bool:
        """CUDA 사용 가능 여부를 반환한다.

        Returns:
            True이면 실제 CUDA 스트림 사용, False이면 CPU fallback
        """
        return self._cuda_available

    @property
    def stages(self) -> tuple[str, ...]:
        """등록된 스테이지 이름 튜플을 반환한다."""
        return self._stages

    @property
    def num_streams(self) -> int:
        """스트림 개수를 반환한다."""
        return self._num_streams


class PipelinedExecutor:
    """프레임 N 렌더와 N+1 비전을 동시 실행하는 파이프라인 실행기.

    CudaStreamManager를 활용하여 각 스테이지를 독립적인 CUDA 스트림에
    제출한다. 스테이지 간 의존성(비전 -> 물리 -> 렌더)은 CUDA Event를
    통해 자동으로 관리된다.

    이중 버퍼링 패턴으로 프레임 N의 렌더링과 프레임 N+1의 비전 추정을
    동시에 수행하여 처리량을 극대화한다.

    Attributes:
        stream_manager: CUDA 스트림 매니저
    """

    def __init__(self, stream_manager: CudaStreamManager) -> None:
        """파이프라인 실행기를 초기화한다.

        Args:
            stream_manager: CUDA 스트림 매니저
        """
        self._stream_manager = stream_manager
        self._submitted_count = 0

        logger.info(
            "파이프라인 실행기 초기화 완료",
            cuda_available=stream_manager.is_available,
        )

    def submit_vision(self, func: Callable[..., Any], *args: Any) -> Any:
        """비전 스테이지를 vision 스트림에 제출한다.

        비전 처리 함수를 vision CUDA 스트림에서 실행하고,
        완료 이벤트를 기록하여 물리 스테이지가 대기할 수 있도록 한다.

        Args:
            func: 실행할 비전 처리 함수
            *args: 함수에 전달할 인자

        Returns:
            func의 반환값
        """
        return self._submit_stage("vision", func, *args)

    def submit_physics(self, func: Callable[..., Any], *args: Any) -> Any:
        """물리 스테이지를 physics 스트림에 제출한다.

        비전 스테이지의 완료 이벤트를 대기한 후, 물리 처리 함수를
        physics CUDA 스트림에서 실행한다.

        Args:
            func: 실행할 물리 처리 함수
            *args: 함수에 전달할 인자

        Returns:
            func의 반환값
        """
        # 물리는 비전 완료 후 실행
        self._stream_manager.wait_event("physics", "vision")
        return self._submit_stage("physics", func, *args)

    def submit_render(self, func: Callable[..., Any], *args: Any) -> Any:
        """렌더 스테이지를 render 스트림에 제출한다.

        물리 스테이지의 완료 이벤트를 대기한 후, 렌더 처리 함수를
        render CUDA 스트림에서 실행한다.

        Args:
            func: 실행할 렌더 처리 함수
            *args: 함수에 전달할 인자

        Returns:
            func의 반환값
        """
        # 렌더는 물리 완료 후 실행
        self._stream_manager.wait_event("render", "physics")
        return self._submit_stage("render", func, *args)

    def flush(self) -> None:
        """모든 스테이지의 작업 완료를 대기한다.

        모든 CUDA 스트림을 동기화하여 제출된 모든 커널이 완료될 때까지
        호스트에서 대기한다. 프레임 경계에서 호출하여 데이터 일관성을 보장한다.
        """
        self._stream_manager.synchronize_all()
        logger.debug("모든 스테이지 flush 완료", submitted_count=self._submitted_count)

    @property
    def stream_manager(self) -> CudaStreamManager:
        """CUDA 스트림 매니저를 반환한다."""
        return self._stream_manager

    @property
    def submitted_count(self) -> int:
        """제출된 총 작업 수를 반환한다."""
        return self._submitted_count

    def _submit_stage(
        self,
        stage: str,
        func: Callable[..., Any],
        *args: Any,
    ) -> Any:
        """스테이지를 해당 CUDA 스트림에서 실행한다.

        CUDA 사용 가능 시 torch.cuda.stream() 컨텍스트 내에서 실행하고,
        CPU fallback 시 직접 동기 호출한다.

        Args:
            stage: 스테이지 이름
            func: 실행할 함수
            *args: 함수에 전달할 인자

        Returns:
            func의 반환값
        """
        stream = self._stream_manager.get_stream(stage)

        if self._stream_manager.is_available and torch is not None:
            # CUDA 스트림 컨텍스트에서 실행
            with torch.cuda.stream(stream):
                result = func(*args)
        else:
            # CPU fallback: 동기 실행
            result = func(*args)

        # 완료 이벤트 기록
        self._stream_manager.record_event(stage)
        self._submitted_count += 1

        logger.debug("스테이지 제출 완료", stage=stage, submitted_count=self._submitted_count)

        return result

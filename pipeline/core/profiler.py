"""파이프라인 프로파일링 모듈 (DATA-030).

모듈별 실행 시간을 측정하고, 병목을 자동 식별하며,
최적화 제안을 생성한다. 프레임 지터 분석과 GPU 동기화
오버헤드 감지를 포함한다.

핵심 기능:
- ModuleTimer: 개별 모듈(vision, physics, render, display)의 실행 시간 측정
- PipelineProfiler: 전체 파이프라인 프로파일링 오케스트레이터
- FrameJitterAnalyzer: 연속 프레임 시간의 변동성 분석
- ProfilingReport: 프로파일링 결과 집계 및 내보내기

CUDA Event 기반 GPU 타이밍을 지원하며,
CUDA 미설치 환경에서는 CPU 타이밍으로 자동 폴백한다.

참조:
    - docs/OPTIMIZATION_W6.md (프로파일링 방법론 및 최적화 전략)
    - docs/TECH_STACK_AND_ARCHITECTURE.md §4.3 (CUDA 스트림 파이프라이닝)
"""

from __future__ import annotations

import json
import math
import time
from collections import deque
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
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
# 상수 정의
# ---------------------------------------------------------------------------

# 슬라이딩 윈도우 기본 크기 (프레임 수)
DEFAULT_WINDOW_SIZE: int = 120

# FPS 계산용 슬라이딩 윈도우 크기 (프레임 수)
DEFAULT_FPS_WINDOW: int = 60

# 병목 식별 임계값 (전체 프레임 시간 대비 비율)
BOTTLENECK_THRESHOLD: float = 0.4

# GPU 동기화 오버헤드 임계값 (모듈 합계 대비 1.2배 초과)
GPU_SYNC_OVERHEAD_FACTOR: float = 1.2

# 기본 목표 FPS
DEFAULT_TARGET_FPS: float = 20.0

# 지터 안정성 기준
JITTER_CV_THRESHOLD: float = 0.3  # CV < 0.3이면 안정
JITTER_SPIKE_THRESHOLD: float = 0.05  # 스파이크 비율 5% 이하

# 스파이크 감지 기준 (평균의 2배 초과)
SPIKE_MULTIPLIER: float = 2.0

# ---------------------------------------------------------------------------
# 모듈별 최적화 제안 룰
# ---------------------------------------------------------------------------

_OPTIMIZATION_SUGGESTIONS: dict[str, str] = {
    "vision": "TensorRT FP16 적용 또는 입력 해상도 축소 권장",
    "physics": "서브스텝 수 감소 또는 메쉬 해상도 축소 권장",
    "render": "렌더 스케일 축소 또는 셰이더 복잡도 감소 권장",
    "display": "디스플레이 동기화 최적화 권장",
}


# ---------------------------------------------------------------------------
# 데이터 클래스
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ModuleStats:
    """모듈별 실행 시간 통계.

    슬라이딩 윈도우 내의 실행 시간 데이터에서 계산된 통계를 포함한다.

    Attributes:
        mean_ms: 평균 실행 시간 (ms)
        max_ms: 최대 실행 시간 (ms)
        p95_ms: 95번째 백분위 실행 시간 (ms)
        p99_ms: 99번째 백분위 실행 시간 (ms)
        count: 측정 횟수
    """

    mean_ms: float
    max_ms: float
    p95_ms: float
    p99_ms: float
    count: int


@dataclass(frozen=True, slots=True)
class JitterReport:
    """프레임 지터 분석 보고.

    연속 프레임 시간의 변동성을 분석한 결과를 포함한다.

    Attributes:
        cv: 변동계수 (Coefficient of Variation = 표준편차 / 평균)
        spike_ratio: 스파이크 비율 (평균의 2배 초과 프레임 비율, 0.0~1.0)
        is_stable: 안정 판정 (cv < 0.3 and spike_ratio < 5%)
    """

    cv: float
    spike_ratio: float
    is_stable: bool


@dataclass(slots=True)
class ProfilingReport:
    """프로파일링 결과 집계 보고서.

    전체 프로파일링 세션의 결과를 집계하여 JSON/마크다운으로
    내보낼 수 있는 데이터 구조이다.

    Attributes:
        modules: 모듈별 통계 딕셔너리
        fps: 측정된 평균 FPS
        bottlenecks: 병목 모듈 이름 리스트
        suggestions: 최적화 제안 리스트
        jitter: 프레임 지터 분석 보고 (없으면 None)
        target_met: FPS 목표 달성 여부
        gpu_sync_overhead: GPU 동기화 오버헤드 존재 여부
    """

    modules: dict[str, ModuleStats] = field(default_factory=dict)
    fps: float = 0.0
    bottlenecks: list[str] = field(default_factory=list)
    suggestions: list[str] = field(default_factory=list)
    jitter: JitterReport | None = None
    target_met: bool = False
    gpu_sync_overhead: bool = False

    def to_dict(self) -> dict[str, Any]:
        """JSON 직렬화 가능한 딕셔너리로 변환한다.

        Returns:
            프로파일링 결과를 포함하는 딕셔너리
        """
        modules_dict: dict[str, dict[str, float | int]] = {}
        for name, stats in self.modules.items():
            modules_dict[name] = {
                "mean_ms": round(stats.mean_ms, 3),
                "max_ms": round(stats.max_ms, 3),
                "p95_ms": round(stats.p95_ms, 3),
                "p99_ms": round(stats.p99_ms, 3),
                "count": stats.count,
            }

        jitter_dict: dict[str, Any] | None = None
        if self.jitter is not None:
            jitter_dict = {
                "cv": round(self.jitter.cv, 4),
                "spike_ratio": round(self.jitter.spike_ratio, 4),
                "is_stable": self.jitter.is_stable,
            }

        return {
            "modules": modules_dict,
            "fps": round(self.fps, 2),
            "bottlenecks": list(self.bottlenecks),
            "suggestions": list(self.suggestions),
            "jitter": jitter_dict,
            "target_met": self.target_met,
            "gpu_sync_overhead": self.gpu_sync_overhead,
        }

    def to_json(self) -> str:
        """JSON 문자열로 변환한다.

        Returns:
            프로파일링 결과의 JSON 문자열
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        """마크다운 형식의 보고서 문자열을 생성한다.

        Returns:
            마크다운 보고서 문자열
        """
        lines: list[str] = []
        lines.append("# 파이프라인 프로파일링 보고서")
        lines.append("")

        # FPS 및 목표 달성
        target_status = "달성" if self.target_met else "미달"
        lines.append("## 성능 요약")
        lines.append("")
        lines.append(f"- **평균 FPS**: {self.fps:.2f}")
        lines.append(f"- **목표 달성**: {target_status}")
        lines.append(f"- **GPU 동기화 오버헤드**: {'감지됨' if self.gpu_sync_overhead else '없음'}")
        lines.append("")

        # 모듈별 통계 테이블
        if self.modules:
            lines.append("## 모듈별 실행 시간")
            lines.append("")
            lines.append("| 모듈 | 평균(ms) | 최대(ms) | P95(ms) | P99(ms) | 측정수 |")
            lines.append("|------|----------|----------|---------|---------|--------|")
            for name, stats in self.modules.items():
                bottleneck_marker = " **[병목]**" if name in self.bottlenecks else ""
                lines.append(
                    f"| {name}{bottleneck_marker} | {stats.mean_ms:.2f} | "
                    f"{stats.max_ms:.2f} | {stats.p95_ms:.2f} | "
                    f"{stats.p99_ms:.2f} | {stats.count} |"
                )
            lines.append("")

        # 병목
        if self.bottlenecks:
            lines.append("## 병목 모듈")
            lines.append("")
            for name in self.bottlenecks:
                lines.append(f"- **{name}**")
            lines.append("")

        # 최적화 제안
        if self.suggestions:
            lines.append("## 최적화 제안")
            lines.append("")
            for i, suggestion in enumerate(self.suggestions, 1):
                lines.append(f"{i}. {suggestion}")
            lines.append("")

        # 지터 분석
        if self.jitter is not None:
            stability = "안정" if self.jitter.is_stable else "불안정"
            lines.append("## 프레임 지터 분석")
            lines.append("")
            lines.append(f"- **변동계수(CV)**: {self.jitter.cv:.4f}")
            lines.append(f"- **스파이크 비율**: {self.jitter.spike_ratio:.2%}")
            lines.append(f"- **안정성**: {stability}")
            lines.append("")

        return "\n".join(lines)


# ---------------------------------------------------------------------------
# ModuleTimer 클래스
# ---------------------------------------------------------------------------


class ModuleTimer:
    """개별 모듈의 실행 시간을 측정한다.

    슬라이딩 윈도우 방식으로 실행 시간을 추적하고,
    평균/최대/p95/p99 통계를 계산한다.
    CUDA Event 기반 GPU 타이밍을 지원하며,
    CUDA 미설치 환경에서는 CPU 타이밍으로 폴백한다.

    사용 예시::

        timer = ModuleTimer("vision")
        with timer.measure():
            # 비전 처리 로직
            pass
        print(timer.stats)

    Attributes:
        name: 모듈 이름
    """

    def __init__(
        self,
        name: str,
        window_size: int = DEFAULT_WINDOW_SIZE,
        use_cuda: bool | None = None,
    ) -> None:
        """모듈 타이머를 초기화한다.

        Args:
            name: 모듈 이름 (예: "vision", "physics", "render")
            window_size: 슬라이딩 윈도우 크기 (프레임 수, 기본 120)
            use_cuda: CUDA 타이밍 사용 여부 (None이면 자동 감지)
        """
        self.name = name
        self._window_size = max(1, window_size)
        self._times_ms: deque[float] = deque(maxlen=self._window_size)
        self._use_cuda = use_cuda if use_cuda is not None else _HAS_CUDA

        # CPU 타이밍용 임시 변수
        self._start_time: float = 0.0

        logger.debug(
            "ModuleTimer 초기화",
            module=name,
            window_size=self._window_size,
            cuda=self._use_cuda,
        )

    def start(self) -> None:
        """타이밍 측정을 시작한다.

        CUDA 환경에서는 CUDA Event를 기록하고,
        CPU 환경에서는 perf_counter를 사용한다.
        """
        if self._use_cuda and _HAS_CUDA and torch is not None:
            # CUDA Event 기반 타이밍
            self._cuda_start = torch.cuda.Event(enable_timing=True)
            self._cuda_end = torch.cuda.Event(enable_timing=True)
            self._cuda_start.record()
        else:
            # CPU 타이밍 (perf_counter_ns)
            self._start_time = time.perf_counter()

    def stop(self) -> float:
        """타이밍 측정을 종료하고 경과 시간을 반환한다.

        Returns:
            경과 시간 (ms)
        """
        if self._use_cuda and _HAS_CUDA and torch is not None:
            self._cuda_end.record()
            torch.cuda.synchronize()
            elapsed_ms = self._cuda_start.elapsed_time(self._cuda_end)
        else:
            elapsed_ms = (time.perf_counter() - self._start_time) * 1000.0

        self._times_ms.append(elapsed_ms)
        return elapsed_ms

    @contextmanager
    def measure(self) -> Generator[None, None, None]:
        """컨텍스트 매니저로 실행 시간을 측정한다.

        사용 예시::

            with timer.measure():
                # 측정할 코드
                pass

        Yields:
            None
        """
        self.start()
        try:
            yield
        finally:
            self.stop()

    def record(self, elapsed_ms: float) -> None:
        """수동으로 측정값을 기록한다.

        외부에서 측정된 시간을 직접 기록할 때 사용한다.

        Args:
            elapsed_ms: 경과 시간 (ms)
        """
        self._times_ms.append(elapsed_ms)

    @property
    def stats(self) -> ModuleStats:
        """현재 슬라이딩 윈도우의 통계를 반환한다.

        데이터가 없으면 모든 값이 0.0인 통계를 반환한다.

        Returns:
            ModuleStats: 평균, 최대, p95, p99, 측정 횟수
        """
        count = len(self._times_ms)
        if count == 0:
            return ModuleStats(
                mean_ms=0.0,
                max_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                count=0,
            )

        sorted_times = sorted(self._times_ms)
        mean_ms = sum(sorted_times) / count
        max_ms = sorted_times[-1]
        p95_ms = self._percentile(sorted_times, 0.95)
        p99_ms = self._percentile(sorted_times, 0.99)

        return ModuleStats(
            mean_ms=mean_ms,
            max_ms=max_ms,
            p95_ms=p95_ms,
            p99_ms=p99_ms,
            count=count,
        )

    @property
    def count(self) -> int:
        """현재 윈도우 내 측정 횟수를 반환한다."""
        return len(self._times_ms)

    @property
    def mean_ms(self) -> float:
        """현재 윈도우의 평균 시간(ms)을 반환한다."""
        if not self._times_ms:
            return 0.0
        return sum(self._times_ms) / len(self._times_ms)

    def reset(self) -> None:
        """측정 데이터를 초기화한다."""
        self._times_ms.clear()

    @staticmethod
    def _percentile(sorted_data: list[float], p: float) -> float:
        """정렬된 데이터에서 백분위수를 계산한다.

        선형 보간을 사용하여 정확한 백분위수를 반환한다.

        Args:
            sorted_data: 오름차순 정렬된 데이터 리스트
            p: 백분위수 (0.0~1.0)

        Returns:
            지정된 백분위수 값
        """
        n = len(sorted_data)
        if n == 0:
            return 0.0
        if n == 1:
            return sorted_data[0]

        # 선형 보간 방식
        k = (n - 1) * p
        floor_k = int(math.floor(k))
        ceil_k = min(floor_k + 1, n - 1)
        fraction = k - floor_k

        return sorted_data[floor_k] + fraction * (sorted_data[ceil_k] - sorted_data[floor_k])


# ---------------------------------------------------------------------------
# PipelineProfiler 클래스
# ---------------------------------------------------------------------------


class PipelineProfiler:
    """전체 파이프라인 프로파일링 오케스트레이터.

    파이프라인의 각 모듈(vision, physics, render, display 등)의
    실행 시간을 추적하고, 프레임 단위로 FPS를 계산한다.
    병목을 자동 식별하고 최적화 제안을 생성한다.

    사용 예시::

        profiler = PipelineProfiler()
        profiler.frame_start()

        with profiler.timer("vision"):
            vision_pipeline()

        with profiler.timer("physics"):
            physics_step()

        profiler.frame_end()

        print(profiler.current_fps)
        print(profiler.get_bottlenecks())

    Attributes:
        target_fps: 목표 FPS
    """

    def __init__(
        self,
        target_fps: float = DEFAULT_TARGET_FPS,
        window_size: int = DEFAULT_WINDOW_SIZE,
        fps_window: int = DEFAULT_FPS_WINDOW,
    ) -> None:
        """프로파일러를 초기화한다.

        Args:
            target_fps: 목표 FPS (기본 20.0)
            window_size: 모듈 타이머의 슬라이딩 윈도우 크기 (기본 120)
            fps_window: FPS 계산용 슬라이딩 윈도우 크기 (기본 60)
        """
        self.target_fps = target_fps
        self._window_size = window_size
        self._fps_window = fps_window

        # 모듈별 타이머
        self._timers: dict[str, ModuleTimer] = {}

        # 프레임 시간 슬라이딩 윈도우 (FPS 계산용)
        self._frame_times_ms: deque[float] = deque(maxlen=fps_window)

        # 현재 프레임 타이밍
        self._frame_start_time: float = 0.0
        self._frame_module_times: dict[str, float] = {}

        # 프레임 카운트
        self._frame_count: int = 0

        logger.info(
            "PipelineProfiler 초기화",
            target_fps=target_fps,
            window_size=window_size,
            fps_window=fps_window,
        )

    def _get_or_create_timer(self, module_name: str) -> ModuleTimer:
        """모듈 타이머를 가져오거나 새로 생성한다.

        Args:
            module_name: 모듈 이름

        Returns:
            해당 모듈의 ModuleTimer 인스턴스
        """
        if module_name not in self._timers:
            self._timers[module_name] = ModuleTimer(
                name=module_name,
                window_size=self._window_size,
            )
        return self._timers[module_name]

    @contextmanager
    def timer(self, module_name: str) -> Generator[None, None, None]:
        """모듈별 타이밍을 컨텍스트 매니저로 측정한다.

        Args:
            module_name: 모듈 이름 (예: "vision", "physics")

        Yields:
            None
        """
        mod_timer = self._get_or_create_timer(module_name)
        mod_timer.start()
        try:
            yield
        finally:
            elapsed = mod_timer.stop()
            self._frame_module_times[module_name] = elapsed

    def record_module(self, module_name: str, elapsed_ms: float) -> None:
        """외부에서 측정된 모듈 시간을 기록한다.

        Args:
            module_name: 모듈 이름
            elapsed_ms: 경과 시간 (ms)
        """
        mod_timer = self._get_or_create_timer(module_name)
        mod_timer.record(elapsed_ms)
        self._frame_module_times[module_name] = elapsed_ms

    def frame_start(self) -> None:
        """프레임 타이밍 측정을 시작한다."""
        self._frame_start_time = time.perf_counter()
        self._frame_module_times.clear()

    def frame_end(self) -> float:
        """프레임 타이밍 측정을 종료하고 프레임 시간을 반환한다.

        Returns:
            프레임 소요 시간 (ms)
        """
        elapsed_ms = (time.perf_counter() - self._frame_start_time) * 1000.0
        self._frame_times_ms.append(elapsed_ms)
        self._frame_count += 1
        return elapsed_ms

    def record_frame_time(self, frame_time_ms: float) -> None:
        """외부에서 측정된 프레임 시간을 기록한다.

        Args:
            frame_time_ms: 프레임 소요 시간 (ms)
        """
        self._frame_times_ms.append(frame_time_ms)
        self._frame_count += 1

    @property
    def current_fps(self) -> float:
        """현재 FPS를 반환한다.

        슬라이딩 윈도우 내 프레임 시간의 평균으로 계산한다.
        데이터가 없으면 0.0을 반환한다.

        Returns:
            현재 FPS
        """
        if not self._frame_times_ms:
            return 0.0

        avg_frame_ms = sum(self._frame_times_ms) / len(self._frame_times_ms)
        if avg_frame_ms <= 0:
            return 0.0

        return 1000.0 / avg_frame_ms

    @property
    def frame_count(self) -> int:
        """총 프레임 수를 반환한다."""
        return self._frame_count

    def get_module_stats(self, module_name: str) -> ModuleStats:
        """특정 모듈의 통계를 반환한다.

        Args:
            module_name: 모듈 이름

        Returns:
            해당 모듈의 실행 시간 통계
        """
        if module_name not in self._timers:
            return ModuleStats(
                mean_ms=0.0,
                max_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                count=0,
            )
        return self._timers[module_name].stats

    def get_all_module_stats(self) -> dict[str, ModuleStats]:
        """모든 모듈의 통계를 반환한다.

        Returns:
            모듈 이름 → ModuleStats 딕셔너리
        """
        return {name: timer.stats for name, timer in self._timers.items()}

    def get_bottlenecks(self) -> list[str]:
        """병목 모듈을 식별한다.

        전체 프레임 시간의 40% 이상을 차지하는 모듈을 병목으로 식별한다.
        프레임 시간 데이터가 없으면 빈 리스트를 반환한다.

        Returns:
            병목 모듈 이름 리스트 (비율이 높은 순)
        """
        if not self._frame_times_ms:
            return []

        avg_frame_ms = sum(self._frame_times_ms) / len(self._frame_times_ms)
        if avg_frame_ms <= 0:
            return []

        bottlenecks: list[tuple[str, float]] = []
        for name, timer in self._timers.items():
            stats = timer.stats
            if stats.count == 0:
                continue
            ratio = stats.mean_ms / avg_frame_ms
            if ratio >= BOTTLENECK_THRESHOLD:
                bottlenecks.append((name, ratio))

        # 비율이 높은 순으로 정렬
        bottlenecks.sort(key=lambda x: x[1], reverse=True)
        return [name for name, _ in bottlenecks]

    def get_optimization_suggestions(self) -> list[str]:
        """병목 모듈에 기반한 최적화 제안을 생성한다.

        알려진 모듈(vision, physics, render, display)에 대해
        사전 정의된 최적화 제안을 반환한다. 알려지지 않은 모듈에는
        일반적인 최적화 제안을 생성한다.

        Returns:
            최적화 제안 문자열 리스트
        """
        bottlenecks = self.get_bottlenecks()
        suggestions: list[str] = []

        for module_name in bottlenecks:
            if module_name in _OPTIMIZATION_SUGGESTIONS:
                suggestions.append(
                    f"{module_name}: {_OPTIMIZATION_SUGGESTIONS[module_name]}"
                )
            else:
                suggestions.append(
                    f"{module_name}: 해당 모듈의 연산 복잡도 축소 또는 비동기 처리 권장"
                )

        return suggestions

    def is_target_met(self, target_fps: float | None = None) -> bool:
        """FPS 목표 달성 여부를 판단한다.

        Args:
            target_fps: 목표 FPS (None이면 초기화 시 설정값 사용)

        Returns:
            목표 달성 여부
        """
        fps_target = target_fps if target_fps is not None else self.target_fps
        return self.current_fps >= fps_target

    def has_gpu_sync_overhead(self) -> bool:
        """GPU 동기화 오버헤드를 감지한다.

        전체 프레임 시간 > 모듈 시간 합계 * 1.2 이면 오버헤드 존재로 판단한다.

        Returns:
            GPU 동기화 오버헤드 존재 여부
        """
        if not self._frame_times_ms:
            return False

        avg_frame_ms = sum(self._frame_times_ms) / len(self._frame_times_ms)

        # 모듈 합계 계산
        module_total_ms = 0.0
        for timer in self._timers.values():
            stats = timer.stats
            if stats.count > 0:
                module_total_ms += stats.mean_ms

        if module_total_ms <= 0:
            return False

        return avg_frame_ms > module_total_ms * GPU_SYNC_OVERHEAD_FACTOR

    def generate_report(
        self, jitter_analyzer: FrameJitterAnalyzer | None = None,
    ) -> ProfilingReport:
        """프로파일링 보고서를 생성한다.

        Args:
            jitter_analyzer: 지터 분석기 (None이면 프레임 시간으로 자동 생성)

        Returns:
            ProfilingReport: 전체 프로파일링 결과
        """
        modules = self.get_all_module_stats()
        bottlenecks = self.get_bottlenecks()
        suggestions = self.get_optimization_suggestions()

        jitter_report: JitterReport | None = None
        if jitter_analyzer is not None:
            jitter_report = jitter_analyzer.analyze()
        elif self._frame_times_ms:
            analyzer = FrameJitterAnalyzer()
            for ft in self._frame_times_ms:
                analyzer.record(ft)
            jitter_report = analyzer.analyze()

        return ProfilingReport(
            modules=modules,
            fps=self.current_fps,
            bottlenecks=bottlenecks,
            suggestions=suggestions,
            jitter=jitter_report,
            target_met=self.is_target_met(),
            gpu_sync_overhead=self.has_gpu_sync_overhead(),
        )

    def reset(self) -> None:
        """프로파일러 상태를 초기화한다."""
        self._timers.clear()
        self._frame_times_ms.clear()
        self._frame_module_times.clear()
        self._frame_count = 0

        logger.info("PipelineProfiler 리셋")


# ---------------------------------------------------------------------------
# FrameJitterAnalyzer 클래스
# ---------------------------------------------------------------------------


class FrameJitterAnalyzer:
    """연속 프레임 시간의 변동성을 분석한다.

    변동계수(CV)와 스파이크 비율을 계산하여
    프레임 타이밍의 안정성을 판정한다.

    안정성 기준:
        - CV(변동계수) < 0.3
        - 스파이크 비율 < 5% (평균의 2배 초과 프레임)

    사용 예시::

        analyzer = FrameJitterAnalyzer()
        for frame_time in frame_times:
            analyzer.record(frame_time)
        report = analyzer.analyze()
        print(f"CV: {report.cv}, 안정: {report.is_stable}")
    """

    def __init__(self, window_size: int = DEFAULT_WINDOW_SIZE) -> None:
        """지터 분석기를 초기화한다.

        Args:
            window_size: 분석 윈도우 크기 (프레임 수, 기본 120)
        """
        self._window_size = max(1, window_size)
        self._frame_times_ms: deque[float] = deque(maxlen=self._window_size)

    def record(self, frame_time_ms: float) -> None:
        """프레임 시간을 기록한다.

        Args:
            frame_time_ms: 프레임 소요 시간 (ms)
        """
        self._frame_times_ms.append(frame_time_ms)

    def analyze(self) -> JitterReport:
        """현재 윈도우의 지터를 분석한다.

        데이터가 2개 미만이면 CV=0, spike_ratio=0, is_stable=True를 반환한다.

        Returns:
            JitterReport: 변동계수, 스파이크 비율, 안정성 판정
        """
        n = len(self._frame_times_ms)
        if n < 2:
            return JitterReport(cv=0.0, spike_ratio=0.0, is_stable=True)

        times = list(self._frame_times_ms)
        mean = sum(times) / n

        if mean <= 0:
            return JitterReport(cv=0.0, spike_ratio=0.0, is_stable=True)

        # 표준편차 계산
        variance = sum((t - mean) ** 2 for t in times) / n
        std_dev = math.sqrt(variance)

        # 변동계수 (CV = 표준편차 / 평균)
        cv = std_dev / mean

        # 스파이크 감지 (평균의 2배 초과)
        spike_threshold = mean * SPIKE_MULTIPLIER
        spike_count = sum(1 for t in times if t > spike_threshold)
        spike_ratio = spike_count / n

        # 안정성 판정
        is_stable = cv < JITTER_CV_THRESHOLD and spike_ratio < JITTER_SPIKE_THRESHOLD

        return JitterReport(
            cv=cv,
            spike_ratio=spike_ratio,
            is_stable=is_stable,
        )

    def reset(self) -> None:
        """분석 데이터를 초기화한다."""
        self._frame_times_ms.clear()

    @property
    def count(self) -> int:
        """기록된 프레임 수를 반환한다."""
        return len(self._frame_times_ms)

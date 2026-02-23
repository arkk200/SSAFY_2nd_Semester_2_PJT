"""파이프라인 프로파일러 단위 테스트 (DATA-030).

ModuleTimer, PipelineProfiler, FrameJitterAnalyzer, ProfilingReport의
동작을 검증하는 테스트 스위트이다.

테스트 항목:
- ModuleTimer: 기본 동작, 슬라이딩 윈도우, 통계 정확성
- PipelineProfiler: 모듈별 추적, FPS 계산, 병목 식별, 최적화 제안
- FrameJitterAnalyzer: CV 계산, 스파이크 감지, 안정성 판단
- ProfilingReport: 생성, JSON 직렬화, 마크다운 변환
- 엣지 케이스: 빈 프로파일러, 단일 프레임, 동일 시간
"""

from __future__ import annotations

import json
import math
import time

import pytest

try:
    from core.profiler import (
        DEFAULT_WINDOW_SIZE,
        JITTER_CV_THRESHOLD,
        FrameJitterAnalyzer,
        JitterReport,
        ModuleStats,
        ModuleTimer,
        PipelineProfiler,
        ProfilingReport,
    )
except ModuleNotFoundError:
    from pipeline.core.profiler import (
        DEFAULT_WINDOW_SIZE,
        JITTER_CV_THRESHOLD,
        FrameJitterAnalyzer,
        JitterReport,
        ModuleStats,
        ModuleTimer,
        PipelineProfiler,
        ProfilingReport,
    )


# ===========================================================================
# 픽스처
# ===========================================================================


@pytest.fixture()
def module_timer() -> ModuleTimer:
    """기본 ModuleTimer 인스턴스를 생성한다."""
    return ModuleTimer("test_module", use_cuda=False)


@pytest.fixture()
def profiler() -> PipelineProfiler:
    """기본 PipelineProfiler 인스턴스를 생성한다."""
    return PipelineProfiler(target_fps=20.0)


@pytest.fixture()
def jitter_analyzer() -> FrameJitterAnalyzer:
    """기본 FrameJitterAnalyzer 인스턴스를 생성한다."""
    return FrameJitterAnalyzer()


# ===========================================================================
# ModuleTimer 테스트
# ===========================================================================


class TestModuleTimer:
    """ModuleTimer 테스트 스위트."""

    def test_초기_상태_통계가_0이다(self, module_timer: ModuleTimer) -> None:
        """초기 생성 시 모든 통계가 0이어야 한다."""
        stats = module_timer.stats
        assert stats.mean_ms == 0.0
        assert stats.max_ms == 0.0
        assert stats.p95_ms == 0.0
        assert stats.p99_ms == 0.0
        assert stats.count == 0

    def test_수동_기록이_통계에_반영된다(self, module_timer: ModuleTimer) -> None:
        """record()로 기록한 값이 통계에 반영되어야 한다."""
        module_timer.record(10.0)
        module_timer.record(20.0)
        module_timer.record(30.0)

        stats = module_timer.stats
        assert stats.count == 3
        assert stats.mean_ms == pytest.approx(20.0)
        assert stats.max_ms == pytest.approx(30.0)

    def test_start_stop_시간이_기록된다(self, module_timer: ModuleTimer) -> None:
        """start()/stop()으로 실제 시간이 기록되어야 한다."""
        module_timer.start()
        # 최소한의 대기
        time.sleep(0.001)
        elapsed = module_timer.stop()

        assert elapsed > 0
        assert module_timer.count == 1

    def test_컨텍스트_매니저_측정(self, module_timer: ModuleTimer) -> None:
        """measure() 컨텍스트 매니저로 측정이 기록되어야 한다."""
        with module_timer.measure():
            time.sleep(0.001)

        assert module_timer.count == 1
        assert module_timer.stats.mean_ms > 0

    def test_슬라이딩_윈도우_크기_제한(self) -> None:
        """윈도우 크기를 초과하면 오래된 데이터가 제거되어야 한다."""
        timer = ModuleTimer("test", window_size=5, use_cuda=False)

        for i in range(10):
            timer.record(float(i))

        # 윈도우 크기가 5이므로 마지막 5개만 남아야 한다
        assert timer.count == 5
        stats = timer.stats
        # 5, 6, 7, 8, 9 → 평균 = 7.0
        assert stats.mean_ms == pytest.approx(7.0)

    def test_120프레임_슬라이딩_윈도우(self) -> None:
        """기본 120프레임 윈도우가 정확히 동작해야 한다."""
        timer = ModuleTimer("test", window_size=DEFAULT_WINDOW_SIZE, use_cuda=False)

        # 150회 기록 → 최근 120개만 유지
        for i in range(150):
            timer.record(float(i))

        assert timer.count == DEFAULT_WINDOW_SIZE
        # 30 ~ 149의 평균 = (30 + 149) / 2 = 89.5
        expected_mean = (30 + 149) / 2
        assert timer.stats.mean_ms == pytest.approx(expected_mean)

    def test_mean_ms_프로퍼티(self, module_timer: ModuleTimer) -> None:
        """mean_ms 프로퍼티가 올바른 값을 반환해야 한다."""
        module_timer.record(10.0)
        module_timer.record(20.0)
        module_timer.record(30.0)

        assert module_timer.mean_ms == pytest.approx(20.0)

    def test_빈_타이머_mean_ms는_0(self, module_timer: ModuleTimer) -> None:
        """데이터가 없을 때 mean_ms는 0.0이어야 한다."""
        assert module_timer.mean_ms == 0.0

    def test_max_ms_계산(self) -> None:
        """최대값이 정확히 계산되어야 한다."""
        timer = ModuleTimer("test", use_cuda=False)
        values = [5.0, 10.0, 3.0, 50.0, 7.0]
        for v in values:
            timer.record(v)

        assert timer.stats.max_ms == pytest.approx(50.0)

    def test_p95_계산(self) -> None:
        """P95 백분위수가 정확히 계산되어야 한다."""
        timer = ModuleTimer("test", use_cuda=False)
        # 1~100까지 기록 → p95 ≈ 95.05
        for i in range(1, 101):
            timer.record(float(i))

        stats = timer.stats
        # p95: 인덱스 (99 * 0.95) = 94.05 → 95 + 0.05 * (96 - 95) = 95.05
        assert stats.p95_ms == pytest.approx(95.05, abs=0.1)

    def test_p99_계산(self) -> None:
        """P99 백분위수가 정확히 계산되어야 한다."""
        timer = ModuleTimer("test", use_cuda=False)
        # 1~100까지 기록
        for i in range(1, 101):
            timer.record(float(i))

        stats = timer.stats
        # p99: 인덱스 (99 * 0.99) = 98.01 → 99 + 0.01 * (100 - 99) = 99.01
        assert stats.p99_ms == pytest.approx(99.01, abs=0.1)

    def test_단일_데이터_p95_p99(self) -> None:
        """단일 데이터에서 p95, p99 모두 해당 값이어야 한다."""
        timer = ModuleTimer("test", use_cuda=False)
        timer.record(42.0)

        stats = timer.stats
        assert stats.p95_ms == pytest.approx(42.0)
        assert stats.p99_ms == pytest.approx(42.0)

    def test_reset_초기화(self, module_timer: ModuleTimer) -> None:
        """reset() 호출 후 데이터가 초기화되어야 한다."""
        module_timer.record(10.0)
        module_timer.record(20.0)
        module_timer.reset()

        assert module_timer.count == 0
        assert module_timer.stats.count == 0

    def test_모듈_이름_저장(self) -> None:
        """모듈 이름이 올바르게 저장되어야 한다."""
        timer = ModuleTimer("vision", use_cuda=False)
        assert timer.name == "vision"

    def test_cuda_비활성화시_cpu_폴백(self) -> None:
        """use_cuda=False 시 CPU 타이밍으로 동작해야 한다."""
        timer = ModuleTimer("test", use_cuda=False)
        with timer.measure():
            time.sleep(0.001)

        assert timer.count == 1
        assert timer.stats.mean_ms > 0


# ===========================================================================
# PipelineProfiler 테스트
# ===========================================================================


class TestPipelineProfiler:
    """PipelineProfiler 테스트 스위트."""

    def test_초기_FPS는_0이다(self, profiler: PipelineProfiler) -> None:
        """초기 생성 시 FPS가 0.0이어야 한다."""
        assert profiler.current_fps == 0.0

    def test_초기_프레임_카운트는_0이다(self, profiler: PipelineProfiler) -> None:
        """초기 생성 시 프레임 카운트가 0이어야 한다."""
        assert profiler.frame_count == 0

    def test_모듈별_타이밍_추적(self, profiler: PipelineProfiler) -> None:
        """record_module()로 모듈별 시간이 추적되어야 한다."""
        profiler.record_module("vision", 15.0)
        profiler.record_module("physics", 10.0)
        profiler.record_module("render", 8.0)

        vision_stats = profiler.get_module_stats("vision")
        physics_stats = profiler.get_module_stats("physics")
        render_stats = profiler.get_module_stats("render")

        assert vision_stats.mean_ms == pytest.approx(15.0)
        assert physics_stats.mean_ms == pytest.approx(10.0)
        assert render_stats.mean_ms == pytest.approx(8.0)

    def test_컨텍스트_매니저_타이밍(self, profiler: PipelineProfiler) -> None:
        """timer() 컨텍스트 매니저로 측정이 기록되어야 한다."""
        with profiler.timer("vision"):
            time.sleep(0.001)

        stats = profiler.get_module_stats("vision")
        assert stats.count == 1
        assert stats.mean_ms > 0

    def test_FPS_계산(self, profiler: PipelineProfiler) -> None:
        """프레임 시간으로 FPS가 정확히 계산되어야 한다."""
        # 50ms 프레임 시간 → 20 FPS
        for _ in range(10):
            profiler.record_frame_time(50.0)

        assert profiler.current_fps == pytest.approx(20.0)

    def test_frame_start_end_FPS(self, profiler: PipelineProfiler) -> None:
        """frame_start/end로 프레임 시간이 기록되어야 한다."""
        profiler.frame_start()
        time.sleep(0.005)
        elapsed = profiler.frame_end()

        assert elapsed > 0
        assert profiler.frame_count == 1
        assert profiler.current_fps > 0

    def test_병목_식별_40퍼센트_이상(self, profiler: PipelineProfiler) -> None:
        """전체 프레임 시간의 40% 이상 차지하면 병목이어야 한다."""
        # 전체 프레임 시간 50ms
        for _ in range(10):
            profiler.record_frame_time(50.0)

        # vision: 25ms (50%) → 병목
        for _ in range(10):
            profiler.record_module("vision", 25.0)

        # physics: 10ms (20%) → 비병목
        for _ in range(10):
            profiler.record_module("physics", 10.0)

        bottlenecks = profiler.get_bottlenecks()
        assert "vision" in bottlenecks
        assert "physics" not in bottlenecks

    def test_병목_없음(self, profiler: PipelineProfiler) -> None:
        """모든 모듈이 40% 미만이면 병목이 없어야 한다."""
        for _ in range(10):
            profiler.record_frame_time(100.0)

        for _ in range(10):
            profiler.record_module("vision", 30.0)
            profiler.record_module("physics", 30.0)
            profiler.record_module("render", 30.0)

        bottlenecks = profiler.get_bottlenecks()
        assert len(bottlenecks) == 0

    def test_다중_병목_식별(self, profiler: PipelineProfiler) -> None:
        """여러 모듈이 40% 이상이면 모두 병목으로 식별해야 한다."""
        for _ in range(10):
            profiler.record_frame_time(40.0)

        # 두 모듈 모두 40% 이상
        for _ in range(10):
            profiler.record_module("vision", 20.0)  # 50%
            profiler.record_module("physics", 18.0)  # 45%

        bottlenecks = profiler.get_bottlenecks()
        assert "vision" in bottlenecks
        assert "physics" in bottlenecks

    def test_vision_병목_최적화_제안(self, profiler: PipelineProfiler) -> None:
        """vision 병목 시 TensorRT 관련 제안이 나와야 한다."""
        for _ in range(10):
            profiler.record_frame_time(50.0)
            profiler.record_module("vision", 25.0)

        suggestions = profiler.get_optimization_suggestions()
        assert any("TensorRT" in s for s in suggestions)

    def test_physics_병목_최적화_제안(self, profiler: PipelineProfiler) -> None:
        """physics 병목 시 서브스텝 관련 제안이 나와야 한다."""
        for _ in range(10):
            profiler.record_frame_time(50.0)
            profiler.record_module("physics", 25.0)

        suggestions = profiler.get_optimization_suggestions()
        assert any("서브스텝" in s for s in suggestions)

    def test_render_병목_최적화_제안(self, profiler: PipelineProfiler) -> None:
        """render 병목 시 렌더 스케일 관련 제안이 나와야 한다."""
        for _ in range(10):
            profiler.record_frame_time(50.0)
            profiler.record_module("render", 25.0)

        suggestions = profiler.get_optimization_suggestions()
        assert any("렌더 스케일" in s for s in suggestions)

    def test_display_병목_최적화_제안(self, profiler: PipelineProfiler) -> None:
        """display 병목 시 디스플레이 동기화 관련 제안이 나와야 한다."""
        for _ in range(10):
            profiler.record_frame_time(50.0)
            profiler.record_module("display", 25.0)

        suggestions = profiler.get_optimization_suggestions()
        assert any("디스플레이 동기화" in s for s in suggestions)

    def test_목표_FPS_달성(self, profiler: PipelineProfiler) -> None:
        """FPS가 목표 이상이면 True를 반환해야 한다."""
        # 50ms → 20 FPS (목표 20 달성)
        for _ in range(10):
            profiler.record_frame_time(50.0)

        assert profiler.is_target_met() is True

    def test_목표_FPS_미달(self, profiler: PipelineProfiler) -> None:
        """FPS가 목표 미만이면 False를 반환해야 한다."""
        # 100ms → 10 FPS (목표 20 미달)
        for _ in range(10):
            profiler.record_frame_time(100.0)

        assert profiler.is_target_met() is False

    def test_커스텀_목표_FPS(self, profiler: PipelineProfiler) -> None:
        """is_target_met에 커스텀 목표를 전달할 수 있어야 한다."""
        for _ in range(10):
            profiler.record_frame_time(50.0)  # 20 FPS

        assert profiler.is_target_met(target_fps=15.0) is True
        assert profiler.is_target_met(target_fps=25.0) is False

    def test_GPU_동기화_오버헤드_감지(self, profiler: PipelineProfiler) -> None:
        """프레임 시간 > 모듈 합계 * 1.2이면 오버헤드를 감지해야 한다."""
        # 모듈 합계: 30ms, 프레임 시간: 40ms → 40 > 30 * 1.2 = 36
        for _ in range(10):
            profiler.record_frame_time(40.0)
            profiler.record_module("vision", 15.0)
            profiler.record_module("physics", 15.0)

        assert profiler.has_gpu_sync_overhead() is True

    def test_GPU_동기화_오버헤드_없음(self, profiler: PipelineProfiler) -> None:
        """오버헤드가 없으면 False를 반환해야 한다."""
        # 모듈 합계: 30ms, 프레임 시간: 32ms → 32 <= 30 * 1.2 = 36
        for _ in range(10):
            profiler.record_frame_time(32.0)
            profiler.record_module("vision", 15.0)
            profiler.record_module("physics", 15.0)

        assert profiler.has_gpu_sync_overhead() is False

    def test_존재하지_않는_모듈_통계(self, profiler: PipelineProfiler) -> None:
        """등록되지 않은 모듈의 통계는 빈 값이어야 한다."""
        stats = profiler.get_module_stats("unknown")
        assert stats.count == 0
        assert stats.mean_ms == 0.0

    def test_모든_모듈_통계_조회(self, profiler: PipelineProfiler) -> None:
        """get_all_module_stats가 모든 모듈을 반환해야 한다."""
        profiler.record_module("vision", 10.0)
        profiler.record_module("physics", 8.0)

        all_stats = profiler.get_all_module_stats()
        assert "vision" in all_stats
        assert "physics" in all_stats

    def test_reset_초기화(self, profiler: PipelineProfiler) -> None:
        """reset() 호출 후 모든 상태가 초기화되어야 한다."""
        profiler.record_module("vision", 10.0)
        profiler.record_frame_time(50.0)
        profiler.reset()

        assert profiler.frame_count == 0
        assert profiler.current_fps == 0.0
        assert len(profiler.get_all_module_stats()) == 0

    def test_빈_프로파일러_병목_없음(self, profiler: PipelineProfiler) -> None:
        """데이터가 없으면 병목이 없어야 한다."""
        assert profiler.get_bottlenecks() == []

    def test_빈_프로파일러_제안_없음(self, profiler: PipelineProfiler) -> None:
        """데이터가 없으면 최적화 제안이 없어야 한다."""
        assert profiler.get_optimization_suggestions() == []

    def test_빈_프로파일러_오버헤드_없음(self, profiler: PipelineProfiler) -> None:
        """데이터가 없으면 오버헤드가 없어야 한다."""
        assert profiler.has_gpu_sync_overhead() is False

    def test_다중_모듈_동시_프로파일링(self, profiler: PipelineProfiler) -> None:
        """여러 모듈을 순차적으로 프로파일링해야 한다."""
        profiler.frame_start()

        with profiler.timer("vision"):
            time.sleep(0.001)

        with profiler.timer("physics"):
            time.sleep(0.001)

        with profiler.timer("render"):
            time.sleep(0.001)

        profiler.frame_end()

        all_stats = profiler.get_all_module_stats()
        assert len(all_stats) == 3
        for name in ("vision", "physics", "render"):
            assert all_stats[name].count == 1
            assert all_stats[name].mean_ms > 0


# ===========================================================================
# FrameJitterAnalyzer 테스트
# ===========================================================================


class TestFrameJitterAnalyzer:
    """FrameJitterAnalyzer 테스트 스위트."""

    def test_빈_분석기_안정(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """데이터가 없으면 안정으로 판정해야 한다."""
        report = jitter_analyzer.analyze()
        assert report.is_stable is True
        assert report.cv == 0.0
        assert report.spike_ratio == 0.0

    def test_단일_데이터_안정(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """데이터가 1개면 안정으로 판정해야 한다."""
        jitter_analyzer.record(30.0)
        report = jitter_analyzer.analyze()
        assert report.is_stable is True

    def test_일정한_프레임_시간_CV_0(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """모든 프레임이 동일하면 CV가 0이어야 한다."""
        for _ in range(20):
            jitter_analyzer.record(33.3)

        report = jitter_analyzer.analyze()
        assert report.cv == pytest.approx(0.0, abs=1e-6)
        assert report.is_stable is True

    def test_낮은_변동_안정_판정(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """변동이 작으면 안정으로 판정해야 한다."""
        times = [30.0, 31.0, 29.0, 30.0, 32.0, 30.5, 29.5, 31.5, 30.0, 28.5]
        for t in times:
            jitter_analyzer.record(t)

        report = jitter_analyzer.analyze()
        assert report.cv < JITTER_CV_THRESHOLD
        assert report.is_stable is True

    def test_높은_변동_불안정_판정(self) -> None:
        """변동이 크면 불안정으로 판정해야 한다."""
        analyzer = FrameJitterAnalyzer()
        # 큰 변동: 10ms ~ 90ms
        times = [10.0, 90.0, 10.0, 90.0, 10.0, 90.0, 10.0, 90.0, 10.0, 90.0]
        for t in times:
            analyzer.record(t)

        report = analyzer.analyze()
        assert report.cv > JITTER_CV_THRESHOLD
        assert report.is_stable is False

    def test_스파이크_감지(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """평균의 2배 초과 프레임이 있으면 스파이크로 감지해야 한다."""
        # 평균 약 30ms, 90ms는 평균의 3배 → 스파이크
        times = [30.0, 30.0, 90.0, 30.0, 30.0]
        for t in times:
            jitter_analyzer.record(t)

        report = jitter_analyzer.analyze()
        # 평균 = 42, 90 > 42 * 2 = 84 → 스파이크
        assert report.spike_ratio > 0

    def test_스파이크_없음(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """스파이크가 없으면 비율이 0이어야 한다."""
        times = [30.0, 31.0, 29.0, 30.0, 32.0]
        for t in times:
            jitter_analyzer.record(t)

        report = jitter_analyzer.analyze()
        assert report.spike_ratio == 0.0

    def test_CV_정확성(self) -> None:
        """CV(변동계수)가 수학적으로 정확해야 한다."""
        analyzer = FrameJitterAnalyzer()
        times = [10.0, 20.0, 30.0, 40.0, 50.0]
        for t in times:
            analyzer.record(t)

        report = analyzer.analyze()

        # 수동 계산: 평균 = 30, 분산 = 200, 표준편차 ≈ 14.14, CV ≈ 0.4714
        expected_mean = 30.0
        expected_var = sum((t - expected_mean) ** 2 for t in times) / len(times)
        expected_cv = math.sqrt(expected_var) / expected_mean

        assert report.cv == pytest.approx(expected_cv, abs=1e-4)

    def test_reset_초기화(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """reset() 호출 후 데이터가 초기화되어야 한다."""
        jitter_analyzer.record(30.0)
        jitter_analyzer.reset()

        assert jitter_analyzer.count == 0

    def test_count_프로퍼티(self, jitter_analyzer: FrameJitterAnalyzer) -> None:
        """count가 기록된 수를 반환해야 한다."""
        jitter_analyzer.record(10.0)
        jitter_analyzer.record(20.0)
        assert jitter_analyzer.count == 2


# ===========================================================================
# ProfilingReport 테스트
# ===========================================================================


class TestProfilingReport:
    """ProfilingReport 테스트 스위트."""

    def test_기본_보고서_생성(self) -> None:
        """기본 값으로 보고서가 생성되어야 한다."""
        report = ProfilingReport()
        assert report.fps == 0.0
        assert report.modules == {}
        assert report.bottlenecks == []
        assert report.suggestions == []
        assert report.target_met is False
        assert report.gpu_sync_overhead is False

    def test_to_dict_JSON_직렬화(self) -> None:
        """to_dict()가 유효한 딕셔너리를 반환해야 한다."""
        report = ProfilingReport(
            modules={
                "vision": ModuleStats(
                    mean_ms=15.0, max_ms=20.0, p95_ms=18.0, p99_ms=19.5, count=100
                ),
                "physics": ModuleStats(
                    mean_ms=10.0, max_ms=12.0, p95_ms=11.5, p99_ms=11.9, count=100
                ),
            },
            fps=25.0,
            bottlenecks=["vision"],
            suggestions=["vision: TensorRT FP16 적용 또는 입력 해상도 축소 권장"],
            jitter=JitterReport(cv=0.1, spike_ratio=0.02, is_stable=True),
            target_met=True,
            gpu_sync_overhead=False,
        )

        d = report.to_dict()
        assert "modules" in d
        assert "fps" in d
        assert "bottlenecks" in d
        assert "suggestions" in d
        assert "jitter" in d
        assert "target_met" in d
        assert "gpu_sync_overhead" in d

    def test_to_dict_값_정확성(self) -> None:
        """to_dict()의 값이 정확해야 한다."""
        stats = ModuleStats(mean_ms=15.123, max_ms=20.456, p95_ms=18.0, p99_ms=19.5, count=50)
        report = ProfilingReport(
            modules={"vision": stats},
            fps=25.5,
            target_met=True,
        )

        d = report.to_dict()
        assert d["fps"] == 25.5
        assert d["target_met"] is True
        assert d["modules"]["vision"]["mean_ms"] == 15.123
        assert d["modules"]["vision"]["count"] == 50

    def test_to_dict_JSON_파싱_가능(self) -> None:
        """to_dict() 결과를 JSON으로 직렬화할 수 있어야 한다."""
        report = ProfilingReport(
            modules={
                "vision": ModuleStats(
                    mean_ms=15.0, max_ms=20.0, p95_ms=18.0, p99_ms=19.5, count=100
                ),
            },
            fps=25.0,
            bottlenecks=["vision"],
            jitter=JitterReport(cv=0.1, spike_ratio=0.02, is_stable=True),
        )

        # JSON 직렬화가 에러 없이 되어야 한다
        json_str = json.dumps(report.to_dict(), ensure_ascii=False)
        parsed = json.loads(json_str)
        assert parsed["fps"] == 25.0
        assert "vision" in parsed["modules"]

    def test_to_json_문자열(self) -> None:
        """to_json()이 유효한 JSON 문자열을 반환해야 한다."""
        report = ProfilingReport(fps=20.0, target_met=True)
        json_str = report.to_json()
        parsed = json.loads(json_str)
        assert parsed["fps"] == 20.0

    def test_to_dict_jitter_없을때_None(self) -> None:
        """jitter가 None이면 딕셔너리에서도 None이어야 한다."""
        report = ProfilingReport()
        d = report.to_dict()
        assert d["jitter"] is None

    def test_마크다운_보고서_생성(self) -> None:
        """to_markdown()이 마크다운 형식의 문자열을 반환해야 한다."""
        report = ProfilingReport(
            modules={
                "vision": ModuleStats(
                    mean_ms=15.0, max_ms=20.0, p95_ms=18.0, p99_ms=19.5, count=100
                ),
            },
            fps=25.0,
            bottlenecks=["vision"],
            suggestions=["vision: TensorRT FP16 적용 또는 입력 해상도 축소 권장"],
            jitter=JitterReport(cv=0.1, spike_ratio=0.02, is_stable=True),
            target_met=True,
        )

        md = report.to_markdown()
        assert "# 파이프라인 프로파일링 보고서" in md
        assert "vision" in md
        assert "병목" in md
        assert "TensorRT" in md

    def test_마크다운_모듈_테이블_포함(self) -> None:
        """마크다운에 모듈별 통계 테이블이 포함되어야 한다."""
        report = ProfilingReport(
            modules={
                "vision": ModuleStats(
                    mean_ms=15.0, max_ms=20.0, p95_ms=18.0, p99_ms=19.5, count=100
                ),
                "physics": ModuleStats(
                    mean_ms=10.0, max_ms=12.0, p95_ms=11.5, p99_ms=11.9, count=100
                ),
            },
        )

        md = report.to_markdown()
        assert "| 모듈" in md
        assert "평균(ms)" in md
        assert "vision" in md
        assert "physics" in md

    def test_마크다운_빈_보고서(self) -> None:
        """빈 보고서도 마크다운을 생성할 수 있어야 한다."""
        report = ProfilingReport()
        md = report.to_markdown()
        assert "# 파이프라인 프로파일링 보고서" in md

    def test_마크다운_지터_섹션(self) -> None:
        """지터 분석 결과가 마크다운에 포함되어야 한다."""
        report = ProfilingReport(
            jitter=JitterReport(cv=0.15, spike_ratio=0.03, is_stable=True),
        )

        md = report.to_markdown()
        assert "프레임 지터 분석" in md
        assert "변동계수" in md


# ===========================================================================
# 통합 테스트 (PipelineProfiler + Report)
# ===========================================================================


class TestProfilingIntegration:
    """프로파일러 통합 테스트 스위트."""

    def test_generate_report_전체_흐름(self) -> None:
        """프로파일링 → 보고서 생성 전체 흐름을 검증한다."""
        profiler = PipelineProfiler(target_fps=20.0)

        # 10 프레임 시뮬레이션
        for _ in range(10):
            profiler.record_frame_time(50.0)  # 20 FPS
            profiler.record_module("vision", 25.0)
            profiler.record_module("physics", 10.0)
            profiler.record_module("render", 8.0)

        report = profiler.generate_report()

        assert report.fps == pytest.approx(20.0)
        assert report.target_met is True
        assert "vision" in report.bottlenecks
        assert len(report.suggestions) > 0
        assert report.modules["vision"].count == 10

    def test_generate_report_지터_자동_생성(self) -> None:
        """보고서 생성 시 지터가 자동으로 분석되어야 한다."""
        profiler = PipelineProfiler()

        for _ in range(10):
            profiler.record_frame_time(50.0)

        report = profiler.generate_report()
        assert report.jitter is not None
        assert report.jitter.cv == pytest.approx(0.0, abs=1e-6)

    def test_generate_report_커스텀_지터(self) -> None:
        """외부 FrameJitterAnalyzer를 전달하면 해당 결과를 사용해야 한다."""
        profiler = PipelineProfiler()
        profiler.record_frame_time(50.0)

        analyzer = FrameJitterAnalyzer()
        analyzer.record(30.0)
        analyzer.record(90.0)
        analyzer.record(30.0)

        report = profiler.generate_report(jitter_analyzer=analyzer)
        assert report.jitter is not None
        assert report.jitter.cv > 0

    def test_보고서_JSON_왕복_변환(self) -> None:
        """보고서 → JSON → 딕셔너리 왕복 변환이 가능해야 한다."""
        profiler = PipelineProfiler(target_fps=20.0)

        for _ in range(5):
            profiler.record_frame_time(40.0)
            profiler.record_module("vision", 15.0)

        report = profiler.generate_report()
        json_str = report.to_json()
        parsed = json.loads(json_str)

        assert parsed["fps"] == pytest.approx(25.0)
        assert "vision" in parsed["modules"]

    def test_모든_모듈_동일_시간(self) -> None:
        """모든 모듈의 시간이 동일하면 병목이 없어야 한다 (각각 33%)."""
        profiler = PipelineProfiler()

        for _ in range(10):
            profiler.record_frame_time(30.0)
            profiler.record_module("vision", 10.0)
            profiler.record_module("physics", 10.0)
            profiler.record_module("render", 10.0)

        # 각 모듈 10/30 = 33.3% < 40%
        bottlenecks = profiler.get_bottlenecks()
        assert len(bottlenecks) == 0


# ===========================================================================
# 엣지 케이스 테스트
# ===========================================================================


class TestEdgeCases:
    """엣지 케이스 테스트 스위트."""

    def test_단일_프레임_프로파일링(self) -> None:
        """단일 프레임도 프로파일링이 가능해야 한다."""
        profiler = PipelineProfiler()
        profiler.record_frame_time(50.0)
        profiler.record_module("vision", 25.0)

        assert profiler.current_fps == pytest.approx(20.0)
        assert profiler.get_module_stats("vision").count == 1

    def test_매우_빠른_프레임_높은_FPS(self) -> None:
        """매우 빠른 프레임 시간에서도 FPS가 정확해야 한다."""
        profiler = PipelineProfiler()

        for _ in range(10):
            profiler.record_frame_time(1.0)  # 1ms → 1000 FPS

        assert profiler.current_fps == pytest.approx(1000.0)

    def test_매우_느린_프레임_낮은_FPS(self) -> None:
        """매우 느린 프레임 시간에서도 FPS가 정확해야 한다."""
        profiler = PipelineProfiler()

        for _ in range(10):
            profiler.record_frame_time(1000.0)  # 1000ms → 1 FPS

        assert profiler.current_fps == pytest.approx(1.0)

    def test_윈도우_크기_1(self) -> None:
        """윈도우 크기가 1인 ModuleTimer도 동작해야 한다."""
        timer = ModuleTimer("test", window_size=1, use_cuda=False)
        timer.record(10.0)
        timer.record(20.0)

        assert timer.count == 1
        assert timer.stats.mean_ms == pytest.approx(20.0)

    def test_ModuleStats_frozen_dataclass(self) -> None:
        """ModuleStats는 frozen이어서 수정이 불가해야 한다."""
        stats = ModuleStats(mean_ms=10.0, max_ms=20.0, p95_ms=18.0, p99_ms=19.5, count=100)
        with pytest.raises(AttributeError):
            stats.mean_ms = 15.0  # type: ignore[misc]

    def test_JitterReport_frozen_dataclass(self) -> None:
        """JitterReport는 frozen이어서 수정이 불가해야 한다."""
        report = JitterReport(cv=0.1, spike_ratio=0.02, is_stable=True)
        with pytest.raises(AttributeError):
            report.cv = 0.2  # type: ignore[misc]

    def test_알수없는_모듈_병목_최적화_제안(self) -> None:
        """알려지지 않은 모듈이 병목이면 일반 제안이 나와야 한다."""
        profiler = PipelineProfiler()

        for _ in range(10):
            profiler.record_frame_time(50.0)
            profiler.record_module("custom_module", 25.0)

        suggestions = profiler.get_optimization_suggestions()
        assert len(suggestions) > 0
        assert any("연산 복잡도" in s for s in suggestions)

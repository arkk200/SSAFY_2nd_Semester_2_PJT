# 파이프라인 프로파일링 및 최적화 보고서 (W6)

> DATA-030: 파이프라인 프로파일링 + 병목 해결
> 작성일: 2026-02-23

## 1. 프로파일링 방법론

### 1.1 CPU 프로파일링 (py-spy)

[py-spy](https://github.com/benfred/py-spy)를 사용하여 Python 레벨의 CPU 프로파일링을 수행한다.
GIL 영향과 Python 함수 호출 오버헤드를 분석하는 데 적합하다.

```bash
# 실시간 top 뷰
py-spy top --pid <PID>

# 플레임 그래프 생성
py-spy record -o profile.svg --pid <PID> --duration 30

# 파이프라인 앱과 함께 실행
py-spy record -o profile.svg -- uv run python app.py
```

**분석 포인트:**
- GIL 경합 구간 (멀티스레드 환경)
- Python → C 확장 호출 오버헤드
- 메모리 할당/해제 핫스팟
- 직렬화/역직렬화 비용

### 1.2 GPU 프로파일링 (NVIDIA Nsight Systems)

NVIDIA Nsight Systems으로 GPU 커널 실행 타임라인을 분석한다.
CUDA 스트림 간 오버래핑, 메모리 전송, 동기화 대기를 시각화한다.

```bash
# GPU 타임라인 캡처
nsys profile --trace=cuda,nvtx --output=pipeline_trace uv run python app.py

# 보고서 확인
nsys stats pipeline_trace.nsys-rep
```

**분석 포인트:**
- CUDA 커널 실행 시간 및 점유율
- 스트림 간 오버래핑 효율
- CPU-GPU 메모리 전송 (H2D/D2H)
- 동기화 대기 (cudaDeviceSynchronize, cudaStreamSynchronize)
- CUDA 이벤트 기반 의존성 오버헤드

### 1.3 애플리케이션 프로파일링 (core/profiler.py)

내장 프로파일러 모듈로 런타임 중 모듈별 성능을 실시간 추적한다.

```python
from core.profiler import PipelineProfiler

profiler = PipelineProfiler(target_fps=20.0)

# 프레임 루프 내
profiler.frame_start()

with profiler.timer("vision"):
    vision_output = vision_pipeline(frame)

with profiler.timer("physics"):
    physics_output = physics_step(body_state)

with profiler.timer("render"):
    render_output = renderer.draw(physics_output)

with profiler.timer("display"):
    widget.update_frame(render_output)

profiler.frame_end()

# 보고서 생성
report = profiler.generate_report()
print(report.to_markdown())
```

## 2. 모듈별 타임 버짓

목표 FPS 20fps 기준, 전체 프레임 예산은 **50ms**이다.

| 모듈 | 버짓 (ms) | 비율 | 주요 연산 | 최적화 기술 |
|------|-----------|------|-----------|-------------|
| **Vision** | 15 | 30% | RTMPose 추론, 전처리 | TensorRT FP16, 입력 해상도 축소 |
| **Physics** | 10 | 20% | Warp XPBD 솔버 | GPU 서브스텝 최적화, 메쉬 LOD |
| **Render** | 8 | 16% | OpenGL 드로우, CUDA-GL interop | 렌더 스케일 조절, 셰이더 최적화 |
| **Display** | 5 | 10% | PySide6 QOpenGLWidget 업데이트 | 프레임 스킵, 비동기 전달 |
| **Overhead** | 12 | 24% | 동기화, 메모리 전송, Python GIL | CUDA 스트림 파이프라이닝, 제로카피 |
| **합계** | **50** | **100%** | | |

### 2.1 버짓 초과 시 대응 전략

| 상황 | 대응 |
|------|------|
| Vision > 15ms | TensorRT FP16 적용, 입력 해상도 1/2 축소, 프레임 스킵 |
| Physics > 10ms | 서브스텝 수 감소, 메쉬 해상도 축소 (LOD), QoS 강등 |
| Render > 8ms | 렌더 스케일 축소 (0.5x~0.75x), 셰이더 단순화 |
| Display > 5ms | VSync 비동기 처리, 프레임 드롭 허용 |
| Overhead > 12ms | CUDA-GL interop 제로카피 적용, 동기화 최소화 |

## 3. 최적화 전략

### 3.1 TensorRT 최적화 (Vision)

RTMPose 모델의 ONNX → TensorRT 변환으로 추론 속도를 2~4배 향상한다.

```
성능 비교 (RTX 3060 기준):
- ONNX Runtime (FP32): ~25ms/frame
- TensorRT (FP16):     ~8ms/frame
- TensorRT (INT8):     ~5ms/frame (정확도 검증 필요)
```

**적용 단계:**
1. ONNX 모델 내보내기 (RTMPose → ONNX)
2. TensorRT 엔진 빌드 (`trtexec` 또는 `convert_tensorrt.py`)
3. FP16 정확도 검증 (관절 검출 mAP)
4. 동적 배치/해상도 지원

### 3.2 CUDA 스트림 파이프라이닝

3개 CUDA 스트림으로 비전/물리/렌더 스테이지를 오버래핑한다.

```
시간 →
Stream 0 (Vision):  [Frame N]       [Frame N+1]     [Frame N+2]
Stream 1 (Physics):          [Frame N]       [Frame N+1]
Stream 2 (Render):                   [Frame N]       [Frame N+1]
```

**이론적 처리량 향상:**
- 순차 실행: vision + physics + render = 15 + 10 + 8 = 33ms → 30fps
- 파이프라이닝: max(vision, physics, render) = 15ms → 66fps (이론값)
- 실제 (오버헤드 포함): ~40fps 예상

### 3.3 QoS 강등 정책

FPS 기반 5단계 품질 자동 조절로 최소 성능을 보장한다.

| 레벨 | FPS 기준 | Vision | Physics | Render |
|------|----------|--------|---------|--------|
| L0 ULTRA | >= 28 | Full | substep=4 | 4K |
| L1 HIGH | >= 24 | Full | substep=2 | 2K |
| L2 MEDIUM | >= 18 | 1/2 | substep=1 | 1080p |
| L3 LOW | >= 12 | 1/3 | skip | 720p |
| L4 MINIMAL | < 12 | 1/4 | skip | 480p |

**히스테리시스:** 레벨 변경 후 3초 이내 재변경 금지 (진동 방지)

### 3.4 메모리 최적화

- **CUDA-GL interop 제로카피:** GPU 메모리에서 직접 OpenGL 텍스처로 전달
- **핀드 메모리:** CPU-GPU 메모리 전송 시 페이지 고정 메모리 사용
- **메모리 풀:** 프레임 버퍼 재사용으로 할당/해제 오버헤드 제거

## 4. 측정 도구 사용 가이드

### 4.1 내장 프로파일러 (core/profiler.py)

| 클래스 | 용도 |
|--------|------|
| `ModuleTimer` | 개별 모듈 실행 시간 측정 (슬라이딩 윈도우 120프레임) |
| `PipelineProfiler` | 전체 파이프라인 오케스트레이션 (FPS, 병목, 제안) |
| `FrameJitterAnalyzer` | 프레임 시간 변동성 분석 (CV, 스파이크) |
| `ProfilingReport` | 결과 집계 → JSON/마크다운 내보내기 |

**병목 기준:** 전체 프레임 시간의 40% 이상 차지하는 모듈

**GPU 동기화 오버헤드 기준:** 프레임 시간 > 모듈 합계 * 1.2

**지터 안정성 기준:**
- CV(변동계수) < 0.3
- 스파이크 비율 < 5% (평균의 2배 초과 프레임)

### 4.2 py-spy (CPU 프로파일링)

```bash
# 설치
pip install py-spy

# 플레임 그래프
py-spy record -o profile.svg -- uv run python app.py

# 실행 중인 프로세스 연결
py-spy top --pid $(pgrep -f "python app.py")
```

### 4.3 NVIDIA Nsight Systems (GPU 프로파일링)

```bash
# 설치: NVIDIA 개발자 사이트에서 다운로드
# https://developer.nvidia.com/nsight-systems

# 프로파일링
nsys profile \
  --trace=cuda,nvtx,osrt \
  --cuda-memory-usage=true \
  --output=pipeline_trace \
  uv run python app.py

# 보고서 생성
nsys stats pipeline_trace.nsys-rep

# GUI에서 타임라인 확인
nsys-ui pipeline_trace.nsys-rep
```

### 4.4 프로파일링 체크리스트

- [ ] py-spy 플레임 그래프로 CPU 핫스팟 식별
- [ ] Nsight로 GPU 커널 타임라인 확인
- [ ] 내장 프로파일러로 모듈별 타임 버짓 검증
- [ ] 병목 모듈 식별 및 최적화 적용
- [ ] 지터 분석으로 프레임 안정성 확인
- [ ] QoS 강등 정책 동작 검증
- [ ] 20fps 목표 달성 확인

## 5. 성능 목표 요약

| 메트릭 | 목표 | 측정 방법 |
|--------|------|-----------|
| 평균 FPS | >= 20 | PipelineProfiler.current_fps |
| 프레임 지터 CV | < 0.3 | FrameJitterAnalyzer.analyze().cv |
| 스파이크 비율 | < 5% | FrameJitterAnalyzer.analyze().spike_ratio |
| GPU 활용률 | > 80% | nvidia-smi, Nsight |
| CPU-GPU 동기화 오버헤드 | < 20% | PipelineProfiler.has_gpu_sync_overhead() |
| 메모리 사용량 | < 4GB VRAM | nvidia-smi |

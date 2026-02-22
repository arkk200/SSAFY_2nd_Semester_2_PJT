# AutoFit 기술 스택 결정 및 프로젝트 아키텍처 설계서

> **문서 버전**: v2.0 (전면 재설계)
> **작성일**: 2026-02-21
> **의사결정 원칙**: 순수 엔지니어링 최적해. 팀 친숙도/교육과정 고려 없음. 제품 성능이 유일한 기준.

---

## 목차

1. [의사결정 요약](#1-의사결정-요약)
2. [기술 스택 결정 및 근거](#2-기술-스택-결정-및-근거)
3. [시스템 아키텍처](#3-시스템-아키텍처)
4. [엣지 실시간 파이프라인](#4-엣지-실시간-파이프라인)
5. [백엔드 서버](#5-백엔드-서버)
6. [프론트엔드](#6-프론트엔드)
7. [데이터베이스](#7-데이터베이스)
8. [모듈 상세 설계](#8-모듈-상세-설계)
9. [통신 및 데이터 플로우](#9-통신-및-데이터-플로우)
10. [배포 및 인프라](#10-배포-및-인프라)
11. [모니터링](#11-모니터링)
12. [보안](#12-보안)
13. [팀 역할 및 일정](#13-팀-역할-및-일정)
14. [리스크](#14-리스크)
15. [Phase별 로드맵](#15-phase별-로드맵)

---

## 1. 의사결정 요약

### 1.1 이전 버전(v1.0)과의 핵심 차이

| 영역 | v1.0 (팀 친숙도 기반) | v2.0 (순수 엔지니어링) | 변경 근거 |
|------|---------------------|---------------------|----------|
| **미러 디스플레이** | Vue 3 웹앱 + WebSocket 프레임 스트리밍 | **PySide6 + QML + OpenGL** | CUDA-GL interop으로 제로카피. 프레임 전달 <1ms vs WebSocket 10-20ms |
| **관리 대시보드** | Vue 3 | **React + TypeScript** | react-three-fiber 생태계, 대시보드 컴포넌트 라이브러리 최대 |
| **포즈 추정** | MediaPipe BlazePose | **RTMPose (MMPose)** | AP 75.8% vs ~70%. GPU 430+ FPS. Apache 2.0 |
| **파이프라인 내부 통신** | ZeroMQ 멀티프로세스 | **단일 프로세스 CUDA 스트림** | GPU Zero-Copy. NVIDIA DeepStream 검증 패턴. IPC 오버헤드 제거 |
| **프레임워크** | FastAPI | **FastAPI** (유지) | ML 생태계 통합 최강. Litestar 대비 생태계/레퍼런스 압도 |

### 1.2 기술 스택 한눈에 보기

```
┌────────────────────────────────────────────────────────────────────┐
│                      AutoFit 기술 스택 v2.0                         │
├──────────────┬─────────────────────────────────────────────────────┤
│              │                                                     │
│  미러 디스플레이 │ PySide6 + QML + QOpenGLWidget (CUDA-GL interop)    │
│  관리 대시보드   │ React 18 + TypeScript / Vite / Zustand / Tailwind │
│              │                                                     │
│  백엔드 API    │ Python 3.11+ / FastAPI / SQLAlchemy 2.0 + Alembic  │
│  데이터베이스    │ PostgreSQL 16 / Redis 7                            │
│              │                                                     │
│  ML/CV        │ PyTorch 2.x / RTMPose / HMR 2.0 / TensorRT        │
│  물리 시뮬레이션 │ NVIDIA Warp (XPBD solver)                          │
│  렌더링        │ OpenGL (moderngl) + CUDA interop                   │
│              │                                                     │
│  파이프라인     │ 단일 프로세스 CUDA 스트림 파이프라이닝                    │
│  통신          │ 프로세스 내 직접 호출 / Redis Pub-Sub (이벤트)          │
│              │                                                     │
│  인프라        │ Docker Compose / NVIDIA Container Toolkit / Nginx   │
│  모니터링      │ Prometheus + Grafana (Remote Write)                 │
│  인증          │ JWT (python-jose)                                   │
│  테스트        │ pytest + pytest-bdd (BE) / Vitest + Playwright (FE) │
│  패키지 관리    │ uv (Python) / pnpm (Node.js)                       │
│              │                                                     │
└──────────────┴─────────────────────────────────────────────────────┘
```

---

## 2. 기술 스택 결정 및 근거

### 2.1 미러 디스플레이: PySide6 + QML + QOpenGLWidget

**결정**: PySide6 (Qt 6 Python 바인딩) + QML (선언적 UI) + QOpenGLWidget (GPU 직접 렌더링)
**탈락 후보**: Electron (3-8ms 추가), Tauri 2.0 (WebKitGTK 4K 한계, 제로카피 불가), Chrome kiosk (네이티브 접근 불가), Flutter Desktop Linux (장기 운영 미검증)

| 방법 | 프레임 전달 지연 | 기본 메모리 | GPU 직접 접근 | 24h 운영 검증 |
|------|:-------------:|:---------:|:-----------:|:-----------:|
| **PySide6 + OpenGL** | **<1ms** | **80-120MB** | **CUDA-GL interop** | **산업용 검증** |
| Electron + N-API | 3-8ms | 200-350MB | 네이티브 모듈 경유 | 검증됨 |
| Tauri 2.0 | 8-15ms | 80-150MB | 불가 | 미검증 |
| Chrome kiosk | 10-20ms | 150-300MB | 불가 | 관리 필요 |
| Flutter Desktop | 3-8ms | 100-180MB | FFI 경유 | 미검증 |

**결정 근거**:

1. **CUDA-GL Interop = 제로카피**: `cudaGraphicsGLRegisterBuffer`로 GPU 메모리에서 CPU를 거치지 않고 직접 OpenGL 텍스처에 프레임을 기록한다. RTX 4090에서 4K 프레임 기준 **<1ms 전송**. 웹 기반 접근법은 최소 GPU→CPU 다운로드→인코딩→전송→디코딩→GPU 업로드가 필요하여 10-20ms가 추가된다.

2. **Motion-to-Photon 지연**: 미러 UX에서 사용자 동작과 화면 반응 사이의 지연은 체감 품질을 직접 결정한다. 파이프라인 34ms + 디스플레이 1ms = **35ms** (PySide6) vs 파이프라인 34ms + 디스플레이 15ms = **49ms** (웹). 35ms는 자연스러운 미러, 49ms는 약간의 딜레이가 체감된다.

3. **동일 프로세스 통합**: ML 파이프라인도 Python이므로 PySide6를 같은 프로세스에서 실행 가능. IPC 완전 제거.

4. **Qt의 산업 실적**: 자동차 인포테인먼트, 의료기기, 산업 제어 시스템에서 24/7 검증. LGPL 라이선스(PySide6).

5. **QML**: 선언적 UI 작성 가능. CSS와 유사한 문법으로 버튼, 오버레이, 애니메이션 구현. React/Vue만큼 편하지는 않지만, 키오스크 UI 수준(버튼 몇 개 + 텍스트 오버레이)에는 충분.

### 2.2 관리 대시보드: React 18 + TypeScript

**결정**: React 18 + TypeScript + Vite
**탈락 후보**: Vue 3 (Three.js 생태계 열위), Svelte (생태계 규모 부족), Angular (과도한 보일러플레이트)

| 기준 | React | Vue 3 | Svelte |
|------|:-----:|:-----:|:------:|
| Three.js 통합 | **R3F (29K+ stars)** | TresJS (2-3K) | threlte (3.1K) |
| 대시보드 컴포넌트 | **Shadcn/Radix/TanStack** | 상대적으로 적음 | 부족 |
| npm 생태계 규모 | **최대** | 중간 | 소규모 |
| 글로벌 채택/레퍼런스 | **최대** | 중국/아시아 강세 | 성장 중 |

**결정 근거**:
- 관리 대시보드는 표준 CRUD + 차트 + 모니터링. **생태계 규모가 곧 생산성**. Shadcn UI, TanStack Table, Recharts 등 React 전용 고품질 라이브러리가 압도적.
- 3D 의류 프리뷰 기능 추가 시 **react-three-fiber(R3F)**가 사실상 표준. TresJS/threlte는 생태계가 1/10 수준.
- **상태 관리**: Zustand (경량, 보일러플레이트 최소). TanStack Query (서버 상태 캐싱).

### 2.3 백엔드 API: FastAPI

**결정**: FastAPI (Python 3.11+)
**검토 후보**: Litestar (2배 처리량, msgspec 6배 빠른 직렬화), Starlette (최소 오버헤드)

| 기준 | FastAPI | Litestar | Starlette |
|------|---------|----------|-----------|
| 처리량 (RPS) | 15-20K | ~40K | 가장 빠름 |
| 직렬화 성능 | Pydantic v2 | msgspec (6x) | 없음 |
| ML 생태계 통합 | **최고** | 제한적 | 없음 |
| WebSocket | 기본 | 1st-class | 기본 |
| 프로덕션 검증 | **OpenAI, Anthropic** | 소규모 | FastAPI 내부 |
| 자동 API 문서 | **OpenAPI 내장** | OpenAPI 내장 | 없음 |

**결정 근거**:
- **Litestar가 기술적으로 더 빠르다.** 그러나 이 프로젝트에서 API 서버는 병목이 아니다. SKU 관리 CRUD, 세션 기록 등 저빈도 요청만 처리. 초당 수만 건의 차이는 무의미.
- FastAPI의 결정적 우위는 **ML 생태계와의 통합 레퍼런스**. TensorRT, Triton, ONNX Runtime과의 통합 가이드가 풍부. 문제 발생 시 해결책을 찾기가 가장 쉽다.
- **미러 디스플레이가 PySide6로 분리되므로** API 서버는 프레임 스트리밍을 담당하지 않음. WebSocket 성능 차이는 관련 없음.

### 2.4 포즈 추정: RTMPose

**결정**: RTMPose (MMPose/rtmlib)
**탈락 후보**: MediaPipe BlazePose (정확도 낮음), YOLOv8-pose (AGPL-3.0 라이선스)

| 기준 | RTMPose | MediaPipe | YOLOv8-pose |
|------|---------|-----------|-------------|
| COCO AP | **75.8% (m)** | ~68-72% | 67.6% (l) |
| GPU 속도 | **430+ FPS (1660Ti)** | "실시간" | 200-400 FPS |
| 키포인트 | 17(COCO) / **133(WholeBody)** | 33 | 17 |
| 라이선스 | **Apache 2.0** | Apache 2.0 | **AGPL-3.0** |
| TensorRT | 지원 | TFLite 중심 | 지원 |
| 멀티 퍼슨 | **Top-down** | 단일 인물 특화 | Single-shot |
| 3D 포즈 | RTMW 확장 | 제한적 | 미지원 |

**결정 근거**:
1. **정확도**: AP 75.8%로 MediaPipe (~70%) 대비 5-8%p 우위. 체형 추정 정확도에 직접 영향.
2. **GPU 효율**: GTX 1660 Ti에서 430+ FPS → RTX 4090에서 **1000+ FPS 추정**. 10ms 예산 내에서 충분한 여유.
3. **라이선스**: Apache 2.0으로 상용 제한 없음. YOLOv8은 AGPL-3.0으로 전체 소스 공개 의무 또는 상용 라이선스 구매 필요.
4. **WholeBody 확장(RTMW)**: 133개 키포인트(몸+손+발+얼굴). 향후 손 인터랙션, 전신 피팅 확장에 유리.
5. **배포**: `rtmlib` 패키지로 mmcv/mmpose 의존성 없이 경량 배포 가능. ONNX/TensorRT 변환 지원.

**참고**: 별도 인물 검출기(RTMDet)가 필요하나, 매장 환경은 단일 사용자이므로 오버헤드 미미.

### 2.5 파이프라인 아키텍처: 단일 프로세스 CUDA 스트림

**결정**: 단일 Python 프로세스 내 다중 CUDA 스트림 파이프라이닝
**탈락 후보**: ZeroMQ 멀티프로세스 (IPC 오버헤드), gRPC 내부 통신 (불필요한 직렬화)

| 기준 | CUDA 스트림 (단일 프로세스) | ZeroMQ 멀티프로세스 |
|------|:------------------------:|:-----------------:|
| 모듈 간 지연 | **~μs (CUDA Event)** | 20μs + 직렬화 오버헤드 |
| GPU 메모리 공유 | **Zero-Copy** | CUDA IPC 또는 CPU 경유 |
| 구현 복잡도 | 중간 | 높음 |
| 장애 격리 | 없음 | 프로세스 단위 |
| 프로덕션 검증 | **NVIDIA DeepStream** | 분산 환경용 |

**결정 근거**:
- **NVIDIA DeepStream SDK가 정확히 이 패턴을 채택**. 단일 프로세스에서 카메라→추론→추적→렌더링을 CUDA 스트림으로 파이프라이닝.
- GPU 텐서가 스테이지 간 이동 시 CPU를 거치지 않음. ZeroMQ는 GPU→CPU 복사→직렬화→역직렬화→CPU→GPU 복사가 필요하여 1080p 프레임당 **수 밀리초 추가**.
- **CUDA 스트림 오버래핑**: 프레임 N의 렌더링과 프레임 N+1의 비전 추정을 동시 실행 가능. GPU의 Compute Engine과 Copy Engine이 독립적으로 동작.
- 장애 격리 부재는 watchdog + 자동 재시작으로 대응. 단일 디바이스에서 멀티프로세스의 복잡도 증가 대비 이점이 없음.

### 2.6 물리 시뮬레이션: NVIDIA Warp

(v1.0과 동일, 근거 유지)

- `warp.sim` XPBD solver 내장, GarmentCodeData 의류 시뮬레이션 검증
- TensorRT/PyTorch와 동일 CUDA 에코시스템 → 메모리 복사 없이 ML 추론 결과를 물리 엔진에 전달
- 자동 미분 지원으로 향후 학습 기반 최적화 가능

### 2.7 렌더링: OpenGL (moderngl) + CUDA Interop

**결정**: OpenGL 기반 서버 사이드 렌더링 + CUDA-GL interop
**탈락 후보**: Vulkan (복잡도 과다), WebGPU (브라우저 전용)

- 물리 엔진 출력(의류 메쉬)을 OpenGL로 렌더링 → 카메라 프레임 위에 합성
- CUDA에서 생성된 텐서를 `cudaGraphicsGLRegisterBuffer`로 OpenGL 버퍼에 직접 매핑
- PySide6의 QOpenGLWidget에서 최종 합성 프레임을 직접 표시 (제로카피)
- Vulkan은 성능 상한이 높지만 구현 복잡도가 OpenGL의 3-5배. 이 프로젝트의 렌더링 복잡도에서는 OpenGL로 충분.

### 2.8 데이터베이스: PostgreSQL 16 + Redis 7

(v1.0과 동일, 근거 유지)

- DB-First 철학과 PostgreSQL의 CHECK/FK/UNIQUE 완전 지원이 완벽히 부합
- UUID 네이티브 타입, JSONB, Window Function 등 고급 기능
- Redis 7: 파이프라인↔API 간 이벤트 전달(Pub/Sub), 의류 데이터 캐시, 세션 상태

### 2.9 테스트

| 영역 | 기술 |
|------|------|
| Backend 단위/통합 | pytest + pytest-bdd (Given/When/Then) |
| Backend DB | pytest + factory-boy (트랜잭션 격리) |
| Frontend 단위 | Vitest |
| Frontend 컴포넌트 | React Testing Library |
| E2E | **Playwright** (Cypress 대비 멀티브라우저, 더 빠름) |
| 파이프라인 성능 | py-spy + 커스텀 벤치마크 (FPS/지연 측정) |
| QML UI | Qt Test (qmltest) |

### 2.10 패키지 관리

| 영역 | 도구 | 근거 |
|------|------|------|
| Python | **uv** | Rust 기반, pip 대비 10-100배 빠른 의존성 해석 |
| Node.js | **pnpm** | npm 대비 3배 빠름, 디스크 효율적 (하드링크) |

---

## 3. 시스템 아키텍처

### 3.1 전체 시스템 구성도

```
┌─────────────────── 매장 엣지 디바이스 (RTX 4090) ──────────────────────────┐
│                                                                            │
│  ┌── 프로세스 1: 실시간 파이프라인 + 미러 UI ─────────────────────────────┐   │
│  │                                                                      │   │
│  │  [RGB Camera] ─┐                                                     │   │
│  │  [Depth Sensor]─┤  CUDA 스트림 파이프라인 (GPU Zero-Copy)              │   │
│  │                 │                                                     │   │
│  │  Stream 1: ─────→ RTMPose (TensorRT) → BodyState Estimator           │   │
│  │  Stream 2: ─────────────────────────→ Warp Physics Engine            │   │
│  │  Stream 3: ─────────────────────────────────────→ OpenGL Renderer    │   │
│  │                                                        │              │   │
│  │                                           CUDA-GL Interop (Zero-Copy) │   │
│  │                                                        │              │   │
│  │  PySide6 + QML ◄──────── QOpenGLWidget ◄───────────────┘              │   │
│  │  ┌──────────────────────────────────────────────┐                     │   │
│  │  │  55인치 4K 미러 디스플레이                       │                     │   │
│  │  │  - 실시간 합성 영상 (GPU 직접 렌더링)             │                     │   │
│  │  │  - QML 오버레이: 핏 스코어, 사이즈 선택            │                     │   │
│  │  └──────────────────────────────────────────────┘                     │   │
│  │                                                                      │   │
│  │  → Redis Pub/Sub ─── 이벤트/메트릭 전송 ──→                            │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                            │
│  ┌── 프로세스 2: API 서버 ──────────────────────────────────────────────┐   │
│  │                                                                      │   │
│  │  FastAPI (Uvicorn)                                                   │   │
│  │  - REST API: 의류 CRUD, 세션 기록, 인증                                │   │
│  │  - ← Redis Sub ─── 이벤트 수신 → PostgreSQL 저장                      │   │
│  │  - Prometheus 메트릭 노출 (/metrics)                                  │   │
│  │                                                                      │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                            │
│  ┌─────────┐  ┌──────────────┐  ┌────────────────────┐                    │
│  │ Redis 7 │  │ PostgreSQL 16│  │ Local Prometheus    │                    │
│  │ (이벤트) │  │ (영구 저장)    │  │ + DCGM Exporter    │                    │
│  └─────────┘  └──────────────┘  └─────────┬──────────┘                    │
│                                            │ remote_write (HTTPS)          │
└────────────────────────────────────────────┼──────────────────────────────┘
                                             ▼
┌─── 클라우드 (운영 관제) ──────────────────────────────────────────────────┐
│                                                                          │
│  ┌─────────────┐  ┌──────────┐  ┌────────────────────────────────┐      │
│  │ Prometheus  │→ │ Grafana  │  │ React 관리 대시보드               │      │
│  │ (중앙 수집)  │  │ (시각화)  │  │ - SKU 관리, 세션 로그, 모니터링   │      │
│  └─────────────┘  └──────────┘  │ - FastAPI 연동 (REST)           │      │
│                                  └────────────────────────────────┘      │
└──────────────────────────────────────────────────────────────────────────┘
```

### 3.2 아키텍처 핵심 결정

| 결정 | 근거 |
|------|------|
| **미러 UI = 파이프라인과 동일 프로세스** | IPC 완전 제거. GPU 프레임을 함수 호출로 직접 전달 |
| **API 서버 = 별도 프로세스** | 파이프라인 크래시가 API 서버에 영향 없음. DB 작업의 I/O가 파이프라인 성능에 영향 없음 |
| **Redis = 프로세스 간 브릿지** | 파이프라인→API 이벤트 전달. 의류 데이터 캐시 공유. 가볍고 빠름 |
| **관리 대시보드 = 별도 웹앱** | 매장 디바이스에서 직접 접근하거나 클라우드에 배포. 파이프라인과 무관하게 개발/배포 |

---

## 4. 엣지 실시간 파이프라인

### 4.1 CUDA 스트림 파이프라이닝

```
시간 →

프레임 N:   [캡처 4ms][비전 10ms][바디 4ms][물리 6ms][렌더 8ms][표시 <1ms]
프레임 N+1:           [캡처 4ms][비전 10ms][바디 4ms][물리 6ms][렌더 8ms]
프레임 N+2:                     [캡처 4ms][비전 10ms][바디 4ms][물리 6ms]

      ▲ CUDA 스트림 오버래핑: 프레임 N의 렌더링과 프레임 N+1의 비전 추론이 동시 실행
```

**파이프라인 주기**: 프레임 간 간격 ≈ 가장 긴 스테이지의 소요시간 = 10ms (비전 추정)
**이론적 최대 FPS**: 100fps (비전 추정이 병목)
**현실적 목표**: 30fps (다른 스테이지와의 동기화, GPU 경합 고려)

### 4.2 GPU 메모리 레이아웃

```
RTX 4090 VRAM 24GB 배분
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RTMDet TensorRT 엔진 (인물 검출)    ~100MB
RTMPose TensorRT 엔진 (포즈 추정)   ~150MB
HMR 2.0 TensorRT 엔진 (3D 메쉬)    ~800MB
Warp 물리 시뮬레이션 버퍼            ~500MB
OpenGL 렌더링 버퍼 (더블 버퍼링)     ~200MB
의류 메쉬/텍스처 캐시 (10 SKU)      ~500MB
프레임 처리 임시 버퍼                ~300MB
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
합계                               ~2.55GB
여유 (HMR 2.0 비활성 시)            ~21.45GB
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

### 4.3 모듈 인터페이스 (타입 계약)

```python
@dataclass
class CaptureOutput:
    """캡처 모듈 출력"""
    frame_rgb: torch.Tensor       # [H, W, 3] GPU, uint8
    frame_depth: torch.Tensor     # [H, W, 1] GPU, float32
    timestamp_ns: int
    frame_id: int

@dataclass
class VisionOutput:
    """비전 추정 모듈 출력 (RTMPose)"""
    keypoints_2d: torch.Tensor    # [K, 3] (x, y, confidence)
    keypoint_scores: torch.Tensor # [K]
    bbox: torch.Tensor            # [4] 인물 바운딩 박스
    segmentation: torch.Tensor    # [H, W] 인체 마스크
    depth_aligned: torch.Tensor   # [H, W] 정렬된 깊이맵
    confidence: float

@dataclass
class BodyMeasurements:
    """인체 측정값 (cm 단위, 실세계 절대값). 상세: docs/BODY_MEASUREMENT_PIPELINE.md v2.0"""
    height_cm: float               # 키 (Depth 실루엣 최상단 → 바닥면 수직 거리)
    shoulder_cm: float             # 어깨너비 (3D 관절 거리)
    chest_cm: float                # 가슴둘레 (SMPL 메쉬 plane-cut, √scale 보정)
    waist_cm: float                # 허리둘레 (SMPL 메쉬 plane-cut, √scale 보정)
    hip_cm: float                  # 엉덩이둘레 (SMPL 메쉬 plane-cut, √scale 보정)
    sleeve_cm: float               # 소매길이 (어깨→팔꿈치→손목 합산)
    inseam_cm: float               # 인심 (엉덩이→무릎→발목 합산)
    torso_cm: float                # 몸통길이 (어깨중점→엉덩이중점)
    confidence: float              # 측정 수렴 신뢰도 0-1

class BodyState:
    """바디 상태"""
    smpl_pose: torch.Tensor       # [72] SMPL 포즈 파라미터
    smpl_shape: torch.Tensor      # [10] SMPL 체형 파라미터
    joint_positions_3d: torch.Tensor # [K, 3] 실세계 3D 관절 위치 (미터, Depth 역투영)
    joint_velocities: torch.Tensor# [24, 3] 관절 속도
    measurements: BodyMeasurements # 인체 측정값 (키 포함, 절대 cm)
    body_sdf: torch.Tensor        # [D, H, W] Signed Distance Field
    motion_amplitude: float       # 0-1
    proxy_mesh_vertices: torch.Tensor  # [6890, 3] SMPL 메쉬

@dataclass
class PhysicsOutput:
    """물리 엔진 출력"""
    garment_vertices: torch.Tensor # [V, 3]
    garment_normals: torch.Tensor  # [V, 3]
    penetration_ratio: float
    contact_map: torch.Tensor      # [V]

@dataclass
class FitResult:
    """핏 계산 결과"""
    fit_scores: dict              # {chest: 0.72, shoulder: 0.85, ...}
    fit_classes: dict             # {chest: "regular", ...}
    overall_class: str            # "regular"
    confidence: float
    recommendation: str           # "M"
```

### 4.4 QoS 강등 정책

| 레벨 | 조건 | 조치 |
|------|------|------|
| **L0** | fps ≥ 24, p95 ≤ 120ms | 전체 기능 |
| **L1** | fps 20-24 | 렌더 해상도 720p 강등 |
| **L2** | fps 15-20 | 물리 스텝 수 감소, 충돌 해상도 낮춤 |
| **L3** | fps < 15 | 물리 중단, 정적 텍스처 매핑만 |
| **L4** | 추적 실패 또는 GPU 과열 | 카메라 미러만 + 오류 표시 |

---

## 5. 백엔드 서버

### 5.1 디렉토리 구조

```
backend/
├── pyproject.toml               # uv 패키지 관리
├── alembic/                     # DB 마이그레이션
│   └── versions/
├── app/
│   ├── main.py                  # FastAPI 진입점
│   ├── config.py                # pydantic-settings
│   ├── database.py              # SQLAlchemy 엔진/세션
│   ├── models/                  # ORM 모델
│   │   ├── garment.py
│   │   ├── fitting.py
│   │   ├── store.py
│   │   └── user.py
│   ├── schemas/                 # Pydantic 요청/응답
│   ├── api/v1/                  # REST 라우터
│   │   ├── garments.py
│   │   ├── fitting.py
│   │   ├── stores.py
│   │   └── auth.py
│   ├── services/                # 비즈니스 로직
│   ├── core/                    # 보안, 의존성 주입, 예외, 로깅
│   └── workers/                 # Redis 이벤트 소비자
│       └── event_consumer.py    # 파이프라인 이벤트 → DB 저장
├── tests/
│   ├── features/                # BDD .feature 파일
│   ├── unit/
│   └── integration/
└── scripts/
```

### 5.2 API 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| POST | `/api/v1/auth/login` | JWT 발급 |
| POST | `/api/v1/auth/refresh` | 토큰 갱신 |
| GET | `/api/v1/garments` | 의류 목록 (페이지네이션) |
| GET | `/api/v1/garments/{sku_code}` | 의류 상세 (사이즈/재질 포함) |
| POST | `/api/v1/garments` | 의류 등록 |
| PUT | `/api/v1/garments/{id}` | 의류 수정 |
| DELETE | `/api/v1/garments/{id}` | 의류 삭제 |
| GET | `/api/v1/fitting/sessions` | 세션 목록 |
| GET | `/api/v1/fitting/sessions/{id}` | 세션 상세 |
| GET | `/api/v1/stores` | 매장 목록 |
| GET | `/api/v1/stores/{id}/metrics` | 매장 메트릭 |
| GET | `/api/v1/health` | 헬스체크 |

---

## 6. 프론트엔드

### 6.1 미러 디스플레이 (PySide6 + QML)

```
pipeline/
├── ui/
│   ├── main.qml                 # 메인 레이아웃
│   ├── components/
│   │   ├── VideoViewport.qml    # OpenGL 뷰포트 래퍼
│   │   ├── FitOverlay.qml       # 핏 정보 반투명 오버레이
│   │   ├── SizeSelector.qml     # 사이즈 선택 버튼 바
│   │   ├── GarmentInfo.qml      # 의류 정보 카드
│   │   ├── CalibrationGuide.qml # T-pose 가이드
│   │   └── StatusBar.qml        # QoS 상태, FPS 표시
│   ├── themes/
│   │   └── AutoFitTheme.qml     # 색상, 폰트, 간격 정의
│   └── assets/
│       └── icons/
├── display/
│   ├── gl_widget.py             # QOpenGLWidget 서브클래스 (CUDA-GL interop)
│   ├── frame_provider.py        # 파이프라인 → OpenGL 프레임 전달
│   └── overlay_bridge.py        # Python ↔ QML 데이터 바인딩
└── app.py                       # PySide6 앱 진입점
```

**화면 구성**:
```
┌──────────────────────────────────────────────────────┐
│                                                      │
│           QOpenGLWidget (전체화면)                      │
│           GPU에서 직접 렌더링된 합성 영상                  │
│                                                      │
│     ┌──────────────┐                                 │
│     │ FitOverlay   │  ← QML 반투명 오버레이             │
│     │ 어깨: 정사이즈 │                                  │
│     │ 가슴: 타이트   │                                  │
│     └──────────────┘                                 │
│                                                      │
├──────────────────────────────────────────────────────┤
│  [S] [M ■] [L] [XL]     TSHIRT-001 / Cotton     88% │
│  SizeSelector.qml        GarmentInfo.qml     신뢰도  │
└──────────────────────────────────────────────────────┘
```

### 6.2 관리 대시보드 (React)

```
admin-dashboard/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── tailwind.config.js
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── routes/
│   │   ├── Dashboard.tsx        # 종합 현황
│   │   ├── Garments.tsx         # SKU 목록
│   │   ├── GarmentDetail.tsx    # SKU 상세/편집
│   │   ├── Sessions.tsx         # 세션 로그
│   │   └── Monitoring.tsx       # 실시간 성능
│   ├── components/
│   │   ├── GarmentForm.tsx
│   │   ├── MetricsChart.tsx
│   │   ├── SessionTable.tsx
│   │   └── ui/                  # Shadcn UI 컴포넌트
│   ├── hooks/
│   │   ├── useGarments.ts       # TanStack Query
│   │   └── useSessions.ts
│   ├── stores/
│   │   └── authStore.ts         # Zustand
│   ├── api/
│   │   ├── client.ts            # Axios 인스턴스
│   │   └── types.ts             # API 타입
│   └── lib/
│       └── utils.ts
└── tests/
```

---

## 7. 데이터베이스

### 7.1 ER 다이어그램

```
stores 1──N devices 1──N fitting_sessions 1──N fitting_events N──1 garments
                                                                     │
                                                              1──N garment_sizes
                                                              1──1 garment_materials

users (store_id FK → stores, nullable)
```

### 7.2 핵심 DDL

```sql
-- 매장
CREATE TABLE stores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(100) NOT NULL,
    location VARCHAR(200) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'inactive', 'maintenance')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 디바이스
CREATE TABLE devices (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id UUID NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    device_code VARCHAR(32) UNIQUE NOT NULL,
    gpu_model VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'offline'
        CHECK (status IN ('online', 'offline', 'error')),
    last_heartbeat TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_devices_store ON devices(store_id);

-- 의류
CREATE TABLE garments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    brand VARCHAR(64) NOT NULL,
    category VARCHAR(32) NOT NULL
        CHECK (category IN ('tshirt', 'shirt', 'jacket', 'pants')),
    sku_code VARCHAR(64) UNIQUE NOT NULL,
    texture_uri TEXT,
    mesh_uri TEXT,
    status VARCHAR(16) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'active', 'inactive')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_garments_sku ON garments(sku_code);
CREATE INDEX idx_garments_category ON garments(category);

-- 의류 사이즈
CREATE TABLE garment_sizes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    garment_id UUID NOT NULL REFERENCES garments(id) ON DELETE CASCADE,
    size_label VARCHAR(8) NOT NULL
        CHECK (size_label IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')),
    chest_cm NUMERIC(5,2) NOT NULL CHECK (chest_cm > 0),
    shoulder_cm NUMERIC(5,2) NOT NULL CHECK (shoulder_cm > 0),
    waist_cm NUMERIC(5,2) NOT NULL CHECK (waist_cm > 0),
    sleeve_cm NUMERIC(5,2) NOT NULL CHECK (sleeve_cm > 0),
    UNIQUE (garment_id, size_label)
);
CREATE INDEX idx_gsizes_garment ON garment_sizes(garment_id);

-- 의류 재질
CREATE TABLE garment_materials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    garment_id UUID UNIQUE NOT NULL REFERENCES garments(id) ON DELETE CASCADE,
    material_group VARCHAR(32) NOT NULL
        CHECK (material_group IN ('knit', 'cotton_woven', 'stretch_blend', 'default')),
    stretch_warp NUMERIC(6,4) NOT NULL DEFAULT 0.0 CHECK (stretch_warp BETWEEN 0 AND 1),
    stretch_weft NUMERIC(6,4) NOT NULL DEFAULT 0.0 CHECK (stretch_weft BETWEEN 0 AND 1),
    bending_stiffness NUMERIC(8,5) NOT NULL CHECK (bending_stiffness > 0),
    shear_coeff NUMERIC(8,5) NOT NULL CHECK (shear_coeff > 0),
    areal_density NUMERIC(8,3) NOT NULL CHECK (areal_density > 0),
    quality_grade VARCHAR(1) NOT NULL DEFAULT 'C' CHECK (quality_grade IN ('A', 'B', 'C'))
);

-- 피팅 세션
CREATE TABLE fitting_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id UUID NOT NULL REFERENCES stores(id),
    device_id UUID NOT NULL REFERENCES devices(id),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    avg_fps NUMERIC(5,2),
    p95_latency_ms NUMERIC(7,2),
    error_count INT DEFAULT 0,
    CHECK (ended_at IS NULL OR ended_at > started_at)
);
CREATE INDEX idx_fsessions_store ON fitting_sessions(store_id);
CREATE INDEX idx_fsessions_time ON fitting_sessions(started_at);

-- 피팅 이벤트
CREATE TABLE fitting_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES fitting_sessions(id) ON DELETE CASCADE,
    garment_id UUID NOT NULL REFERENCES garments(id),
    selected_size VARCHAR(8) NOT NULL,
    fit_class VARCHAR(16) NOT NULL
        CHECK (fit_class IN ('tight', 'slim', 'regular', 'relaxed', 'oversized')),
    fit_scores JSONB NOT NULL DEFAULT '{}',
    confidence NUMERIC(4,3) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_fevents_session ON fitting_events(session_id);
CREATE INDEX idx_fevents_garment ON fitting_events(garment_id);
CREATE INDEX idx_fevents_time ON fitting_events(timestamp);

-- 관리자
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL
        CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'),
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    role VARCHAR(16) NOT NULL DEFAULT 'viewer'
        CHECK (role IN ('admin', 'store_manager', 'viewer')),
    store_id UUID REFERENCES stores(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 8. 모듈 상세 설계

### 8.1 Vision Tracker (RTMPose)

- **검출**: RTMDet-nano (TensorRT) → 인물 바운딩 박스
- **포즈**: RTMPose-m (TensorRT) → 17/133 키포인트
- **세그멘테이션**: 키포인트 기반 간이 마스크 또는 별도 경량 세그멘테이션 모델
- **Depth 정렬**: RGB-Depth 캘리브레이션 매트릭스 적용
- **추적 실패 Fallback**: 3프레임 연속 신뢰도 < 0.3 → 이전 상태 감쇠 보간

### 8.2 Body State Estimator

> **상세 설계**: `docs/BODY_MEASUREMENT_PIPELINE.md` v2.0 참조

- **설치 캘리브레이션 (1회)**: 빈 방에서 바닥 Depth 프레임 → SVD 평면 피팅 → `floor_config.json` 저장. 런타임 RANSAC 불필요 (매장 고정 설치)
- **Depth Deprojection (매 프레임)**: RTMPose 2D 키포인트 + RealSense 깊이 → `rs2_deproject_pixel_to_point(color_intrinsics)` → 3D 실세계 좌표 (미터). 깊이 0 시 주변 탐색(radius=3)
- **키 추정**: 인물 Depth 실루엣 최상단 3D 점 → 바닥면(고정값) 수직 거리. HeightStabilizer EMA(α=0.1), 이상치 ±5cm 필터, 30프레임 수렴
- **T-pose 캘리브레이션 (2초)**: HMR 2.0 → SMPL β → SMPL-Anthropometry → 둘레 치수(가슴/허리/엉덩이) + √scale 키 보정
- **실시간**: RTMPose 키포인트 → Depth 역투영 → 3D 관절 거리 기반 선형 치수 (어깨/소매/몸통/인심) 갱신
- **칼만 필터**: 시간적 안정화 (떨림 제거)
- **SDF**: SMPL 메쉬에서 사전 계산된 룩업 테이블
- **재캘리브레이션 트리거**: 키 드리프트 ±5cm 5초 연속 | Depth 유효 < 80% 3초 연속
- **사용자 입력 없음**: 완전 자동 측정. 측정 수치는 일반 사용자에게 비표시 (디버그/매장직원 모드에서만)

### 8.3 Fit Engine

```
ease_r = garment_measure_r(size) - body_measure_r
effective_ease_r = ease_r + α_r × stretch_r - β_r × motion_amp
fit_score_r = sigmoid(k_r × effective_ease_r)

fit_score < 0.25 → "tight"
0.25~0.40 → "slim"
0.40~0.60 → "regular"
0.60~0.75 → "relaxed"
≥ 0.75 → "oversized"

overall = weighted_avg(fit_scores, weights={chest: 0.35, shoulder: 0.25, waist: 0.25, sleeve: 0.15})
recommendation = argmin_size(|overall_score(size) - 0.5|)
```

### 8.4 Physics Engine (Warp XPBD)

- **온라인**: `x_{t+1} = A(m,s)x_t + B(m,s)u_t + C·contact_t`
- **충돌**: Body SDF 기반 penetration depth → penalty + projection
- **관통률 > 1.5%**: 추가 projection 보정
- **재질 파라미터**: stretch, bending, shear, areal_density → XPBD 제약 계수에 매핑

### 8.5 Renderer (OpenGL + CUDA)

1. 의류 메쉬 OpenGL 렌더링 (조명 + 그림자 근사)
2. 카메라 프레임 위에 alpha blending 합성
3. 얼굴/손 보호 마스크 적용
4. Edge-aware blending
5. **CUDA-GL interop**: `cudaGraphicsMapResources` → PBO 업데이트 → 텍스처 갱신 → QOpenGLWidget 표시

---

## 9. 통신 및 데이터 플로우

### 9.1 파이프라인 내부: 직접 함수 호출

```python
# 단일 프로세스 내 직접 호출 (IPC 없음)
def frame_loop():
    capture_out = camera.capture()
    vision_out = vision_tracker.infer(capture_out)          # CUDA 스트림 1
    body_state = body_estimator.update(vision_out)          # CUDA 스트림 1
    fit_result = fit_engine.compute(body_state, garment)    # CPU (경량)
    physics_out = physics_engine.step(body_state, garment)  # CUDA 스트림 2
    renderer.render(capture_out, body_state, physics_out)   # CUDA 스트림 3 → GL
    qos.adjust(metrics)

    # 비동기로 Redis에 이벤트 발행 (non-blocking)
    redis.publish("fitting:events", serialize(fit_result))
```

### 9.2 파이프라인 ↔ API 서버: Redis Pub/Sub

```
파이프라인 프로세스 ──(PUBLISH)──→ Redis ──(SUBSCRIBE)──→ API 서버
                                    │
       피팅 이벤트, 메트릭          캐시된 의류 데이터
```

- 파이프라인이 매 피팅 이벤트를 Redis에 발행
- API 서버의 event_consumer가 구독 → PostgreSQL에 배치 저장
- 의류 데이터는 Redis에 캐시 → 파이프라인 시작 시 로드

### 9.3 API ↔ 관리 대시보드: REST

표준 REST API. 특별한 실시간 요구 없음 (대시보드는 폴링 또는 SSE로 갱신).

---

## 10. 배포 및 인프라

### 10.1 Docker Compose 구성

```yaml
# docker-compose.yml 서비스 구성

services:
  postgres:        # PostgreSQL 16 (포트 5432)
  redis:           # Redis 7 (포트 6379, AOF 활성화)

  pipeline:        # 파이프라인 + 미러 UI (GPU, 카메라 디바이스 마운트)
                   # NVIDIA Container Toolkit, DISPLAY 환경변수 전달
                   # runtime: nvidia, device_ids: ['0']

  api:             # FastAPI (포트 8000)
                   # depends_on: postgres, redis

  dashboard:       # React 빌드 결과물 (Nginx 서빙, 포트 3000)

  nginx:           # 리버스 프록시 (포트 80)
                   # / → dashboard, /api → api

  prometheus:      # 메트릭 수집 (포트 9090)
  dcgm-exporter:   # NVIDIA GPU 메트릭
  node-exporter:   # 시스템 메트릭
```

### 10.2 pipeline 컨테이너 특수 설정

```
# PySide6 + OpenGL이 Docker 내에서 동작하려면:
- DISPLAY 환경변수 전달 (X11 소켓 마운트)
- /tmp/.X11-unix 볼륨 마운트
- NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics,display
- 카메라 디바이스: /dev/video0 마운트
- privileged: true (또는 필요한 capabilities만 추가)
```

### 10.3 부팅 자동 시작

systemd 서비스로 `docker compose up -d` 등록. `RestartSec=10`, `Restart=always`.

### 10.4 업데이트/롤백

- Docker 이미지 태그 기반 버전 관리 (최근 3개 버전 유지)
- 모델 파일: 볼륨 마운트로 독립 업데이트
- DB 마이그레이션: Alembic upgrade/downgrade
- 롤백: `docker compose pull && docker compose up -d` (이전 태그)

---

## 11. 모니터링

### 11.1 수집 메트릭

| 카테고리 | 항목 | 수집 도구 |
|---------|------|----------|
| **파이프라인** | FPS, 모듈별 지연, 관통률, 추적 신뢰도 | prometheus_client (Python) |
| **GPU** | 온도, 사용률, VRAM, 전력 | NVIDIA DCGM Exporter |
| **시스템** | CPU, RAM, Disk I/O | Node Exporter |
| **비즈니스** | 세션 수, SKU 사용 빈도, 사이즈 분포 | 커스텀 Exporter |

### 11.2 알림

| 조건 | 심각도 |
|------|--------|
| GPU 온도 > 85°C | 경고 |
| GPU 온도 > 95°C | 긴급 (추론 중단) |
| 평균 FPS < 15 (1분) | 경고 |
| 컨테이너 재시작 > 3/h | 긴급 |
| 디스크 > 85% | 경고 |

### 11.3 개점 전 셀프테스트 (3분)

1. GPU 상태 (nvidia-smi)
2. 카메라 캡처 (10프레임)
3. RTMPose 추론 (더미 프레임)
4. Warp 물리 초기화
5. OpenGL 렌더링
6. DB/Redis 연결
7. End-to-end 파이프라인 (5프레임)
8. 결과 → Prometheus 메트릭

---

## 12. 보안

### 12.1 데이터 보호

| 데이터 | 정책 |
|--------|------|
| 사용자 원본 프레임 | **GPU 메모리에서만 처리, 저장 금지** |
| 피팅 이벤트 | PostgreSQL 90일 보관 (개인 식별 정보 없음) |
| 세션 집계 | 1년 보관 |
| 시스템 메트릭 | Prometheus 30일 |

### 12.2 접근 제어 (RBAC)

| 역할 | 권한 |
|------|------|
| admin | 전체 시스템 |
| store_manager | 담당 매장 SKU, 세션, 모니터링 |
| viewer | 모니터링 대시보드만 |
| device | 피팅 세션/이벤트 API만 (API 키 기반) |

### 12.3 API 보안

JWT, HTTPS, Rate Limiting, CORS 화이트리스트, SQLAlchemy 파라미터 바인딩, Pydantic 입력 검증, 감사 로그.

---

## 13. 팀 역할 및 일정

### 13.1 역할 분담 (6인)

| 역할 | 담당 |
|------|------|
| **CV/ML** | RTMPose/HMR 2.0 통합, TensorRT 변환, Vision Tracker |
| **물리/그래픽스** | Warp XPBD, OpenGL Renderer, CUDA-GL interop |
| **백엔드** | FastAPI, DB 설계/마이그레이션, 인증, Redis 이벤트 |
| **미러 UI** | PySide6 + QML, QOpenGLWidget, 터치 인터랙션 |
| **인프라/대시보드** | Docker, 모니터링, React 관리 대시보드, CI/CD |
| **PM/QA** | BDD 시나리오, Fit Engine, 통합 테스트, 성능 벤치마크 |

### 13.2 6주 일정

```
W1: 환경 구축 + 프로토타이핑
    - DB 스키마 + 마이그레이션 (백엔드)
    - RTMPose TensorRT 변환 테스트 (CV/ML)
    - Warp cloth sim 기초 실험 (물리)
    - PySide6 + QOpenGLWidget 기본 윈도우 (미러 UI)
    - Docker Compose 기본 구성 (인프라)
    - BDD 시나리오 작성 + Fit Engine 스펙 (PM)

W2: 핵심 모듈 구현
    - RTMPose + Depth 정렬 파이프라인 (CV/ML)
    - XPBD solver + 충돌 처리 (물리)
    - 의류 CRUD API + JWT 인증 (백엔드)
    - 카메라 프레임 → OpenGL 표시 (미러 UI)
    - React 대시보드 스캐폴딩 (인프라)
    - Fit Engine 구현 + 단위 테스트 (PM)

W3: 통합 시작
    - Body State Estimator + 캘리브레이션 (CV/ML)
    - 재질 파라미터 반영 + 렌더러 연결 (물리)
    - 피팅 세션/이벤트 API + Redis 이벤트 (백엔드)
    - QML 오버레이 (핏 정보, 사이즈 선택) (미러 UI)
    - 파이프라인 Docker + GPU 설정 (인프라)
    - 통합 테스트 시나리오 실행 (PM)

W4: 파이프라인 통합
    - CUDA 스트림 파이프라이닝 구현 (CV/ML + 물리 공동)
    - OpenGL Renderer + CUDA-GL interop (물리 + 미러 UI 공동)
    - QoS Controller 구현 (PM)
    - API 통합 테스트 + 에러 핸들링 (백엔드)
    - 모니터링 Prometheus + Grafana (인프라)
    - 성능 프로파일링 시작 (PM)

W5: 최적화 + 안정화
    - TensorRT 최적화 + 병목 해결 (CV/ML)
    - 물리 엔진 안정화 + 성능 튜닝 (물리)
    - 관리 대시보드 완성 (인프라)
    - 미러 UI 터치 반응성 + 상태 전환 (미러 UI)
    - Redis 이벤트 배치 처리 최적화 (백엔드)
    - BDD 전수 검증 + 사용자 테스트 (PM)

W6: 마감 + 데모
    - 버그 수정, 엣지 케이스 처리 (전원)
    - 셀프테스트 스크립트 (인프라)
    - 데모 데이터 시드 (백엔드)
    - 최종 성능 측정 (PM)
    - 발표 자료 + 문서 정리 (전원)
```

---

## 14. 리스크

| 리스크 | 확률 | 영향 | 완화 |
|--------|:---:|:---:|------|
| **30fps 미달** | 높음 | 높음 | QoS 강등으로 최소 20fps 보장. CUDA 스트림 오버래핑으로 처리량 극대화 |
| **Warp cloth sim 난이도** | 중간 | 높음 | W1-W2에 기초 실험. 최악: 정적 vertex displacement로 대체 |
| **PySide6 + OpenGL Docker 동작** | 중간 | 중간 | X11 소켓 마운트, NVIDIA Container Toolkit graphics 지원. 최악: Docker 외부 실행 |
| **CUDA-GL interop 구현** | 중간 | 높음 | NVIDIA 공식 샘플 코드 존재. 최악: CPU 경유 프레임 복사 (5-10ms 추가) |
| **QML 학습 곡선** | 중간 | 중간 | 키오스크 UI 복잡도 낮음 (버튼, 텍스트). Qt 공식 예제 풍부 |
| **RTMPose TensorRT 변환** | 낮음 | 중간 | rtmlib에 변환 스크립트 내장. 커뮤니티 검증됨 |

### 기술 검증 체크포인트

| 시점 | 검증 | Go/No-Go |
|------|------|----------|
| W2 | RTMPose + 카메라 통합 | 30fps 이상 포즈 추정 |
| W3 | Warp 기본 cloth sim | 단일 메쉬 실시간 변형 |
| W4 | 전체 파이프라인 연결 | 15fps 이상 end-to-end |
| W5 | 최적화 후 | **20fps 이상, p95 180ms 이하** |

---

## 15. Phase별 로드맵

### Phase A (6주) - 기술 타당성

- 상반신 티셔츠 S/M/L, 기본 재질 3군
- 20fps+, p95 180ms 이하
- PySide6 미러 UI + FastAPI + React 대시보드

### Phase B (8-10주) - 매장 파일럿 준비

- 24fps+, p95 120ms 이하
- 운영 대시보드 고도화
- 보조 고품질 경로 (Diffusion 스냅샷)
- 보안 감사 + 개인정보 검증

### Phase C (3-6개월) - 파일럿 운영

- 실매장 1-2곳
- 실사용 KPI 검증
- 사이즈 추천 보조
- 클라우드 gRPC 통신

### Phase D (6-12개월) - 확장

- 하반신 카테고리
- 멀티 브랜드 사이즈 맵핑
- 원격 모델 업데이트/롤백
- 다매장 배포 자동화

---

## 부록: 주요 라이브러리 버전

### Python (3.11+)

| 라이브러리 | 용도 |
|-----------|------|
| fastapi >= 0.109 | API 프레임워크 |
| uvicorn >= 0.27 | ASGI 서버 |
| sqlalchemy >= 2.0 | ORM |
| alembic >= 1.13 | 마이그레이션 |
| asyncpg >= 0.29 | PostgreSQL 비동기 드라이버 |
| redis >= 5.0 | Redis 클라이언트 |
| pydantic >= 2.5 | 데이터 검증 |
| python-jose >= 3.3 | JWT |
| structlog >= 24.1 | 구조화 로깅 |
| prometheus-client >= 0.20 | 메트릭 |
| PySide6 >= 6.6 | Qt 6 GUI (LGPL) |
| torch >= 2.2 | ML 프레임워크 |
| onnxruntime-gpu >= 1.17 | 추론 |
| warp-lang >= 1.1 | GPU 물리 |
| rtmlib >= 0.1 | RTMPose 경량 래퍼 |
| opencv-python-headless >= 4.9 | 이미지 처리 |
| moderngl >= 5.10 | OpenGL 래퍼 |
| msgpack >= 1.0 | 직렬화 (Redis) |
| pytest >= 8.0 | 테스트 |
| pytest-bdd >= 7.0 | BDD |

### Node.js (20+)

| 라이브러리 | 용도 |
|-----------|------|
| react >= 18.2 | UI |
| typescript >= 5.3 | 타입 |
| vite >= 5.0 | 빌드 |
| zustand >= 4.5 | 상태 관리 |
| @tanstack/react-query >= 5.0 | 서버 상태 |
| react-router-dom >= 6.21 | 라우팅 |
| axios >= 1.6 | HTTP |
| tailwindcss >= 3.4 | CSS |
| recharts >= 2.10 | 차트 |
| vitest >= 1.2 | 테스트 |
| @playwright/test >= 1.41 | E2E |
| eslint + prettier | 린팅 |

---

> **이 문서는 순수 기술적 최적해를 기준으로 작성되었다. 팀 역량에 따라 조정이 필요할 수 있으나, 기술적 타협의 근거를 명시하고 문서에 기록할 것.**

# AutoFit 기능개발명세서 Part A: 미러 디스플레이 / 파이프라인

> **문서 버전**: v1.0
> **작성일**: 2026-02-22
> **작성자**: AutoFit 프로젝트팀
> **상태**: 확정
> **관련 문서**: `plan.md`, `docs/TECH_STACK_AND_ARCHITECTURE.md`, `docs/REQUIREMENTS_SPECIFICATION.md`, `docs/BODY_MEASUREMENT_PIPELINE.md`, `docs/DTO_SPECIFICATION.md`

---

## 1. 문서 정보

### 1.1 문서 변경 이력

| 버전 | 날짜 | 작성자 | 변경 내용 |
|------|------|--------|----------|
| v1.0 | 2026-02-22 | AutoFit 팀 | 최초 작성 — Part A (미러 디스플레이/파이프라인) |

### 1.2 문서 목적

본 문서는 AutoFit 프로젝트의 **기능개발명세서 Part A**로, 미러 디스플레이 및 실시간 파이프라인 영역(A1~A9)의 상세 개발 명세를 정의한다. 각 기능의 입력/출력, 처리 로직, 성능 요건, BDD 시나리오, 예외 처리, 테스트 전략을 포함한다.

Part B(백엔드 API/인증/데이터)와 Part C(관리 대시보드/인프라/모니터링)는 별도 문서로 작성한다.

---

## 2. 전체 기능 목록 요약

### 2.1 기능 ID 체계

| 구분 | ID 범위 | 영역 | 담당 |
|------|---------|------|------|
| **Part A** | A1 ~ A9 | 미러 디스플레이 / 파이프라인 | CV/ML, 물리/그래픽스, 미러 UI |
| **Part B** | B1 ~ B7 | 백엔드 API / 인증 / 데이터 | 백엔드 |
| **Part C** | C1 ~ C6 | 관리 대시보드 / 인프라 / 모니터링 | 인프라/대시보드, PM/QA |

### 2.2 전체 기능 요약표

| ID | 기능명 | 설명 | 우선순위 | Phase |
|----|--------|------|:--------:|:-----:|
| **A1** | 카메라 캡처 및 프레임 관리 | RealSense D435i RGB+Depth 동시 캡처, GPU 업로드 | Must | A |
| **A2** | 포즈 추정 | RTMPose + TensorRT 실시간 관절 추정 | Must | A |
| **A3** | 체형 자동 측정 | T-포즈 기반 완전 자동 체형 측정 (Depth + HMR 2.0) | Must | A |
| **A4** | 핏 엔진 | 사이즈별 적합도 계산 및 추천 | Must | A |
| **A5** | 물리 시뮬레이션 | NVIDIA Warp XPBD GPU 의류 물리 시뮬레이션 | Must | A |
| **A6** | 실시간 렌더링 + 합성 | OpenGL 의류 렌더링, CUDA-GL interop 합성 | Must | A |
| **A7** | QoS 품질 자동 조절 | FPS 기반 5단계 품질 강등/복원 | Must | A |
| **A8** | 미러 UI (QML 오버레이) | PySide6 QOpenGLWidget + QML 오버레이 | Must | A |
| **A9** | RFID/바코드 스캐너 연동 | 스캐너 입력으로 의류 자동 선택 | Should | A |
| **B1** | 인증/인가 (JWT + RBAC) | 로그인, 토큰 갱신, 역할별 접근 제어 | Must | A |
| **B2** | 의류 관리 CRUD API | 의류/사이즈/재질 등록·조회·수정·삭제 | Must | A |
| **B3** | 피팅 세션 관리 API | 세션 생성·종료·조회 | Must | A |
| **B4** | 피팅 이벤트 기록 (Redis Pub/Sub) | Redis 이벤트 소비, 배치 DB 저장, REST 엔드포인트 | Must | A |
| **B5** | 매장/디바이스 관리 API | 매장·디바이스 CRUD, heartbeat | Must | A |
| **B6** | 대시보드 통계 API | 집계 쿼리, Redis 캐시, 통계 엔드포인트 | Must | A |
| **B7** | 헬스체크 및 모니터링 API | 헬스체크, Prometheus 메트릭 노출 | Must | A |
| **C1** | 대시보드 — 로그인/로그아웃 | JWT 인증 UI, Zustand 토큰 관리, Axios 인터셉터 | Must | A |
| **C2** | 대시보드 — 의류 SKU 관리 | 의류 목록·등록·편집·상세 페이지 | Must | A |
| **C3** | 대시보드 — 피팅 세션 모니터링 | 세션 목록·상세·필터링, SSE 실시간 | Must | A |
| **C4** | 대시보드 — 매장/디바이스 상태 | 매장 카드, 디바이스 상태 실시간 | Must | A |
| **C5** | 대시보드 — 성능 모니터링 | FPS/지연 차트, 임계치 경고 | Should | A |
| **C6** | 대시보드 — 사용자 관리 | admin 전용 사용자 CRUD, RBAC 연동 | Must | A |

### 2.3 기능 의존성 그래프

```mermaid
flowchart TB
    subgraph "Part A: 파이프라인 / 미러 디스플레이"
        A1[A1: 카메라 캡처]
        A2[A2: 포즈 추정]
        A3[A3: 체형 자동 측정]
        A4[A4: 핏 엔진]
        A5[A5: 물리 시뮬레이션]
        A6[A6: 렌더링 + 합성]
        A7[A7: QoS 자동 조절]
        A8[A8: 미러 UI]
        A9[A9: RFID/바코드]
    end

    subgraph "Part B: 백엔드 API"
        B1[B1: 인증/인가]
        B2[B2: 의류 CRUD]
        B3[B3: 피팅 세션]
        B4[B4: 피팅 이벤트/Redis]
        B5[B5: 매장/디바이스]
        B6[B6: 대시보드 통계]
        B7[B7: 헬스체크/모니터링]
    end

    subgraph "Part C: 대시보드"
        C1[C1: 로그인/로그아웃]
        C2[C2: 의류 SKU 관리]
        C3[C3: 세션 모니터링]
        C4[C4: 매장/디바이스 상태]
        C5[C5: 성능 모니터링]
        C6[C6: 사용자 관리]
    end

    %% Part A 내부 의존성
    A1 --> A2
    A2 --> A3
    A1 --> A3
    A3 --> A4
    A3 --> A5
    A1 --> A6
    A5 --> A6
    A6 --> A8
    A4 --> A8
    A7 --> A5
    A7 --> A6
    A9 --> B2

    %% Part A → Part B 의존성
    A4 --> B4
    A3 --> B4

    %% Part B 내부 의존성
    B1 --> B2
    B1 --> B3
    B1 --> B5
    B1 --> B6
    B3 --> B6
    B4 --> B3

    %% Part C 의존성 (대시보드)
    B1 --> C1
    B2 --> C2
    B3 --> C3
    B5 --> C4
    B6 --> C5
    B1 --> C6
```

---

## 3. Phase별 구현 로드맵

### 3.1 Phase A: 핵심 기능 (W2 ~ W7)

| 주차 | 파이프라인/미러 주요 작업 | 완료 기준 |
|:----:|------------------------|----------|
| W2 | A1 카메라 캡처 + A2 RTMPose TensorRT 변환 + A8 PySide6 기본 윈도우 | RTMPose 30fps+ 추론, 카메라 프레임 표시 |
| W3 | A3 Depth Deprojection + 키 추정 + 선형 치수 + A5 Warp 기초 실험 | 단일 메쉬 GPU 변형, 키 추정 동작 |
| W4 | A3 T-pose 캘리브레이션 + SMPL 둘레 + A4 핏 엔진 + A5 충돌 처리 + A6 렌더러 연결 | 파이프라인 E2E 15fps |
| W5 | A6 CUDA-GL interop + A7 QoS Controller + CUDA 스트림 파이프라이닝 | 20fps+, QoS 강등 동작 |
| W6 | A8 QML 오버레이 완성 + A9 스캐너 연동 + 최적화 + 안정화 | 24fps, BDD 전수 통과 |
| W7 | 버그 수정, 데모 준비 | 데모 레디 |

### 3.2 Phase B: 고도화 (프로젝트 범위 외)

- 하반신 의류 지원 (스트레이트 팬츠)
- 다이나믹 재질 파라미터 고도화
- Diffusion 기반 고품질 스냅샷 보조 경로
- Reduced-Order 물리 모델 (사전 FEM 데이터 기반)

### 3.3 Phase C: 파일럿 (프로젝트 범위 외)

- 멀티 브랜드 사이즈 매핑
- 다매장 원격 관리
- 원격 모델 업데이트/롤백
- SHAPY 기반 체형 측정 개선

---

## 4. 파이프라인/미러 디스플레이 기능 상세

### A1. 카메라 캡처 및 프레임 관리

**설명**: Intel RealSense D435i RGB(1080p/30fps) + Depth(640x480/30fps) 동시 캡처. Depth를 Color에 정렬(align_to_color)하여 동일 좌표계에서 처리. GPU 업로드 후 `torch.Tensor`로 변환.

**소스 파일**: `pipeline/vision/camera.py`

**관련 요구사항**: FR-001, FR-002, NFR-001

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| RealSense 스트림 | `rs.pipeline` | USB 3.2 연결 카메라 하드웨어 |
| `floor_config.json` | JSON | 설치 시 캘리브레이션 결과 (intrinsics, 바닥면) |

#### 처리

1. `rs.pipeline` 초기화 → RGB 1080p + Depth 640x480 동시 스트림 설정
2. `rs.align(rs.stream.color)` 로 Depth → Color 정렬
3. Temporal/Spatial 필터로 Depth 노이즈 감소
4. RGB 프레임을 `torch.Tensor`로 GPU 업로드 (CUDA pinned memory)
5. Depth 프레임을 `numpy.ndarray`(float32, 미터)로 변환
6. 프레임 ID, 타임스탬프 기록

#### 출력

```python
@dataclass
class CaptureOutput:
    frame_rgb: torch.Tensor       # [3, H, W] GPU, float32, 0-1
    frame_depth: np.ndarray       # [H, W] CPU, float32, 미터
    depth_frame_rs: rs.depth_frame # RealSense 원본 (deprojection용)
    intrinsics: rs.intrinsics     # Color 카메라 내부 파라미터
    timestamp_ns: int             # 나노초 타임스탬프
    frame_id: int                 # 단조 증가 프레임 번호
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| 캡처 + GPU 업로드 지연 | ≤3ms | ≤5ms |
| 프레임 드롭률 | ≤1% | ≤3% |

#### BDD 시나리오

```gherkin
Feature: A1 카메라 캡처 및 프레임 관리

  Scenario: 정상 캡처
    Given 카메라가 USB 3.2로 연결된 상태
    When 캡처를 시작하면
    Then RGB(1080p) + Depth(640x480) 프레임이 동시에 수신되어야 한다
    And frame_rgb는 GPU torch.Tensor 형식이어야 한다
    And frame_depth는 미터 단위 float32 배열이어야 한다

  Scenario: 카메라 미연결
    Given 카메라가 연결되지 않은 상태
    When 캡처를 시도하면
    Then "카메라 연결을 확인해주세요" 에러 메시지가 표시되어야 한다
    And 미러 모드(카메라 없이 대기 화면)로 전환되어야 한다

  Scenario: 캡처 중 연결 끊김
    Given 캡처가 진행 중인 상태
    When 카메라 연결이 끊기면
    Then 3회 재연결을 시도해야 한다
    And 재연결 실패 시 QoS L4(미러 모드)로 강등되어야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| 카메라 미연결 | 에러 로깅 → 대기 화면 표시 → 5초 간격 재탐지 |
| 연결 끊김 | 3회 재연결 시도 (1초 간격) → 실패 시 QoS L4 |
| Depth 프레임 누락 | RGB만으로 이전 Depth 유지, 로그 경고 |
| USB 대역폭 부족 | 해상도 자동 강등 (720p) |

#### 테스트

- **단위 테스트**: Mock 카메라로 프레임 생성/변환 검증
- **통합 테스트**: 실 카메라 연결 후 100프레임 연속 캡처, 드롭률 측정
- **파일**: `pipeline/tests/test_camera.py`

---

### A2. 포즈 추정 (RTMPose + TensorRT)

**설명**: 실시간 인체 관절(17개 COCO 키포인트) 추정. RTMDet으로 인물 검출 후 RTMPose-m으로 키포인트 추정. TensorRT FP16 최적화. Kalman 필터로 시간적 안정화.

**소스 파일**: `pipeline/vision/tracker.py`

**관련 요구사항**: FR-002, FR-014, NFR-001, NFR-003

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| `frame_rgb` | `torch.Tensor [3,H,W]` | CaptureOutput.frame_rgb |

#### 처리

1. **RTMDet** (TensorRT FP16): 인물 바운딩 박스 검출
2. **RTMPose-m** (TensorRT FP16): 바운딩 박스 내 17개 키포인트 추정
3. **Kalman 필터**: 키포인트별 위치/속도 예측 → 관측값 업데이트
4. **세그멘테이션 마스크**: 인물 영역 이진 마스크 (렌더링 합성용)

#### 출력

```python
@dataclass
class VisionOutput:
    keypoints_2d: np.ndarray     # [17, 3] — (u, v, confidence)
    bbox: np.ndarray             # [4] — (x1, y1, x2, y2)
    segmentation: np.ndarray     # [H, W] — 이진 마스크
    confidence: float            # 전체 추적 신뢰도 (0-1)
    person_detected: bool        # 인물 존재 여부
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| RTMDet + RTMPose 추론 | ≤10ms | ≤15ms |
| 키포인트 정확도 (COCO AP) | ≥75% | ≥70% |

#### BDD 시나리오

```gherkin
Feature: A2 포즈 추정

  Scenario: 단일 인물 포즈 추정
    Given RGB 프레임에 인물이 1명 존재하는 상태
    When 포즈 추정을 실행하면
    Then 17개 키포인트가 검출되어야 한다
    And 각 키포인트의 confidence가 0.5 이상이어야 한다

  Scenario: 인물 미존재
    Given RGB 프레임에 인물이 없는 상태
    When 포즈 추정을 실행하면
    Then person_detected가 false여야 한다
    And 이전 프레임의 키포인트를 유지해야 한다

  Scenario: 부분 가림
    Given 인물의 일부(한쪽 팔)가 가려진 상태
    When 포즈 추정을 실행하면
    Then 가려진 부위의 confidence가 낮게 출력되어야 한다
    And Kalman 필터가 가려진 부위의 위치를 예측해야 한다

  Scenario: 멀티 인물
    Given RGB 프레임에 인물이 2명 이상 존재하는 상태
    When 포즈 추정을 실행하면
    Then 가장 큰 bbox의 인물만 추적해야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| 멀티 인물 | 가장 큰 bbox만 선택, 나머지 무시 |
| 부분 가림 | Kalman 필터 예측값 사용 (최대 0.5초) |
| 추적 실패 (5초 이상) | QoS L4 강등, 사용자 이탈 판정 |
| TensorRT 엔진 로드 실패 | ONNX Runtime 폴백 (성능 저하 감수) |

#### 테스트

- **단위 테스트**: 더미 프레임으로 키포인트 형식/범위 검증
- **통합 테스트**: 실 카메라 + TensorRT 엔진 10초 연속 추론, FPS 측정
- **벤치마크**: `pipeline/tests/bench_tracker.py`
- **파일**: `pipeline/tests/test_tracker.py`

---

### A3. 체형 자동 측정 (T-포즈 기반)

**설명**: T-포즈 2초 동안 완전 자동 체형 측정. 사용자 입력 제로. Depth 역투영으로 키(cm)와 선형 치수를 산출하고, HMR 2.0 + SMPL-Anthropometry로 둘레 치수를 추출한다.

**소스 파일**: `pipeline/vision/body_estimator.py`

**관련 요구사항**: FR-012~FR-018, NFR-005

**상세 알고리즘**: `docs/BODY_MEASUREMENT_PIPELINE.md` v2.0 참조

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| `VisionOutput` | dataclass | A2 출력 (키포인트, bbox, 세그멘테이션) |
| `CaptureOutput` | dataclass | A1 출력 (Depth 프레임, intrinsics) |
| `floor_config` | dict | 설치 캘리브레이션 (바닥면, intrinsics) |

#### 처리

1. **T-포즈 감지**: 양팔 수평 판정 (어깨-팔꿈치-손목 각도 180° ±15°)
2. **60프레임 수집**: T-포즈 유지 2초 동안 프레임 축적
3. **키 추정**: Depth 실루엣 최상단 → 바닥면(설치 시 고정값) 수직 거리 + EMA(alpha=0.1)
4. **선형 치수**: 3D 키포인트 유클리드 거리 (어깨너비, 소매길이, 몸통길이, 인심)
5. **HMR 2.0 추론**: T-포즈 대표 프레임 1장 → SMPL shape beta[10] 추출
6. **SMPL-Anthropometry**: SMPL 메쉬 → 수평면 절단 → 가슴/허리/엉덩이 둘레
7. **스케일 보정**: `scale = sqrt(measured_height / smpl_height)` → 둘레에 적용

#### 출력

```python
@dataclass
class BodyMeasurements:
    height_cm: float          # Depth 기반 키
    shoulder_cm: float        # 3D 키포인트 어깨너비
    chest_cm: float           # SMPL 둘레 (스케일 보정)
    waist_cm: float           # SMPL 둘레 (스케일 보정)
    hip_cm: float             # SMPL 둘레 (스케일 보정)
    sleeve_cm: float          # 3D 키포인트 소매길이
    inseam_cm: float          # 3D 키포인트 인심
    torso_cm: float           # 3D 키포인트 몸통길이
    smpl_beta: np.ndarray     # [10] SMPL shape 파라미터
    confidence: float         # 전체 측정 신뢰도 (0-1)

@dataclass
class BodyState:
    measurements: BodyMeasurements
    body_sdf: torch.Tensor    # SMPL 기반 SDF (물리 충돌용)
    proxy_mesh: np.ndarray    # SMPL 메쉬 vertices [V, 3]
    joint_positions: np.ndarray  # 3D 관절 위치 [17, 3]
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| T-포즈 수집 | 2초 (60프레임) | 2초 |
| HMR 2.0 추론 | ≤500ms (1회) | ≤1000ms |
| 키 추정 오차 | ±2cm | ±3cm |
| 사이즈 분류 정확도 | ≥80% | ≥75% |

#### BDD 시나리오

```gherkin
Feature: A3 체형 자동 측정

  Scenario: T-포즈 완료
    Given 사용자가 T-포즈(양팔 수평)를 취한 상태
    When 2초 동안 T-포즈를 유지하면
    Then 체형 측정이 완료되어야 한다
    And confidence가 0.7 이상이어야 한다
    And height_cm, shoulder_cm, chest_cm 등 8개 치수가 모두 출력되어야 한다

  Scenario: T-포즈 불안정
    Given 사용자가 T-포즈를 취했으나 흔들리는 상태
    When 2초 내에 안정적 60프레임을 수집하지 못하면
    Then "양팔을 좀 더 벌려주세요" 재시도 안내 UI를 표시해야 한다

  Scenario: Depth 센서 오류
    Given T-포즈 중 Depth 유효율이 50% 미만인 상태
    When 체형 측정을 시도하면
    Then 키포인트 기반 추정만 수행해야 한다
    And confidence를 0.5 이하로 설정해야 한다

  Scenario: HMR 2.0 추론 실패
    Given T-포즈 완료 후 HMR 2.0 추론 시
    When 모델 추론이 실패하면
    Then 기본 체형 프리셋(한국 성인 남성 평균)을 사용해야 한다
    And confidence를 0.3으로 설정해야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| T-포즈 미감지 10초 | T-포즈 없이 기본 사이즈 추천 (정확도 저하 안내) |
| Depth 유효율 50% 미만 | 키포인트 기반 추정만, confidence 하향 |
| HMR 2.0 추론 실패 | 기본 체형 프리셋 (한국 성인 평균) 사용 |
| 키 추정값 범위 초과 | 1.20~2.20m 외 → 무효 처리, 이전 값 유지 |
| 키 드리프트 ±5cm 5초 | 재캘리브레이션 자동 요청 |

#### 테스트

- **단위 테스트**: Mock 키포인트/Depth로 키 추정, 선형 치수 검증
- **단위 테스트**: SMPL beta → 둘레 추출 → 스케일 보정 검증
- **통합 테스트**: 실 카메라 T-포즈 → 전체 파이프라인 측정 → 줄자 실측 비교
- **파일**: `pipeline/tests/test_body_estimator.py`

---

### A4. 핏 엔진 (사이즈 적합도 계산)

**설명**: 체형 측정값과 의류 사이즈 치수를 비교하여 부위별 핏 스코어, 핏 클래스, 전체 적합도를 산출하고 최적 사이즈를 추천한다.

**소스 파일**: `pipeline/physics/fit_engine.py`

**관련 요구사항**: FR-027~FR-032

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| `BodyMeasurements` | dataclass | A3 출력 |
| `GarmentSize` | DB 모델 | 의류 사이즈별 치수 (chest_cm, shoulder_cm 등) |
| `GarmentMaterial` | DB 모델 | 재질 파라미터 (stretch_warp, stretch_weft 등) |

#### 처리

```
1. 부위별 ease 계산:
   ease_r = garment_measure_r(size) - body_measure_r

2. 재질/동작 보정:
   effective_ease_r = ease_r + alpha_r * stretch_r - beta_r * motion_amplitude

3. 핏 스코어 (sigmoid 정규화):
   fit_score_r = sigmoid(k_r * effective_ease_r)

4. 핏 클래스 분류:
   < 0.25 → tight
   0.25 ~ 0.40 → slim
   0.40 ~ 0.60 → regular
   0.60 ~ 0.75 → relaxed
   >= 0.75 → oversized

5. 전체 핏:
   overall_score = weighted_avg(weights={chest:0.35, shoulder:0.25, waist:0.25, sleeve:0.15})

6. 사이즈 추천:
   recommendation = argmin_size(|overall_score(size) - 0.5|)
```

#### 출력

```python
@dataclass
class FitResult:
    fit_scores: dict[str, float]      # 부위별 핏 스코어 (0-1)
    fit_classes: dict[str, str]       # 부위별 핏 클래스
    overall_score: float              # 전체 핏 스코어
    overall_class: str                # 전체 핏 클래스
    confidence: float                 # 체형 측정 신뢰도 전파
    recommendation: str               # 추천 사이즈 (S/M/L/XL)
    all_sizes: dict[str, dict]        # 모든 사이즈별 결과
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| 단일 사이즈 계산 | ≤0.5ms | ≤1ms |
| 전체 사이즈(4종) 계산 | ≤2ms | ≤4ms |

#### BDD 시나리오

```gherkin
Feature: A4 핏 엔진

  Scenario: Regular 핏 판정
    Given 체형 측정값이 chest=95cm인 상태
    When 의류 M사이즈 chest=100cm과 비교하면
    Then fit_class가 "regular"이어야 한다

  Scenario: 사이즈 추천
    Given 체형 측정이 완료된 상태
    When 모든 사이즈(S/M/L/XL)와 비교하면
    Then overall_score가 0.5에 가장 가까운 사이즈를 추천해야 한다

  Scenario: 재질 보정 반영
    Given 동일한 체형과 사이즈일 때
    When 재질이 stretch_blend(신축성 높음)이면
    Then cotton_woven 대비 effective_ease가 증가해야 한다
    And fit_class가 한 단계 이상 여유로워져야 한다

  Scenario: 신뢰도 전파
    Given 체형 측정 confidence가 0.5인 상태
    When 핏 계산을 수행하면
    Then FitResult.confidence도 0.5 이하여야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| 체형 측정값 누락 (일부 부위) | 해당 부위 가중치를 0으로, 나머지 재정규화 |
| 의류 사이즈 데이터 없음 | "사이즈 정보 없음" 표시, 시뮬레이션만 제공 |
| confidence < 0.3 | "측정 정확도가 낮습니다" 경고 표시 |

#### 테스트

- **단위 테스트**: 다양한 체형/사이즈 조합에 대한 핏 클래스 검증
- **단위 테스트**: 재질 파라미터 변경 시 effective_ease 변화 검증
- **단위 테스트**: 추천 사이즈 로직 검증 (경계값 포함)
- **파일**: `pipeline/tests/test_fit_engine.py`

---

### A5. 물리 시뮬레이션 (NVIDIA Warp XPBD)

**설명**: GPU 기반 의류 물리 시뮬레이션. 중력, 의류-인체 충돌, 재질별 물성(신축/굽힘/전단) 반영. Body SDF로 관통 감지 및 보정.

**소스 파일**: `pipeline/physics/warp_engine.py`, `pipeline/physics/collision.py`

**관련 요구사항**: FR-019~FR-022, NFR-001

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| `BodyState` | dataclass | A3 출력 (body_sdf, proxy_mesh) |
| `GarmentMaterial` | DB 모델 | 재질 파라미터 |
| 의류 메쉬 | numpy/warp | vertices, faces, UV |

#### 처리

1. **XPBD Solver 초기화**: 의류 메쉬 → Warp 파티클 시스템 변환
2. **제약 조건 설정**:
   - 거리 제약 (distance constraint): 엣지 길이 유지
   - 벤딩 제약 (bending constraint): 면 간 각도 → bending_stiffness 매핑
   - 전단 제약 (shear constraint): 대각선 변형 제한
3. **재질 매핑**: `GarmentMaterial` → XPBD 제약 계수
   - stretch_warp/weft → 거리 제약 강도
   - bending_stiffness → 벤딩 제약 강도
   - areal_density → 파티클 질량
4. **Body SDF 충돌**: SDF 부호 거리 < 임계값 → penalty force + projection
5. **서브스텝 실행**: QoS 레벨에 따라 2~8 substep

#### 출력

```python
@dataclass
class PhysicsOutput:
    garment_vertices: np.ndarray    # [V, 3] 변형된 메쉬 정점
    garment_normals: np.ndarray     # [V, 3] 법선 벡터
    penetration_ratio: float        # 관통 비율 (0-1)
    simulation_time_ms: float       # 시뮬레이션 소요 시간
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| 물리 스텝 지연 (8 substep) | ≤6ms | ≤10ms |
| 관통 비율 | ≤1.5% | ≤3% |
| 메쉬 해상도 | 500~1000 vertex | 300 vertex |

#### QoS 레벨별 동작

| QoS | substep | 충돌 해상도 | 재질 반영 | 비고 |
|:---:|:-------:|:---------:|:--------:|------|
| L0 | 8 | 풀 | O | 최고 품질 |
| L1 | 4 | 풀 | O | 약간 강등 |
| L2 | 2 | 절반 | O | 빠른 동작 시 아티팩트 가능 |
| L3 | 0 | - | X | 시뮬 비활성, 정적 텍스처 |
| L4 | 0 | - | X | 카메라 미러만 |

#### BDD 시나리오

```gherkin
Feature: A5 물리 시뮬레이션

  Scenario: 기본 물리 시뮬레이션
    Given 의류 메쉬가 로드된 상태
    When 물리 시뮬레이션을 실행하면
    Then garment_vertices가 갱신되어야 한다
    And penetration_ratio가 3% 이하여야 한다

  Scenario: 재질별 거동 차이
    Given 동일한 의류 메쉬에 대해
    When Knit(신축성 높음)과 Cotton Woven(신축성 낮음)으로 시뮬레이션하면
    Then 두 재질의 garment_vertices가 다르게 출력되어야 한다

  Scenario: QoS L2 자동 전환
    Given FPS가 15fps 미만인 상태
    When QoS L2로 강등되면
    Then substep이 2로 감소해야 한다
    And simulation_time_ms가 L0 대비 감소해야 한다

  Scenario: 사이즈 전환
    Given M 사이즈로 시뮬레이션 중인 상태
    When L 사이즈로 전환하면
    Then 0.5초 이내에 새 사이즈 메쉬로 시뮬레이션이 시작되어야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| 관통 비율 > 5% | 추가 projection 보정 2회 실행 |
| 시뮬레이션 발산 (NaN) | 메쉬 초기 위치로 리셋, 1프레임 스킵 |
| Warp 커널 실패 | QoS L3로 강등 (정적 텍스처) |
| 메쉬 파일 로드 실패 | 기본 도형(원통) 메쉬로 대체 |

#### 테스트

- **단위 테스트**: 고정 입력 → 관통률 검증, substep별 시간 측정
- **통합 테스트**: 실 메쉬 + BodyState → 10초 연속 시뮬, 안정성 검증
- **벤치마크**: `pipeline/tests/bench_warp_engine.py`
- **파일**: `pipeline/tests/test_warp_engine.py`

---

### A6. 실시간 렌더링 + 합성

**설명**: 물리 엔진 출력 메쉬를 OpenGL(moderngl)로 렌더링하고, 카메라 영상 위에 합성. CUDA-GL interop으로 GPU 내 제로카피 프레임 전달. 얼굴/손 오클루전 마스크 적용.

**소스 파일**: `pipeline/rendering/gl_renderer.py`, `pipeline/rendering/compositor.py`, `pipeline/rendering/cuda_gl_interop.py`

**관련 요구사항**: FR-023~FR-026, NFR-001, NFR-003

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| `PhysicsOutput` | dataclass | A5 출력 (변형된 메쉬) |
| `CaptureOutput.frame_rgb` | `torch.Tensor` | 카메라 RGB 프레임 |
| `VisionOutput.segmentation` | `np.ndarray` | 인물 세그멘테이션 마스크 |
| `VisionOutput.keypoints_2d` | `np.ndarray` | 얼굴/손 오클루전용 키포인트 |

#### 처리

1. **OpenGL 메쉬 렌더링**: Phong/Blinn-Phong 라이팅 + 텍스처 매핑
2. **알파 블렌딩**: 렌더링된 의류 → 카메라 프레임 위 합성
3. **얼굴/손 오클루전**: 키포인트 기반 마스크 → 얼굴/손이 의류 위에 표시
4. **Edge-aware 블렌딩**: Guided filter로 의류 경계 부드럽게 처리
5. **CUDA-GL interop**: `cudaGraphicsGLRegisterBuffer` → PBO → 텍스처 갱신

#### 출력

```python
@dataclass
class RenderOutput:
    composited_texture: int       # OpenGL 텍스처 ID (GPU)
    render_time_ms: float         # 렌더링 소요 시간
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| 렌더링 + 합성 | ≤8ms | ≤12ms |
| CUDA-GL interop 전달 | ≤1ms | ≤2ms |

#### BDD 시나리오

```gherkin
Feature: A6 실시간 렌더링 + 합성

  Scenario: 의류 합성
    Given 물리 시뮬레이션이 완료된 상태
    When 렌더링을 실행하면
    Then 의류가 카메라 영상 위에 자연스럽게 합성되어야 한다

  Scenario: 얼굴/손 오클루전
    Given 합성 프레임에서 얼굴/손 영역이 존재하는 상태
    When 오클루전 마스크를 적용하면
    Then 얼굴과 손이 의류 위에 표시되어야 한다

  Scenario: CUDA-GL interop 제로카피
    Given CUDA 메모리에 렌더링 결과가 있는 상태
    When OpenGL 텍스처로 전달하면
    Then CPU 메모리 복사 없이 전달되어야 한다
    And 전달 지연이 1ms 이하여야 한다

  Scenario: CUDA-GL interop 등록 실패 시 폴백
    Given CUDA-GL interop 등록이 실패한 상태
    When 렌더링 결과를 OpenGL 텍스처로 전달하면
    Then CPU 경유 프레임 복사 폴백이 동작해야 한다
    And 합성 프레임이 정상 출력되어야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| OpenGL 컨텍스트 손실 | 컨텍스트 재생성, 셰이더 재컴파일 |
| CUDA-GL 등록 실패 | CPU 경유 프레임 복사 폴백 (+5-10ms) |
| 텍스처 로드 실패 | 기본 색상 (회색) 적용 |

#### 테스트

- **단위 테스트**: Mock 메쉬/텍스처로 렌더 파이프라인 검증
- **통합 테스트**: 물리 출력 → 렌더 → 합성 → 프레임 시각 검증
- **파일**: `pipeline/tests/test_renderer.py`

---

### A7. QoS 품질 자동 조절

**설명**: FPS 모니터링 기반 5단계 품질 자동 강등/복원. FPS 저하 시 렌더링 해상도, 물리 substep, 기능을 단계적으로 낮추어 최소 프레임레이트를 보장한다.

**소스 파일**: `pipeline/core/qos_controller.py`

**관련 요구사항**: FR-064, FR-068, NFR-001, NFR-006, NFR-008

#### 처리

| 레벨 | FPS 조건 | 렌더 해상도 | 물리 substep | 기타 | 복원 조건 |
|:----:|:--------:|:---------:|:-----------:|------|----------|
| **L0** | ≥24, p95 ≤120ms | 1080p | 8 | 풀 기능 | - |
| **L1** | 20~24 | 720p | 8 | 렌더 해상도만 강등 | L0 조건 10초 유지 |
| **L2** | 15~20 | 720p | 2 | 충돌 해상도 절반 | L1 조건 10초 유지 |
| **L3** | <15 | 720p | 0 | 물리 비활성, 정적 텍스처 | L2 조건 10초 유지 |
| **L4** | 추적 실패/GPU 과열 | 원본 | 0 | 카메라 미러 + 에러 메시지 | 추적 복구 + L3 조건 10초 |

**강등 정책**:
- FPS 1초 이동평균 기반 판정
- 강등은 즉시 (1초 이내)
- 복원은 상위 레벨 FPS 조건을 10초 유지해야 1단계씩 복원 (히스테리시스)

**GPU 과열 보호**:
- 85도 초과: 경고 로깅
- 95도 초과: 추론 중단, L4 강등

#### BDD 시나리오

```gherkin
Feature: A7 QoS 품질 자동 조절

  Scenario: FPS 저하 시 자동 강등
    Given FPS가 24fps 이상인 L0 상태
    When FPS가 22fps로 떨어지면
    Then QoS가 L1으로 강등되어야 한다
    And 렌더 해상도가 720p로 전환되어야 한다

  Scenario: 복원 히스테리시스
    Given QoS가 L1인 상태
    When FPS가 24fps 이상을 10초 유지하면
    Then QoS가 L0으로 복원되어야 한다

  Scenario: GPU 과열 보호
    Given GPU 온도가 95도를 초과하는 상태
    When QoS Controller가 확인하면
    Then 즉시 L4로 강등되어야 한다
    And "GPU 과열 — 시스템 보호 모드" 메시지가 표시되어야 한다
```

#### 테스트

- **단위 테스트**: FPS 시퀀스 → 레벨 전환 로직 검증
- **단위 테스트**: 히스테리시스 (10초 유지) 검증
- **파일**: `pipeline/tests/test_qos_controller.py`

---

### A8. 미러 UI (QML 오버레이)

**설명**: PySide6 QOpenGLWidget 위에 QML 오버레이로 사이즈 추천, 핏 정보, 측정 가이드 등 UI를 표시한다. Python에서 QML 프로퍼티 바인딩으로 데이터를 전달한다.

**소스 파일**: `pipeline/display/gl_widget.py`, `pipeline/display/overlay_bridge.py`, `pipeline/ui/main.qml`

**관련 요구사항**: FR-003~FR-011

#### UI 구성 요소

| 컴포넌트 | QML 파일 | 설명 |
|----------|---------|------|
| 메인 레이아웃 | `main.qml` | 전체 화면 구성, 상태 머신 |
| 캘리브레이션 가이드 | `CalibrationGuide.qml` | T-포즈 안내 오버레이, 진행 바 |
| 사이즈 선택 바 | `SizeSelector.qml` | S/M/L/XL 터치 버튼 바 |
| 핏 오버레이 | `FitOverlay.qml` | 부위별 핏 클래스 표시 (반투명) |
| 의류 정보 카드 | `GarmentInfo.qml` | 브랜드, SKU, 재질, 신뢰도 |
| 상태 바 | `StatusBar.qml` | FPS, QoS 레벨 (디버그 모드) |
| 사이즈 추천 배지 | `RecommendBadge.qml` | 추천 사이즈 강조 표시 |

#### 화면 상태 머신

```
IDLE (대기) → DETECTING (인물 감지) → CALIBRATING (T-포즈 캘리브레이션)
    → FITTING (가상 피팅) → IDLE (30초 미감지 후)
```

#### 처리

1. **QOpenGLWidget**: CUDA-GL interop으로 받은 합성 프레임을 전체 화면에 표시
2. **QML 오버레이**: QOpenGLWidget 위에 반투명 QML 레이어
3. **Python→QML 바인딩**: `overlay_bridge.py`에서 `QObject` 프로퍼티로 핏 결과, 측정 상태 전달
4. **터치 입력**: QML 터치 이벤트 → Python 콜백 (사이즈 선택, 의류 전환)

#### BDD 시나리오

```gherkin
Feature: A8 미러 UI

  Scenario: 대기 → 감지 전환
    Given 미러가 IDLE(대기) 상태
    When 사용자가 카메라 시야에 진입하면
    Then DETECTING 상태로 전환되어야 한다
    And T-포즈 가이드가 표시되어야 한다

  Scenario: 캘리브레이션 진행 표시
    Given CALIBRATING 상태
    When T-포즈를 유지하는 동안
    Then 진행 바가 0%에서 100%로 증가해야 한다

  Scenario: 핏 정보 표시
    Given FITTING 상태에서 핏 결과가 생성되면
    When FitOverlay가 갱신되면
    Then 부위별 핏 클래스가 한국어로 표시되어야 한다
    And 추천 사이즈 배지가 표시되어야 한다

  Scenario: 사이즈 터치 전환
    Given 사이즈 선택 바에서 M이 선택된 상태
    When 사용자가 L을 터치하면
    Then 0.5초 이내에 L 사이즈 피팅 결과가 반영되어야 한다

  Scenario: 세션 자동 종료
    Given FITTING 상태에서 사용자가 이탈한 상태
    When 30초 동안 인물이 감지되지 않으면
    Then 세션을 종료하고 IDLE 상태로 전환되어야 한다
```

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| QML 오버레이 렌더링 | ≤2ms | ≤4ms |
| 상태 전환 반응 시간 | ≤500ms | ≤1000ms |
| 터치 입력 → UI 반영 | ≤100ms | ≤200ms |

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| QML 엔진 초기화 실패 | 에러 로깅 → OpenGL 프레임만 표시 (오버레이 없이) |
| Python→QML 바인딩 데이터 null | 기본값("--") 표시, 이전 유효 데이터 유지 |
| 터치 입력 무응답 | 5초 후 터치 이벤트 큐 초기화 + 재바인딩 |
| QOpenGLWidget 프레임 드롭 | 이전 프레임 유지, QoS Controller에 통보 |

#### 테스트

- **단위 테스트**: 상태 머신 전환 로직 검증
- **통합 테스트**: QML 렌더링 + 데이터 바인딩 검증
- **파일**: `pipeline/tests/test_display.py`

---

### A9. RFID/바코드 스캐너 연동

**설명**: USB HID 방식 RFID/바코드 스캐너로 의류 태그를 스캔하면 SKU 코드를 인식하여 해당 의류의 3D 메쉬, 사이즈, 재질 데이터를 자동 로드한다.

**소스 파일**: `pipeline/display/scanner.py`

**관련 요구사항**: FR-005

#### 입력

| 항목 | 타입 | 설명 |
|------|------|------|
| USB HID 입력 | 키보드 이벤트 | 스캐너가 키보드처럼 SKU 코드를 입력 |

#### 처리

1. USB HID 키보드 입력 감지 (Enter/CR로 종료)
2. 입력 문자열을 SKU 코드로 파싱
3. API 서버에 SKU 조회 (`GET /api/v1/garments/{sku_code}`)
4. 의류 메쉬, 사이즈 데이터, 재질 파라미터 로드
5. 현재 피팅 의류를 스캔된 의류로 전환

#### 출력

- 의류 전환 이벤트 → 물리 엔진 메쉬 교체 + 핏 엔진 재계산

#### 성능 목표

| 지표 | 목표 | 최소 수용 |
|------|------|----------|
| 스캔 → SKU 파싱 | ≤50ms | ≤100ms |
| SKU 조회 → 의류 로드 완료 | ≤500ms | ≤1000ms |

#### BDD 시나리오

```gherkin
Feature: A9 RFID/바코드 스캐너 연동

  Scenario: 정상 스캔
    Given 스캐너가 USB로 연결된 상태
    When 등록된 의류의 바코드를 스캔하면
    Then 해당 의류의 메쉬와 사이즈 데이터가 로드되어야 한다
    And 현재 피팅 의류가 스캔된 의류로 전환되어야 한다

  Scenario: 미등록 SKU
    Given 스캐너가 USB로 연결된 상태
    When 미등록 SKU 코드를 스캔하면
    Then "등록되지 않은 의류입니다" 메시지가 표시되어야 한다
    And 현재 피팅 상태가 유지되어야 한다
```

#### 예외 처리

| 예외 | 처리 방식 |
|------|----------|
| SKU 미등록 | "등록되지 않은 의류입니다" UI 표시 (3초) |
| API 서버 미연결 | 로컬 캐시에서 조회, 없으면 에러 표시 |
| 스캐너 미연결 | 터치 UI 의류 선택으로 대체 |

#### 테스트

- **단위 테스트**: Mock HID 입력 → SKU 파싱 검증
- **통합 테스트**: 실 스캐너 → API 조회 → 의류 로드 검증
- **파일**: `pipeline/tests/test_scanner.py`

---

## 5. 데이터 흐름도

### 5.1 메인 파이프라인 시퀀스

```mermaid
sequenceDiagram
    participant CAM as RealSense D435i
    participant VIS as VisionTracker<br/>(RTMPose)
    participant BODY as BodyEstimator<br/>(HMR 2.0)
    participant FIT as FitEngine
    participant PHYS as PhysicsEngine<br/>(Warp XPBD)
    participant REND as Renderer<br/>(OpenGL)
    participant DISP as PySide6 Display<br/>(QOpenGLWidget)
    participant QOS as QoS Controller
    participant REDIS as Redis

    Note over CAM,DISP: 매 프레임 루프 (목표: 24fps, ~42ms/프레임)

    CAM->>VIS: CaptureOutput (RGB + Depth)
    Note right of CAM: ≤3ms

    VIS->>BODY: VisionOutput (키포인트, bbox, 마스크)
    Note right of VIS: ≤10ms (TensorRT FP16)

    BODY->>FIT: BodyState (측정값, SDF, 메쉬)
    BODY->>PHYS: BodyState (SDF, proxy_mesh)
    Note right of BODY: T-포즈 시: +500ms (HMR 1회)

    FIT->>DISP: FitResult (핏 스코어, 추천)
    Note right of FIT: ≤2ms (CPU)

    PHYS->>REND: PhysicsOutput (변형 메쉬)
    Note right of PHYS: ≤6ms (GPU)

    CAM->>REND: frame_rgb (합성 배경)
    REND->>DISP: composited_texture (CUDA-GL interop)
    Note right of REND: ≤8ms

    QOS->>PHYS: QoS 레벨 (substep 조절)
    QOS->>REND: QoS 레벨 (해상도 조절)

    FIT-->>REDIS: 피팅 이벤트 (비동기 Pub/Sub)
    BODY-->>REDIS: 세션 이벤트 (비동기 Pub/Sub)
```

### 5.2 T-포즈 캘리브레이션 시퀀스

```mermaid
sequenceDiagram
    participant USER as 사용자
    participant UI as 미러 UI
    participant VIS as VisionTracker
    participant BODY as BodyEstimator
    participant HMR as HMR 2.0

    USER->>UI: 카메라 앞에 서기
    UI->>USER: "양팔을 벌려주세요" 가이드 표시
    USER->>VIS: T-포즈 취하기

    VIS->>BODY: T-포즈 감지 (양팔 수평 ±15°)
    Note over BODY: 60프레임 수집 시작 (2초)

    loop 60프레임 수집
        VIS->>BODY: 키포인트 + Depth
        BODY->>BODY: 키 추정 (EMA) + 선형 치수
        UI->>USER: 진행 바 갱신
    end

    BODY->>HMR: 대표 프레임 1장
    HMR->>BODY: SMPL beta[10]
    BODY->>BODY: SMPL 메쉬 → 둘레 치수 + 스케일 보정

    BODY->>UI: BodyMeasurements (confidence > 0.7)
    UI->>USER: "측정 완료" 피드백
```

---

## 6. 리스크 및 대안

### 6.1 파이프라인 관련 리스크

| ID | 리스크 | 확률 | 영향 | 완화 전략 | 컨틴전시 플랜 | 검증 시점 |
|----|--------|:----:|:----:|----------|-------------|:---------:|
| **R1** | Warp XPBD 시각적 품질 부족 | 높음 | 높음 | W2 기초 실험, 메쉬 500-1000 vertex 제한, 재질 3그룹 극단적 차이 집중 | Vertex displacement fallback (정적 변형 맵) | W3 Go/No-Go |
| **R2** | CUDA-GL interop + PySide6 통합 실패 | 중간 | 높음 | NVIDIA 공식 샘플 기반, W2 PoC | CPU 경유 프레임 복사 (+5-10ms) | W2 PoC |
| **R3** | 24fps 미달 | 높음 | 높음 | CUDA 스트림 오버래핑, TensorRT FP16 | QoS 강등 정책으로 최소 20fps 보장 | W4 벤치마크 |
| **R4** | HMR 2.0 매핑 MLP 정확도 | 중간 | 중간 | 캘리브레이션 빈도 조정 (5-10초) | 캘리브레이션 전용 키포인트만 사용 | W3 검증 |
| **R5** | D435i 2m 거리 Depth 정확도 부족 | 중간 | 높음 | W2 실측 PoC, 카메라 거리/각도 최적화 | 카메라 1.5m로 축소, 사용자 키 입력 보조 | W2 PoC |
| **R6** | 의류 3D 에셋 확보 난항 | 높음 | 높음 | GarmentCodeData + CLO3D, 문헌 값 재질 | 기본 도형(원통/사각) 메쉬로 사이즈 차이만 시연 | W2 확보 |
| **R7** | QML 학습 곡선 | 중간 | 낮음 | 키오스크 수준 UI, Qt 공식 예제 | 최소 UI (버튼 3-4개 + 텍스트)로 제한 | W3 |
| **R8** | 물리 시뮬레이션 시간적 불안정 (떨림) | 높음 | 중간 | substep 수 조절, 감쇠 파라미터 튜닝 | 시간적 필터링 (프레임 간 보간) 후처리 | W4 통합 |

### 6.2 성능 예산 분배

```
전체 프레임 예산: 42ms (24fps 기준)

┌─────────────────────────────────────────────────────┐
│  캡처 (3ms)  │  비전 (10ms)  │  물리 (6ms)  │  렌더 (8ms)  │  여유 (15ms)  │
└─────────────────────────────────────────────────────┘
                                                         ↑
                                                   QoS 강등 버퍼
```

CUDA 스트림 오버래핑을 적용하면 비전과 물리가 병렬 실행되어 실효 지연이 감소한다.

### 6.3 Go/No-Go 게이트 (파이프라인)

| 시점 | 검증 항목 | Go 기준 | No-Go 시 컨틴전시 |
|------|----------|---------|------------------|
| **W2 금** | RTMPose + 카메라 통합 | 30fps 이상 추론 | ONNX Runtime 직접 사용 |
| **W2 금** | D435i 2m Depth 정확도 | 깊이 오차 ≤30mm, 키 ±3cm | 카메라 1.5m 축소 |
| **W3 금** | Warp 기본 cloth sim | 단일 메쉬 GPU 실시간 변형 | Vertex displacement fallback |
| **W4 금** | 파이프라인 E2E 연결 | 15fps 이상 | 물리 해상도 강등/비활성화 |
| **W5 금** | 최적화 후 성능 | 20fps+, p95 180ms 이하 | QoS L2-L3 정책 커버 |

---

## 부록 A: 파이프라인 모듈 ↔ 소스 파일 매핑

| 기능 | 소스 파일 | 테스트 파일 |
|------|----------|-----------|
| A1 카메라 캡처 | `pipeline/vision/camera.py` | `pipeline/tests/test_camera.py` |
| A2 포즈 추정 | `pipeline/vision/tracker.py` | `pipeline/tests/test_tracker.py` |
| A3 체형 측정 | `pipeline/vision/body_estimator.py` | `pipeline/tests/test_body_estimator.py` |
| A4 핏 엔진 | `pipeline/physics/fit_engine.py` | `pipeline/tests/test_fit_engine.py` |
| A5 물리 시뮬레이션 | `pipeline/physics/warp_engine.py` | `pipeline/tests/test_warp_engine.py` |
| A5 충돌 처리 | `pipeline/physics/collision.py` | (warp_engine에 포함) |
| A6 GL 렌더러 | `pipeline/rendering/gl_renderer.py` | `pipeline/tests/test_renderer.py` |
| A6 합성기 | `pipeline/rendering/compositor.py` | (renderer에 포함) |
| A6 CUDA-GL | `pipeline/rendering/cuda_gl_interop.py` | (renderer에 포함) |
| A7 QoS | `pipeline/core/qos_controller.py` | `pipeline/tests/test_qos_controller.py` |
| A8 GL 위젯 | `pipeline/display/gl_widget.py` | `pipeline/tests/test_display.py` |
| A8 오버레이 | `pipeline/display/overlay_bridge.py` | (display에 포함) |
| A8 QML | `pipeline/ui/main.qml` + `components/` | (display에 포함) |
| A9 스캐너 | `pipeline/display/scanner.py` | `pipeline/tests/test_scanner.py` |
| 파이프라인 루프 | `pipeline/core/pipeline.py` | `pipeline/tests/test_pipeline.py` |
| CUDA 스트림 | `pipeline/core/cuda_stream.py` | (pipeline에 포함) |

## 부록 B: 데이터 타입 계약 (전체)

```python
# pipeline/core/types.py — 파이프라인 모듈 간 타입 계약

from dataclasses import dataclass
import numpy as np
import torch

@dataclass
class CaptureOutput:
    """A1 → A2, A3, A6"""
    frame_rgb: torch.Tensor       # [3, H, W] GPU
    frame_depth: np.ndarray       # [H, W] CPU (미터)
    depth_frame_rs: object        # rs.depth_frame
    intrinsics: object            # rs.intrinsics
    timestamp_ns: int
    frame_id: int

@dataclass
class VisionOutput:
    """A2 → A3, A6"""
    keypoints_2d: np.ndarray      # [17, 3]
    bbox: np.ndarray              # [4]
    segmentation: np.ndarray      # [H, W]
    confidence: float
    person_detected: bool

@dataclass
class BodyMeasurements:
    """A3 출력 (측정값)"""
    height_cm: float
    shoulder_cm: float
    chest_cm: float
    waist_cm: float
    hip_cm: float
    sleeve_cm: float
    inseam_cm: float
    torso_cm: float
    smpl_beta: np.ndarray         # [10]
    confidence: float

@dataclass
class BodyState:
    """A3 → A4, A5"""
    measurements: BodyMeasurements
    body_sdf: torch.Tensor        # GPU SDF
    proxy_mesh: np.ndarray        # [V, 3]
    joint_positions: np.ndarray   # [17, 3]

@dataclass
class FitResult:
    """A4 → A8, Redis"""
    fit_scores: dict               # {부위: 0-1}
    fit_classes: dict              # {부위: 클래스명}
    overall_score: float
    overall_class: str
    confidence: float
    recommendation: str
    all_sizes: dict

@dataclass
class PhysicsOutput:
    """A5 → A6"""
    garment_vertices: np.ndarray  # [V, 3]
    garment_normals: np.ndarray   # [V, 3]
    penetration_ratio: float
    simulation_time_ms: float

@dataclass
class RenderOutput:
    """A6 → A8"""
    composited_texture: int       # GL 텍스처 ID
    render_time_ms: float
```

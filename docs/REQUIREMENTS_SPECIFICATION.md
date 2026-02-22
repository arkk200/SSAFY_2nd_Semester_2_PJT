# AutoFit 요구사항명세서 (Software Requirements Specification)

> **문서 버전**: v1.1
> **작성일**: 2026-02-22
> **작성자**: AutoFit 프로젝트팀
> **승인자**: PM/QA
> **상태**: 초안 (Draft)

---

## 문서 변경 이력

| 버전 | 날짜 | 작성자 | 변경 내용 |
|------|------|--------|----------|
| v1.1 | 2026-02-22 | AutoFit 팀 | 데이터 요구사항에 ERD v1.1 무결성 제약 반영 (디바이스 API 키 해시 쌍, 세션 복합 FK/Partial UNIQUE, 이벤트/사용자 CHECK 보강) |
| v1.0 | 2026-02-22 | AutoFit 팀 | 최초 작성 |

---

## 목차

1. [프로젝트 개요](#1-프로젝트-개요)
2. [이해관계자 분석](#2-이해관계자-분석)
3. [기능 요구사항 (FR)](#3-기능-요구사항-fr)
4. [비기능 요구사항 (NFR)](#4-비기능-요구사항-nfr)
5. [시스템 컨텍스트 다이어그램](#5-시스템-컨텍스트-다이어그램)
6. [유스케이스 다이어그램 및 상세](#6-유스케이스-다이어그램-및-상세)
7. [데이터 요구사항](#7-데이터-요구사항)
8. [인터페이스 요구사항](#8-인터페이스-요구사항)
9. [제약 조건](#9-제약-조건)
10. [추적성 매트릭스](#10-추적성-매트릭스)
11. [부록](#11-부록)

---

## 1. 프로젝트 개요

### 1.1 프로젝트 배경 및 목적

리테일 매장에서 고객은 옷을 직접 입어보지 않으면 사이즈와 핏을 정확히 판단하기 어렵다. 피팅룸 대기 시간, 잘못된 사이즈 선택으로 인한 교환/반품은 고객 경험을 저해하고 매장 운영 비용을 증가시킨다.

**AutoFit**은 스마트 미러 기반 실시간 가상 피팅 서비스로, 카메라와 Depth 센서를 활용하여 사용자 체형을 자동으로 측정하고, 의류를 물리 시뮬레이션 기반으로 가상 피팅하여 사이즈별 핏 차이를 실시간으로 시각화한다.

**핵심 목표**:
- 사이즈별 핏 변화(Tight / Slim / Regular / Relaxed / Oversized)를 즉시 확인
- 재질별 거동 차이(신축성, 드레이프, 주름 경향)를 시각적으로 표현
- 동작 연속성(걷기, 팔 올리기, 회전)에서 영상 끊김 최소화
- 완전 자동 체형 측정(사용자 입력 제로, T-pose 2초가 유일한 행동)

### 1.2 프로젝트 범위

#### 포함 항목 (In-Scope)

| 영역 | 범위 |
|------|------|
| 지원 카테고리 | 상반신 3종 (티셔츠, 셔츠, 재킷) |
| 사이즈 | S / M / L / XL (브랜드 표준) |
| 재질군 | Knit / Cotton Woven / Stretch Blend (3그룹) |
| 입력 장치 | RGB + Depth 카메라 (Intel RealSense D435i) |
| 사용자 인터랙션 | 터치 UI (사이즈 선택, 의류 전환) |
| 실시간 경로 | 물리 기반 피팅 + 경량 렌더링 (24-30fps) |
| 관리 기능 | 의류 CRUD, 피팅 세션/이벤트 조회, 매장/디바이스 관리, 모니터링 |
| 인증/인가 | JWT 기반 RBAC (admin, store_manager, viewer) |

#### 제외 항목 (Out-of-Scope)

| 제외 항목 | 사유 |
|----------|------|
| 실시간 Diffusion 단일 경로 (30fps) | 현재 공개 VTON Diffusion은 초당 프레임급이 아니라 초 단위 추론 |
| 하반신/전신/레이어링/아우터 | 데이터/물리 파라미터/가림 처리 복잡도 급증, Phase B 이후 확장 |
| cm급 정밀 체형 측정 보장 | RGB+Depth 한계, 범주형 핏 판단에 집중 |
| 비상업 라이선스 모델 상용 배포 | NC 라이선스 상용 충돌, 상용 가능 라이선스만 사용 |
| 멀티 브랜드 사이즈 매핑 | Phase C 이후 |
| 고품질 Diffusion 스냅샷 경로 | Phase B에서 보조 경로로 추가 예정 |
| 모바일/웹 소비자 앱 | 매장 스마트 미러 전용 |

### 1.3 용어 정의 (Glossary)

| 용어 | 정의 |
|------|------|
| **AutoFit** | 본 프로젝트의 제품명. 실시간 가상 피팅 서비스 |
| **스마트 미러** | 카메라, GPU, 디스플레이가 통합된 매장 설치형 피팅 장비 |
| **피팅 세션 (Fitting Session)** | 사용자가 미러 앞에 서서 가상 피팅을 시작한 시점부터 종료까지의 단위 |
| **피팅 이벤트 (Fitting Event)** | 세션 내에서 특정 의류+사이즈 조합의 핏 결과가 기록되는 단위 |
| **핏 클래스 (Fit Class)** | 의류가 사용자에게 어떻게 맞는지를 나타내는 범주 (tight/slim/regular/relaxed/oversized) |
| **핏 스코어 (Fit Score)** | 부위별 연속 여유치 기반 0-1 사이의 수치. sigmoid 함수로 산출 |
| **ease (여유치)** | 의류 치수 - 인체 치수. 양수면 여유, 음수면 타이트 |
| **SMPL** | Skinned Multi-Person Linear model. 72개 포즈 + 10개 체형 파라미터로 인체 메쉬 생성 |
| **XPBD** | eXtended Position Based Dynamics. GPU 기반 실시간 물리 시뮬레이션 기법 |
| **CUDA-GL interop** | CUDA GPU 메모리와 OpenGL 버퍼를 직접 공유하는 제로카피 기법 |
| **QoS 강등** | FPS 저하 시 렌더링 품질을 단계적으로 낮추어 최소 프레임레이트를 보장하는 정책 |
| **SKU** | Stock Keeping Unit. 의류 상품의 고유 식별 코드 |
| **T-pose** | 양팔을 수평으로 벌린 기본 자세. 체형 캘리브레이션에 사용 |
| **RTMPose** | MMPose 프레임워크의 실시간 포즈 추정 모델 (Apache 2.0) |
| **HMR 2.0** | Human Mesh Recovery. 단일 RGB 이미지에서 SMPL 메쉬를 복원하는 모델 |
| **TensorRT** | NVIDIA의 딥러닝 추론 최적화 엔진 |
| **SDF** | Signed Distance Field. 3D 공간의 각 점에서 표면까지의 부호 거리 |
| **BDD** | Behavior-Driven Development. Given/When/Then 형식의 행동 스펙 기반 개발 |
| **RBAC** | Role-Based Access Control. 역할 기반 접근 제어 |

### 1.4 참고 문서

| 문서 | 경로 | 설명 |
|------|------|------|
| 기획서 v2.0 | `docs/기획서_실시간_가상피팅_서비스.md` | 제품 목표, 성공 기준, 범위 정의 |
| 기술 스택 설계서 v2.0 | `docs/TECH_STACK_AND_ARCHITECTURE.md` | 기술 선정 근거, 시스템 아키텍처, DDL |
| 기술 타당성 리뷰 | `docs/FEASIBILITY_REVIEW.md` | 모듈별 구현 가능성 판정 (A/B/C) |
| 신체 측정 파이프라인 설계서 v2.0 | `docs/BODY_MEASUREMENT_PIPELINE.md` | Depth 기반 체형 측정 알고리즘 상세 |
| VTON 연구 보고서 | `docs/VTON_Research_Report.md` | SOTA 가상 피팅 기술 서베이 |
| 마스터 플랜 v1.0 | `plan.md` | 아키텍처 결정(ADR), 마일스톤, 리스크 관리 |
| 개발 가이드 | `CLAUDE.md` | BDD, DB-First, 코드 컨벤션, Git 워크플로우 |

---

## 2. 이해관계자 분석

### 2.1 이해관계자 목록 및 역할

| 이해관계자 | 역할 | 관심사 | 영향도 |
|-----------|------|--------|:------:|
| **소비자 (매장 방문 고객)** | 스마트 미러 앞에서 가상 피팅 체험 | 직관적 UX, 정확한 핏 표현, 빠른 반응 속도, 개인정보 보호 | 높음 |
| **매장 관리자 (Store Manager)** | 자신의 매장 의류/세션 관리 | 매장별 의류 관리, 세션 통계, 장비 상태 모니터링 | 높음 |
| **시스템 관리자 (Admin)** | 전체 시스템 관리 | 매장/사용자/의류 전체 CRUD, 시스템 설정, 보안 정책 | 높음 |
| **뷰어 (Viewer)** | 대시보드 읽기 전용 접근 | 모니터링 데이터 조회, 리포트 확인 | 낮음 |
| **개발팀** | 시스템 설계/구현/유지보수 | 코드 품질, 테스트 커버리지, 배포 자동화 | 높음 |
| **매장 운영사 (사업부)** | 비즈니스 의사결정 | ROI, 반품률 감소, 고객 만족도 | 높음 |

### 2.2 사용자 프로필 (페르소나)

#### 페르소나 1: 소비자 김민수 (28세, 직장인)

- **배경**: 주말에 매장을 방문하여 옷을 구매하는 일반 고객
- **목표**: 피팅룸에 가지 않고 다양한 사이즈의 핏을 빠르게 비교하고 싶다
- **불편함**: 피팅룸 대기 시간이 길고, 다른 사이즈를 입어보려면 다시 줄을 서야 한다
- **기술 수준**: 스마트폰 일상 사용, 키오스크 터치 UI에 익숙
- **기대**: 거울 앞에 서면 자동으로 체형을 인식하고, 터치 한 번으로 사이즈를 바꿔볼 수 있어야 한다

#### 페르소나 2: 매장 관리자 박서연 (35세, 매장 점장)

- **배경**: 의류 매장 3년차 점장. 매장 내 스마트 미러 2대 운영
- **목표**: 의류 재고와 스마트 미러 의류 데이터를 동기화하고, 고객 사용 통계를 확인하고 싶다
- **불편함**: 신상품 입고 시 미러에 등록하는 과정이 복잡하면 안 된다
- **기술 수준**: PC 웹 브라우저 사용 가능, 엑셀 중급
- **기대**: 웹 대시보드에서 의류 등록/수정, 일별/주별 세션 통계, 장비 상태를 한눈에 보고 싶다

#### 페르소나 3: 시스템 관리자 이준호 (30세, DevOps 엔지니어)

- **배경**: 전체 매장의 AutoFit 시스템을 원격으로 관리
- **목표**: 전 매장의 장비 상태, 시스템 성능, 오류 현황을 실시간으로 모니터링하고 싶다
- **불편함**: 장비 장애 발생 시 빠르게 원인을 파악하고 복구해야 한다
- **기술 수준**: Linux/Docker/모니터링 시스템에 능숙
- **기대**: Grafana 대시보드, 알림 설정, 원격 재시작, 매장/사용자/의류 전체 관리

#### 페르소나 4: 뷰어 최유진 (40세, 마케팅 팀장)

- **배경**: 가상 피팅 서비스의 사용 현황 데이터를 마케팅 전략에 활용
- **목표**: 어떤 의류가 많이 시착되는지, 어떤 사이즈가 인기 있는지 통계를 보고 싶다
- **불편함**: 기술적 세부사항은 필요 없고, 직관적인 차트와 리포트가 필요하다
- **기술 수준**: 웹 브라우저 사용, 데이터 리터러시 보통
- **기대**: 읽기 전용 대시보드에서 SKU별 사용 빈도, 사이즈 분포, 세션 수 추이 확인

---

## 3. 기능 요구사항 (FR)

### 3.1 미러 디스플레이 (소비자 대면)

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-001** | 실시간 카메라 영상 표시 | 스마트 미러에 RGB 카메라 영상을 실시간으로 표시한다. 사용자는 일반 거울처럼 자신의 모습을 볼 수 있어야 한다. | Must | UC-001 | 카메라 영상이 24fps 이상으로 전체 화면에 표시됨 |
| **FR-002** | 사용자 자동 감지 | 카메라 시야 내에 사용자가 진입하면 RTMDet을 통해 자동으로 인물을 감지하고 피팅 세션을 시작할 준비를 한다. | Must | UC-001 | 사용자 입장 후 1초 이내에 감지 완료 |
| **FR-003** | T-pose 캘리브레이션 가이드 | 사용자에게 양팔을 벌리는 T-pose 자세를 안내하는 시각적 가이드(CalibrationGuide.qml)를 표시한다. | Must | UC-002 | "양팔을 벌려주세요" 가이드 오버레이 표시 |
| **FR-004** | 캘리브레이션 완료 피드백 | T-pose 캘리브레이션이 완료되면(2초, confidence > 0.8) "측정 완료" 피드백을 표시한다. 측정 수치는 일반 사용자에게 표시하지 않는다. | Must | UC-002 | 캘리브레이션 완료 후 1초 이내 피드백 표시 |
| **FR-005** | 의류 선택 인터페이스 | 사용자가 터치로 피팅할 의류를 선택할 수 있는 카탈로그 인터페이스를 제공한다. | Must | UC-003 | 등록된 활성(active) 의류 목록이 표시되고 터치로 선택 가능 |
| **FR-006** | 사이즈 선택 바 | 선택된 의류의 사용 가능한 사이즈(S/M/L/XL)를 하단 바(SizeSelector.qml)에 표시하고, 터치로 사이즈를 전환할 수 있다. | Must | UC-004 | 사이즈 전환 시 0.5초 이내에 피팅 결과 반영 |
| **FR-007** | 가상 의류 오버레이 | 선택된 의류의 3D 메쉬를 물리 시뮬레이션 결과에 따라 사용자 위에 합성하여 표시한다. | Must | UC-003, UC-004 | 의류가 사용자 체형에 맞게 변형되어 표시됨 |
| **FR-008** | 핏 정보 오버레이 | 부위별 핏 결과(FitOverlay.qml)를 반투명 오버레이로 표시한다. (예: "어깨: 정사이즈", "가슴: 타이트") | Must | UC-005 | 부위별 핏 클래스가 한국어로 표시됨 |
| **FR-009** | 의류 정보 카드 | 현재 피팅 중인 의류의 기본 정보(GarmentInfo.qml: 브랜드, SKU, 재질군)와 전체 핏 신뢰도를 하단에 표시한다. | Should | UC-003 | SKU 코드, 브랜드명, 재질군, 신뢰도(%) 표시 |
| **FR-010** | QoS 상태 표시 | 현재 FPS, QoS 레벨을 상태 바(StatusBar.qml)에 표시한다. (디버그/매장직원 모드에서만 노출) | Could | UC-012 | FPS 수치와 QoS 레벨(L0-L4) 표시 |
| **FR-011** | 세션 종료 처리 | 사용자가 카메라 시야에서 이탈하면 일정 시간(30초) 후 자동으로 세션을 종료하고 대기 화면으로 전환한다. | Must | UC-001 | 사용자 이탈 후 30초 경과 시 세션 종료 이벤트 발행 |

### 3.2 체형 측정

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-012** | 자동 키 추정 | Depth 실루엣의 최상단 점에서 바닥면(설치 시 캘리브레이션 고정값)까지의 수직 거리로 사용자 키(cm)를 자동 추정한다. 사용자 입력 없음. | Must | UC-002 | 키 추정 오차 ±3cm 이내 (2m 거리) |
| **FR-013** | 키 추정 EMA 안정화 | 매 프레임 키 추정값에 EMA(alpha=0.1) 필터와 이상치 제거(±5cm)를 적용하여 시간적으로 안정화한다. 30프레임 이상 축적 시 수렴 판정. | Must | UC-002 | 30프레임 수렴 후 떨림 ±1cm 이내 |
| **FR-014** | 3D 키포인트 역투영 | RTMPose 2D 키포인트를 RealSense Depth 데이터와 결합하여 `rs2_deproject_pixel_to_point()`로 실세계 3D 좌표(미터)를 산출한다. | Must | UC-002 | 유효 깊이 조건에서 3D 좌표 정상 출력 |
| **FR-015** | 선형 치수 산출 | 3D 키포인트 간 유클리드 거리로 어깨너비, 소매길이, 몸통길이, 인심(cm)을 산출한다. | Must | UC-002 | 각 선형 치수가 cm 단위로 출력됨 |
| **FR-016** | SMPL 체형 복원 | T-pose 캘리브레이션 시 HMR 2.0으로 SMPL shape beta[10] 파라미터를 1회 추출한다. | Must | UC-002 | SMPL beta 파라미터 10차원 벡터 출력 |
| **FR-017** | 둘레 치수 산출 | SMPL 메쉬에 SMPL-Anthropometry를 적용하여 가슴둘레, 허리둘레, 엉덩이둘레(cm)를 기하학적으로 산출한다. Depth 기반 키로 scale 보정(sqrt scale)을 적용한다. | Must | UC-002 | 가슴/허리/엉덩이 둘레가 cm 단위로 출력됨 |
| **FR-018** | 재캘리브레이션 트리거 | 키 드리프트 ±5cm이 5초 연속 | Depth 유효율 80% 미만이 3초 연속이면 재캘리브레이션을 자동 요청한다. | Should | UC-002 | 조건 충족 시 T-pose 가이드 재표시 |

### 3.3 가상 피팅 (물리 시뮬레이션 + 렌더링)

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-019** | XPBD 의류 시뮬레이션 | NVIDIA Warp XPBD solver로 의류 3D 메쉬의 물리적 변형(중력, 충돌, 신축)을 실시간으로 시뮬레이션한다. | Must | UC-003, UC-004 | 메쉬 변형이 프레임마다 갱신됨 |
| **FR-020** | 재질 파라미터 반영 | 의류의 재질 파라미터(stretch, bending_stiffness, shear_coeff, areal_density)를 XPBD 제약 계수에 매핑하여 재질별 거동 차이를 표현한다. | Must | UC-003 | Knit vs Cotton Woven에서 시각적 드레이프 차이 확인 |
| **FR-021** | 사이즈별 메쉬 스케일링 | 선택된 사이즈(S/M/L/XL)에 따라 의류 메쉬의 치수를 garment_sizes 테이블 데이터 기반으로 스케일링한다. | Must | UC-004 | 사이즈 전환 시 메쉬 크기 변화 확인 |
| **FR-022** | Body SDF 충돌 처리 | SMPL 메쉬 기반 Signed Distance Field로 의류-인체 충돌을 감지하고 penalty + projection으로 관통을 보정한다. | Must | UC-003 | 관통 비율 ≤1.5% (목표), ≤3% (최소 수용) |
| **FR-023** | OpenGL 메쉬 렌더링 | 물리 엔진이 출력한 의류 메쉬를 OpenGL(moderngl)로 렌더링한다. 기본 Phong/Blinn-Phong 조명과 그림자 근사를 적용한다. | Must | UC-003 | 의류 메쉬가 3D 조명과 함께 렌더링됨 |
| **FR-024** | 카메라 영상 합성 | 렌더링된 의류를 카메라 RGB 프레임 위에 alpha blending으로 합성한다. 얼굴/손 보호 마스크를 적용한다. | Must | UC-003 | 의류가 카메라 영상 위에 자연스럽게 합성됨 |
| **FR-025** | CUDA-GL interop 프레임 전달 | `cudaGraphicsGLRegisterBuffer`로 GPU 메모리에서 직접 OpenGL 텍스처로 프레임을 전달한다 (제로카피). | Must | UC-003 | 프레임 전달 지연 <1ms |
| **FR-026** | Edge-aware 블렌딩 | 의류 경계에서 guided filter 또는 matting 기법으로 부드러운 경계 처리를 적용한다. | Should | UC-003 | 의류 가장자리에서 날카로운 경계선 없음 |

### 3.4 핏 분석 및 사이즈 추천

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-027** | 부위별 ease 계산 | `ease_r = garment_measure_r(size) - body_measure_r` 공식으로 부위별(가슴, 어깨, 허리, 소매) 여유치를 산출한다. | Must | UC-005 | 4개 부위의 ease 값(cm)이 산출됨 |
| **FR-028** | 재질/동작 보정 ease | `effective_ease_r = ease_r + alpha_r * stretch_r - beta_r * motion_amp`로 재질 신축성과 동작 강도를 보정한다. | Must | UC-005 | 재질과 동작에 따라 ease 값이 동적으로 변화 |
| **FR-029** | 핏 스코어 산출 | `fit_score_r = sigmoid(k_r * effective_ease_r)`로 부위별 0-1 사이의 핏 스코어를 산출한다. | Must | UC-005 | 부위별 fit_score가 0-1 범위 |
| **FR-030** | 핏 클래스 분류 | 핏 스코어에 따라 5단계 핏 클래스를 분류한다: <0.25 tight, 0.25-0.40 slim, 0.40-0.60 regular, 0.60-0.75 relaxed, >=0.75 oversized. | Must | UC-005 | 부위별 핏 클래스가 5단계 중 하나로 분류됨 |
| **FR-031** | 전체 핏 클래스 산출 | 가중 평균(chest:0.35, shoulder:0.25, waist:0.25, sleeve:0.15)으로 전체 핏 클래스를 산출한다. | Must | UC-005 | overall_class가 5단계 중 하나 |
| **FR-032** | 사이즈 추천 | `argmin_size(|overall_score(size) - 0.5|)` 공식으로 사용자에게 가장 적합한 사이즈를 추천한다. | Should | UC-005 | 추천 사이즈(S/M/L/XL)가 출력됨 |

### 3.5 의류 관리 (CRUD)

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-033** | 의류 등록 | 관리자가 새 의류를 등록한다 (브랜드, 카테고리, SKU 코드, 텍스처 URI, 메쉬 URI). | Must | UC-006 | POST /api/v1/garments → 201 Created |
| **FR-034** | 의류 사이즈 등록 | 의류에 사이즈별 치수(가슴, 어깨, 허리, 소매, 총 길이)를 등록한다. garment_id + size_label 조합은 고유해야 한다. | Must | UC-006 | 사이즈별 치수 저장 성공, 중복 시 409 Conflict |
| **FR-035** | 의류 재질 등록 | 의류에 재질 파라미터(재질군, stretch_warp/weft, bending_stiffness, shear_coeff, areal_density, quality_grade)를 등록한다. | Must | UC-006 | 재질 파라미터 저장 성공 |
| **FR-036** | 의류 목록 조회 | 의류 목록을 페이지네이션하여 조회한다. 카테고리, 상태(draft/active/inactive)로 필터링 가능. | Must | UC-007 | GET /api/v1/garments?offset=0&limit=20 → 200 OK |
| **FR-037** | 의류 상세 조회 | ID 또는 SKU 코드로 의류 상세(사이즈 치수, 재질 파라미터 포함)를 조회한다. | Must | UC-007 | GET /api/v1/garments/{id} 또는 GET /api/v1/garments?sku_code={code} → 200 OK |
| **FR-038** | 의류 수정 | 등록된 의류 정보를 수정한다. | Must | UC-006 | PUT /api/v1/garments/{id} → 200 OK |
| **FR-039** | 의류 삭제 | 의류를 삭제한다. soft delete로 상태를 inactive로 변경한다. | Must | UC-006 | DELETE /api/v1/garments/{id} → 200 OK (soft delete) |
| **FR-040** | 의류 상태 관리 | 의류 상태(draft/active/inactive)를 변경한다. draft 상태의 의류는 미러에 노출되지 않는다. | Must | UC-006 | 상태 변경 후 미러 측 의류 목록에 반영 |

### 3.6 피팅 세션/이벤트 관리

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-041** | 피팅 세션 생성 | 파이프라인이 사용자를 감지하면 store_id, device_id로 새 세션을 생성한다. | Must | UC-008 | POST /api/v1/fitting/sessions → 201 Created |
| **FR-042** | 피팅 이벤트 기록 | 피팅 결과(session_id, garment_id, selected_size, fit_class, fit_scores, confidence)를 Redis Pub/Sub를 통해 API 서버로 전달하고 PostgreSQL에 저장한다. | Must | UC-008 | 이벤트 저장 성공, fitting_events 테이블에 레코드 생성 |
| **FR-043** | 피팅 세션 종료 | 세션을 종료하고 집계 지표(avg_fps, p95_latency_ms, error_count)를 저장한다. | Must | UC-008 | POST /api/v1/fitting/sessions/{id}/close → 200 OK |
| **FR-044** | 세션 목록 조회 | 세션 목록을 매장별, 기간별로 필터링하여 조회한다. 페이지네이션 지원. | Must | UC-009 | GET /api/v1/fitting/sessions → 200 OK |
| **FR-045** | 세션 상세 조회 | 세션의 상세 정보(피팅 이벤트 목록 포함)를 조회한다. | Must | UC-009 | GET /api/v1/fitting/sessions/{id} → 200 OK |
| **FR-046** | 피팅 이벤트 배치 저장 | Redis 이벤트 컨슈머가 피팅 이벤트를 배치로 PostgreSQL에 저장한다 (초당 수십 건). | Must | UC-008 | 이벤트 손실 없이 DB에 저장됨 |

### 3.7 매장/디바이스 관리

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-047** | 매장 등록 | 관리자가 새 매장(이름, 위치, 상태)을 등록한다. | Must | UC-010 | POST /api/v1/stores → 201 Created |
| **FR-048** | 매장 목록/상세 조회 | 매장 목록과 상세(소속 디바이스 포함)를 조회한다. | Must | UC-010 | GET /api/v1/stores → 200 OK |
| **FR-049** | 매장 상태 변경 | 매장 상태(active/inactive/maintenance)를 변경한다. | Must | UC-010 | 상태 변경 후 DB 반영 확인 |
| **FR-050** | 디바이스 등록 | 매장에 디바이스(device_code, gpu_model)를 등록한다. device_code는 시스템 전체에서 고유해야 한다. | Must | UC-010 | POST /api/v1/stores/{id}/devices → 201 Created |
| **FR-051** | 디바이스 상태 관리 | 디바이스 상태(online/offline/error)를 관리한다. 파이프라인이 주기적으로 heartbeat를 전송하여 last_heartbeat를 갱신한다. | Must | UC-012 | heartbeat 미수신 60초 초과 시 offline 처리 |
| **FR-052** | 매장 메트릭 조회 | 매장별 성능 메트릭(평균 FPS, 세션 수, 오류율 등)을 조회한다. | Should | UC-012 | GET /api/v1/stores/{id}/metrics → 200 OK |

### 3.8 인증/인가

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-053** | 로그인 (JWT 발급) | 이메일/비밀번호로 인증하고 JWT access token + refresh token을 발급한다. | Must | UC-011 | POST /api/v1/auth/login → 200 OK + tokens |
| **FR-054** | 토큰 갱신 | refresh token으로 새 access token을 발급한다. | Must | UC-011 | POST /api/v1/auth/refresh → 200 OK + new access token |
| **FR-055** | RBAC 권한 제어 | 역할별(admin, store_manager, viewer) API 접근 권한을 제어한다. admin은 전체 접근, store_manager는 소속 매장만, viewer는 조회만 가능. | Must | UC-011 | 권한 없는 요청 시 403 Forbidden |
| **FR-056** | 사용자 관리 (CRUD) | 관리자가 대시보드 사용자를 등록/수정/비활성화한다. | Must | UC-011 | 사용자 CRUD 동작 확인 |
| **FR-057** | 비밀번호 해싱 | passlib(bcrypt)으로 비밀번호를 해싱하여 저장한다. 평문 비밀번호는 저장하지 않는다. | Must | UC-011 | password_hash 컬럼에 bcrypt 해시 저장 |

### 3.9 관리 대시보드

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-058** | 대시보드 종합 현황 | 전체 매장의 주요 KPI(총 세션 수, 평균 FPS, 활성 디바이스 수, 등록 의류 수)를 한 화면에 표시한다. | Must | UC-012 | Dashboard 페이지에 4개 이상의 KPI 카드 표시 |
| **FR-059** | 의류 관리 페이지 | 의류 목록(테이블), 등록/편집 폼, 필터링(카테고리, 상태) 기능을 제공한다. | Must | UC-006, UC-007 | 의류 CRUD 전체 동작 확인 |
| **FR-060** | 세션 로그 페이지 | 피팅 세션 목록(테이블), 기간별/매장별 필터링, 세션 상세(이벤트 목록) 기능을 제공한다. | Must | UC-009 | 세션 목록 테이블 + 상세 모달 동작 확인 |
| **FR-061** | 실시간 모니터링 페이지 | 매장별 디바이스 상태, FPS/지연 시계열 차트(Recharts), 알림 목록을 표시한다. | Should | UC-012 | 차트가 5초 간격으로 갱신됨 |
| **FR-062** | 로그인/로그아웃 | JWT 기반 로그인 폼, 토큰 관리(Zustand 스토어), 인터셉터를 통한 자동 갱신을 구현한다. | Must | UC-011 | 로그인 성공 → 대시보드 진입, 토큰 만료 시 자동 갱신 |
| **FR-063** | 반응형 레이아웃 | Tailwind CSS로 데스크톱/태블릿 해상도에서 정상 표시되는 반응형 레이아웃을 구현한다. | Should | — | 1280px, 1024px 해상도에서 레이아웃 정상 |

### 3.10 모니터링 / QoS

| ID | 이름 | 설명 | 우선순위 | 관련 유스케이스 | 검증 기준 |
|----|------|------|:--------:|:--------------:|----------|
| **FR-064** | QoS 5단계 강등 | FPS 기반 5단계 QoS 강등 정책을 적용한다. L0(전체 기능), L1(720p 강등), L2(물리 스텝 감소), L3(물리 중단, 정적 텍스처), L4(카메라 미러만). | Must | UC-013 | FPS 저하 시 자동 강등, FPS 회복 시 복귀 |
| **FR-065** | Prometheus 메트릭 노출 | 파이프라인 메트릭(FPS, 모듈별 지연, 관통률, 추적 신뢰도)을 Prometheus 형식으로 노출한다. | Must | UC-012 | GET /metrics 또는 push gateway로 메트릭 수집됨 |
| **FR-066** | 디바이스 heartbeat | 파이프라인이 30초마다 API 서버에 heartbeat를 전송한다. | Must | UC-012 | heartbeat 수신 시 last_heartbeat 갱신 |
| **FR-067** | 개점 전 셀프테스트 | 시스템 시작 시 GPU 상태, 카메라 캡처, RTMPose 추론, Warp 물리, OpenGL 렌더링, DB/Redis 연결, E2E 파이프라인을 순차 검증하는 3분 이내 셀프테스트를 실행한다. | Must | UC-014 | 7개 항목 모두 PASS 시 시스템 정상 가동 |
| **FR-068** | GPU 과열 보호 | GPU 온도 85도 초과 시 경고, 95도 초과 시 추론 중단 및 L4 강등을 수행한다. | Should | UC-013 | 온도 조건 충족 시 자동 강등 |

---

## 4. 비기능 요구사항 (NFR)

### 4.1 성능

| ID | 이름 | 설명 | 목표 | 최소 수용 |
|----|------|------|------|----------|
| **NFR-001** | 평균 프레임레이트 | 화면 출력 기준 평균 FPS | 24fps | 20fps |
| **NFR-002** | p95 레이턴시 | 캡처부터 화면 출력까지의 end-to-end 지연 p95 | ≤120ms | ≤180ms |
| **NFR-003** | Motion-to-Photon 지연 | 사용자 동작과 화면 반응 사이의 체감 지연 | ≤35ms (파이프라인 33ms + 디스플레이 2ms) | ≤50ms |
| **NFR-004** | API 응답 시간 | REST API 요청에 대한 p95 응답 시간 | ≤200ms | ≤500ms |
| **NFR-005** | 사이즈 전환 반응 시간 | 사이즈 선택 후 피팅 결과가 화면에 반영되기까지의 시간 | ≤500ms | ≤1000ms |

### 4.2 가용성

| ID | 이름 | 설명 | 목표 | 최소 수용 |
|----|------|------|------|----------|
| **NFR-006** | 서비스 가용성 | 매장 영업시간(일 10시간) 기준 다운타임 비율 | ≤1% (6분/일) | ≤3% (18분/일) |
| **NFR-007** | 자동 복구 | 파이프라인 크래시 시 watchdog에 의한 자동 재시작 | 30초 이내 복구 | 60초 이내 복구 |
| **NFR-008** | 장애 강등 | 장애 발생 시 기본 카메라 미러 모드(L4)로 자동 강등 | 즉시 강등 | 5초 이내 |

### 4.3 확장성

| ID | 이름 | 설명 | 목표 |
|----|------|------|------|
| **NFR-009** | 의류 SKU 확장 | 등록 가능한 의류 SKU 수 | Phase A: 50개, Phase B: 200개 이상 |
| **NFR-010** | 매장 확장 | 관리 가능한 매장 수 | Phase A: 단일 매장, Phase C: 다매장 |

### 4.4 보안

| ID | 이름 | 설명 | 목표 |
|----|------|------|------|
| **NFR-011** | 인증 토큰 | JWT access token 만료 시간 30분, refresh token 7일 | 토큰 탈취 시 피해 범위 최소화 |
| **NFR-012** | 비밀번호 정책 | bcrypt 해싱, 최소 8자, 평문 저장 금지 | 비밀번호 유출 방지 |
| **NFR-013** | API 보안 | HTTPS, Rate Limiting, CORS 화이트리스트, SQLAlchemy 파라미터 바인딩, Pydantic 입력 검증 | 일반적 웹 공격 방어 |
| **NFR-014** | 감사 로그 | 관리자 작업(의류 등록/수정/삭제, 사용자 관리)에 대한 감사 로그 기록 | 추적 가능성 보장 |

### 4.5 개인정보 보호

| ID | 이름 | 설명 | 목표 |
|----|------|------|------|
| **NFR-015** | 원본 프레임 비저장 | 사용자 원본 RGB/Depth 프레임은 GPU 메모리에서만 처리하고 저장하지 않는다 | 개인영상정보 보호 |
| **NFR-016** | 비식별 데이터만 저장 | 피팅 이벤트에는 개인 식별 정보 없이 성능 지표와 핏 결과만 저장한다 | 익명성 보장 |
| **NFR-017** | 카메라 작동 표시 | 카메라가 활성화되어 있음을 사용자에게 시각적으로 안내한다 | 촬영 인지권 보장 |
| **NFR-018** | 데이터 보관 정책 | 피팅 이벤트 90일, 세션 집계 1년, 시스템 메트릭 30일 보관 후 자동 삭제 | 최소 보관 원칙 |

### 4.6 유지보수성

| ID | 이름 | 설명 | 목표 |
|----|------|------|------|
| **NFR-019** | 코드 품질 | Ruff(Python) + ESLint(TypeScript) 린팅 통과 필수. PR 머지 전 린트 + 테스트 통과 | 코드 일관성 유지 |
| **NFR-020** | 테스트 커버리지 | 핵심 비즈니스 로직 90%+, API 엔드포인트 100%, 프론트엔드 통합 테스트 | 회귀 방지 |
| **NFR-021** | DB 마이그레이션 | Alembic으로 모든 스키마 변경을 버전 관리한다. upgrade/downgrade 양방향 지원 | 안전한 스키마 변경 |
| **NFR-022** | 로깅 | structlog 기반 구조화 로깅. JSON 포맷(프로덕션) / 컬러 콘솔(개발) | 장애 원인 추적 |

### 4.7 호환성

| ID | 이름 | 설명 | 목표 |
|----|------|------|------|
| **NFR-023** | GPU 호환성 | NVIDIA RTX 4090 (CUDA 12.x) 기준 최적화. RTX 5000 Ada 이상에서도 동작 | NVIDIA GPU 지원 |
| **NFR-024** | 브라우저 호환성 | 관리 대시보드는 Chrome 120+, Firefox 120+, Edge 120+에서 정상 동작 | 모던 브라우저 지원 |
| **NFR-025** | Depth 센서 호환성 | Intel RealSense D435i를 기본 지원. librealsense2 SDK를 통한 추상화로 향후 센서 교체 가능 | 센서 교체 대비 |

---

## 5. 시스템 컨텍스트 다이어그램

### 5.1 전체 시스템 컨텍스트

```mermaid
C4Context
    title AutoFit 시스템 컨텍스트 다이어그램

    Person(consumer, "소비자", "매장 방문 고객. 스마트 미러 앞에서 가상 피팅 체험")
    Person(store_mgr, "매장 관리자", "매장 의류/세션 관리, 대시보드 조회")
    Person(admin, "시스템 관리자", "전체 시스템 관리, 매장/사용자/의류 CRUD")
    Person(viewer, "뷰어", "대시보드 읽기 전용 접근")

    System(autofit, "AutoFit 시스템", "실시간 가상 피팅 서비스")

    System_Ext(realsense, "Intel RealSense D435i", "RGB + Depth 카메라")
    System_Ext(display, "55인치 4K 디스플레이", "미러 디스플레이 출력")
    System_Ext(grafana, "Grafana", "모니터링 시각화")

    Rel(consumer, autofit, "가상 피팅 체험", "터치 UI")
    Rel(store_mgr, autofit, "의류/세션 관리", "웹 브라우저")
    Rel(admin, autofit, "시스템 관리", "웹 브라우저")
    Rel(viewer, autofit, "데이터 조회", "웹 브라우저")
    Rel(realsense, autofit, "RGB + Depth 프레임", "USB 3.2")
    Rel(autofit, display, "합성 영상 출력", "HDMI/DP")
    Rel(autofit, grafana, "메트릭 전송", "Prometheus Remote Write")
```

### 5.2 내부 컴포넌트 구성

```mermaid
graph TB
    subgraph "매장 엣지 디바이스 (RTX 4090)"
        subgraph "프로세스 1: 실시간 파이프라인 + 미러 UI"
            CAM[RealSense D435i] --> VIS[Vision Tracker<br/>RTMPose + RTMDet]
            VIS --> BODY[Body State Estimator<br/>HMR 2.0 + Depth]
            BODY --> FIT[Fit Engine<br/>ease/score/class]
            BODY --> PHYS[Physics Engine<br/>Warp XPBD]
            PHYS --> REND[OpenGL Renderer<br/>moderngl]
            CAM --> REND
            REND -->|CUDA-GL interop| DISP[PySide6 Display<br/>QOpenGLWidget + QML]
            FIT --> DISP
        end

        subgraph "프로세스 2: API 서버"
            API[FastAPI<br/>REST API]
            WORKER[Event Consumer<br/>Redis Subscriber]
            WORKER --> PG[(PostgreSQL 16)]
            API --> PG
        end

        REDIS[(Redis 7)]
        BODY -->|Pub/Sub| REDIS
        FIT -->|Pub/Sub| REDIS
        REDIS --> WORKER

        PROM[Prometheus<br/>+ DCGM Exporter]
    end

    subgraph "관리 대시보드"
        DASH[React 18<br/>TypeScript + Vite]
    end

    DASH -->|REST API| API
    API -->|메트릭| PROM
```

---

## 6. 유스케이스 다이어그램 및 상세

### 6.1 유스케이스 다이어그램

```mermaid
graph LR
    subgraph 액터
        CONS((소비자))
        SM((매장 관리자))
        ADMIN((시스템 관리자))
        VIEW((뷰어))
        PIPE((파이프라인))
    end

    subgraph "미러 디스플레이"
        UC001[UC-001: 가상 피팅 세션 시작]
        UC002[UC-002: 체형 캘리브레이션]
        UC003[UC-003: 의류 가상 피팅]
        UC004[UC-004: 사이즈 전환]
        UC005[UC-005: 핏 결과 확인]
    end

    subgraph "의류 관리"
        UC006[UC-006: 의류 등록/수정]
        UC007[UC-007: 의류 조회]
    end

    subgraph "세션 관리"
        UC008[UC-008: 피팅 세션 기록]
        UC009[UC-009: 세션 통계 조회]
    end

    subgraph "매장/시스템 관리"
        UC010[UC-010: 매장/디바이스 관리]
        UC011[UC-011: 사용자 인증]
        UC012[UC-012: 시스템 모니터링]
        UC013[UC-013: QoS 자동 강등]
        UC014[UC-014: 개점 전 셀프테스트]
        UC015[UC-015: 설치 캘리브레이션]
    end

    CONS --> UC001
    CONS --> UC002
    CONS --> UC003
    CONS --> UC004
    CONS --> UC005

    SM --> UC006
    SM --> UC007
    SM --> UC009
    SM --> UC011

    ADMIN --> UC006
    ADMIN --> UC007
    ADMIN --> UC009
    ADMIN --> UC010
    ADMIN --> UC011
    ADMIN --> UC012
    ADMIN --> UC015

    VIEW --> UC007
    VIEW --> UC009
    VIEW --> UC011

    PIPE --> UC008
    PIPE --> UC013
    PIPE --> UC014
```

### 6.2 유스케이스 상세

#### UC-001: 가상 피팅 세션 시작

| 항목 | 내용 |
|------|------|
| **ID** | UC-001 |
| **이름** | 가상 피팅 세션 시작 |
| **액터** | 소비자 |
| **사전조건** | 스마트 미러가 정상 가동 중이고, 셀프테스트를 통과한 상태 |
| **기본흐름** | 1. 소비자가 스마트 미러 앞에 선다 <br/> 2. RTMDet이 카메라 시야 내 인물을 감지한다 <br/> 3. 시스템이 새 피팅 세션을 생성한다 <br/> 4. 미러에 카메라 영상과 함께 T-pose 가이드를 표시한다 <br/> 5. 소비자가 T-pose를 취하면 UC-002로 진행한다 |
| **대안흐름** | 5a. T-pose를 취하지 않으면 10초 후 T-pose 없이 기본 사이즈 추천으로 진행 (정확도 저하 안내) |
| **예외흐름** | 2a. 인물 감지 실패 시 대기 화면 유지 <br/> 3a. Redis/API 연결 실패 시 오프라인 모드로 세션 생성 (로컬 캐시) |
| **사후조건** | fitting_sessions 테이블에 새 레코드 생성됨, 미러에 의류 선택 인터페이스 표시 |

#### UC-002: 체형 캘리브레이션

| 항목 | 내용 |
|------|------|
| **ID** | UC-002 |
| **이름** | 체형 캘리브레이션 |
| **액터** | 소비자 |
| **사전조건** | UC-001에서 세션이 시작되고, T-pose 가이드가 표시된 상태 |
| **기본흐름** | 1. 소비자가 양팔을 수평으로 벌린 T-pose를 취한다 <br/> 2. 시스템이 T-pose를 감지한다 (양팔 수평, confidence > 0.8) <br/> 3. 2초(60프레임) 동안 매 프레임: Depth 역투영 → 키 추정(EMA) + 선형 치수 산출 <br/> 4. 마지막 프레임에서 HMR 2.0 → SMPL beta 추출 → SMPL-Anthropometry → 둘레 치수 <br/> 5. 키 수렴 확인 (HeightStabilizer.is_converged) <br/> 6. 키 scale 보정 적용 <br/> 7. BodyState.measurements 확정 <br/> 8. "측정 완료" 피드백 표시 (측정값 수치는 비표시) |
| **대안흐름** | 5a. 키 수렴 실패 시 추가 1초 측정 연장 <br/> 5b. 2회 연장에도 수렴 실패 시 현재 값으로 진행 (confidence 낮음 표시) |
| **예외흐름** | 1a. Depth 센서 오류 시 RGB만으로 제한적 체형 추정 (키 추정 불가, 기본값 사용) |
| **사후조건** | BodyState.measurements에 키, 어깨, 가슴, 허리, 엉덩이, 소매, 인심, 몸통 치수가 cm 단위로 저장됨 |

#### UC-003: 의류 가상 피팅

| 항목 | 내용 |
|------|------|
| **ID** | UC-003 |
| **이름** | 의류 가상 피팅 |
| **액터** | 소비자 |
| **사전조건** | UC-002에서 체형 캘리브레이션이 완료된 상태 |
| **기본흐름** | 1. 미러에 활성(active) 의류 카탈로그가 표시된다 <br/> 2. 소비자가 터치로 의류를 선택한다 <br/> 3. 시스템이 의류의 3D 메쉬, 텍스처, 재질 파라미터를 로드한다 <br/> 4. Warp XPBD가 의류 물리 시뮬레이션을 시작한다 <br/> 5. OpenGL이 의류를 카메라 영상 위에 합성하여 실시간 표시한다 <br/> 6. Fit Engine이 핏 결과를 산출하여 오버레이로 표시한다 <br/> 7. 피팅 이벤트가 Redis를 통해 기록된다 |
| **대안흐름** | 3a. 의류 데이터가 Redis 캐시에 있으면 캐시에서 즉시 로드 |
| **예외흐름** | 3b. 의류 메쉬 로드 실패 시 "의류를 불러올 수 없습니다" 메시지 표시 <br/> 4a. 물리 시뮬레이션 오류 시 QoS L3(정적 텍스처)로 강등 |
| **사후조건** | 미러에 가상 피팅 영상이 실시간으로 표시됨, fitting_events에 이벤트 기록됨 |

#### UC-004: 사이즈 전환

| 항목 | 내용 |
|------|------|
| **ID** | UC-004 |
| **이름** | 사이즈 전환 |
| **액터** | 소비자 |
| **사전조건** | UC-003에서 의류가 피팅되고 있는 상태 |
| **기본흐름** | 1. 하단 사이즈 선택 바(S/M/L/XL)에서 소비자가 다른 사이즈를 터치한다 <br/> 2. 시스템이 해당 사이즈의 치수를 garment_sizes에서 로드한다 <br/> 3. 의류 메쉬가 새 사이즈 치수에 따라 스케일링된다 <br/> 4. 물리 시뮬레이션이 새 사이즈로 재시작된다 <br/> 5. Fit Engine이 새 사이즈 기준으로 핏 결과를 재산출한다 <br/> 6. 오버레이가 새 핏 결과로 갱신된다 <br/> 7. 새 피팅 이벤트가 기록된다 |
| **대안흐름** | 없음 |
| **예외흐름** | 2a. 해당 사이즈의 치수가 미등록인 경우 사이즈 버튼 비활성화 |
| **사후조건** | 새 사이즈의 피팅 결과가 표시됨, fitting_events에 새 이벤트 기록됨 |

#### UC-005: 핏 결과 확인

| 항목 | 내용 |
|------|------|
| **ID** | UC-005 |
| **이름** | 핏 결과 확인 |
| **액터** | 소비자 |
| **사전조건** | UC-003 또는 UC-004에서 피팅이 진행 중인 상태 |
| **기본흐름** | 1. 미러에 부위별 핏 정보가 오버레이로 표시된다 (예: "어깨: 정사이즈", "가슴: 타이트") <br/> 2. 전체 핏 클래스가 표시된다 (예: "전체: 슬림핏") <br/> 3. 사이즈 추천이 표시된다 (예: "추천 사이즈: M") <br/> 4. 핏 신뢰도(%)가 의류 정보 카드에 표시된다 |
| **대안흐름** | 3a. 추천 사이즈가 현재 선택 사이즈와 다르면 강조 표시 |
| **예외흐름** | 1a. 캘리브레이션 미완료(confidence 낮음) 시 "정확도가 낮을 수 있습니다" 안내 |
| **사후조건** | 소비자가 핏 정보를 확인하고 사이즈 선택에 활용함 |

#### UC-006: 의류 등록/수정

| 항목 | 내용 |
|------|------|
| **ID** | UC-006 |
| **이름** | 의류 등록/수정 |
| **액터** | 매장 관리자, 시스템 관리자 |
| **사전조건** | 대시보드에 로그인한 상태, store_manager 또는 admin 역할 |
| **기본흐름** | 1. 관리자가 대시보드의 의류 관리 페이지에 접근한다 <br/> 2. "등록" 버튼을 클릭하여 등록 폼을 연다 <br/> 3. 기본 정보(브랜드, 카테고리, SKU 코드), 사이즈별 치수, 재질 파라미터를 입력한다 <br/> 4. 텍스처/메쉬 URI를 입력한다 <br/> 5. "저장" 버튼을 클릭한다 <br/> 6. 시스템이 입력값을 검증하고 의류를 draft 상태로 저장한다 <br/> 7. 관리자가 의류를 active로 변경하면 미러에 노출된다 |
| **대안흐름** | 2a. 기존 의류를 선택하여 수정하는 경우, 기존 값이 폼에 미리 채워진다 |
| **예외흐름** | 6a. SKU 코드 중복 시 409 Conflict 에러 표시 <br/> 6b. 필수 필드 누락 시 검증 에러 메시지 표시 |
| **사후조건** | garments, garment_sizes, garment_materials 테이블에 데이터 저장됨 |

#### UC-007: 의류 조회

| 항목 | 내용 |
|------|------|
| **ID** | UC-007 |
| **이름** | 의류 조회 |
| **액터** | 매장 관리자, 시스템 관리자, 뷰어 |
| **사전조건** | 대시보드에 로그인한 상태 |
| **기본흐름** | 1. 관리자가 대시보드의 의류 관리 페이지에 접근한다 <br/> 2. 의류 목록이 테이블 형태로 표시된다 (SKU, 브랜드, 카테고리, 상태, 등록일) <br/> 3. 카테고리, 상태로 필터링할 수 있다 <br/> 4. 특정 의류를 클릭하면 상세 정보(사이즈 치수, 재질 파라미터)가 표시된다 |
| **대안흐름** | 없음 |
| **예외흐름** | 없음 |
| **사후조건** | 없음 (읽기 전용) |

#### UC-008: 피팅 세션 기록

| 항목 | 내용 |
|------|------|
| **ID** | UC-008 |
| **이름** | 피팅 세션 기록 |
| **액터** | 파이프라인 (시스템) |
| **사전조건** | 파이프라인이 실행 중이고, Redis/API 서버와 연결된 상태 |
| **기본흐름** | 1. 사용자 감지 시 파이프라인이 Redis를 통해 세션 생성을 요청한다 <br/> 2. API 서버의 event_consumer가 세션을 생성한다 <br/> 3. 피팅 결과가 발생할 때마다 파이프라인이 Redis에 이벤트를 발행한다 <br/> 4. event_consumer가 이벤트를 배치로 PostgreSQL에 저장한다 <br/> 5. 사용자 이탈 시 파이프라인이 세션 종료를 요청한다 <br/> 6. 집계 지표(avg_fps, p95_latency_ms, error_count)가 세션에 저장된다 |
| **대안흐름** | 4a. Redis 연결 끊김 시 로컬 큐에 버퍼링 후 재연결 시 일괄 전송 |
| **예외흐름** | 2a. API 서버 무응답 시 로컬 파일에 이벤트 기록 (나중에 복구) |
| **사후조건** | fitting_sessions, fitting_events 테이블에 세션과 이벤트 데이터 저장됨 |

#### UC-009: 세션 통계 조회

| 항목 | 내용 |
|------|------|
| **ID** | UC-009 |
| **이름** | 세션 통계 조회 |
| **액터** | 매장 관리자, 시스템 관리자, 뷰어 |
| **사전조건** | 대시보드에 로그인한 상태 |
| **기본흐름** | 1. 관리자가 대시보드의 세션 로그 페이지에 접근한다 <br/> 2. 세션 목록이 테이블로 표시된다 (시작/종료 시각, 매장, 평균 FPS, 이벤트 수) <br/> 3. 기간별, 매장별로 필터링할 수 있다 <br/> 4. 특정 세션을 클릭하면 상세(이벤트 목록: 의류, 사이즈, 핏 클래스, 신뢰도)가 표시된다 |
| **대안흐름** | 없음 |
| **예외흐름** | 없음 |
| **사후조건** | 없음 (읽기 전용) |

#### UC-010: 매장/디바이스 관리

| 항목 | 내용 |
|------|------|
| **ID** | UC-010 |
| **이름** | 매장/디바이스 관리 |
| **액터** | 시스템 관리자 |
| **사전조건** | 대시보드에 admin 역할로 로그인한 상태 |
| **기본흐름** | 1. 관리자가 매장 관리 페이지에 접근한다 <br/> 2. 매장 목록(이름, 위치, 상태, 디바이스 수)이 표시된다 <br/> 3. 매장을 등록/수정/상태 변경할 수 있다 <br/> 4. 특정 매장을 선택하면 소속 디바이스 목록이 표시된다 <br/> 5. 디바이스를 등록/상태 확인할 수 있다 |
| **대안흐름** | 없음 |
| **예외흐름** | 3a. 활성 세션이 있는 매장은 inactive로 변경 불가 |
| **사후조건** | stores, devices 테이블에 데이터 반영됨 |

#### UC-011: 사용자 인증

| 항목 | 내용 |
|------|------|
| **ID** | UC-011 |
| **이름** | 사용자 인증 |
| **액터** | 매장 관리자, 시스템 관리자, 뷰어 |
| **사전조건** | users 테이블에 등록된 활성(is_active=true) 사용자 |
| **기본흐름** | 1. 사용자가 대시보드 로그인 페이지에 접근한다 <br/> 2. 이메일과 비밀번호를 입력한다 <br/> 3. 시스템이 비밀번호를 bcrypt로 검증한다 <br/> 4. 검증 성공 시 JWT access token(30분) + refresh token(7일)을 발급한다 <br/> 5. 대시보드 메인 화면으로 리다이렉트한다 |
| **대안흐름** | 4a. access token 만료 시 refresh token으로 자동 갱신 |
| **예외흐름** | 3a. 비밀번호 불일치 시 401 Unauthorized <br/> 3b. 비활성 사용자 시 401 Unauthorized ("계정이 비활성화되었습니다") |
| **사후조건** | Zustand 스토어에 토큰과 사용자 정보 저장됨, Axios 인터셉터에 토큰 설정됨 |

#### UC-012: 시스템 모니터링

| 항목 | 내용 |
|------|------|
| **ID** | UC-012 |
| **이름** | 시스템 모니터링 |
| **액터** | 시스템 관리자 |
| **사전조건** | Prometheus + Grafana가 실행 중이고, 파이프라인이 메트릭을 노출하는 상태 |
| **기본흐름** | 1. 관리자가 대시보드의 모니터링 페이지 또는 Grafana에 접근한다 <br/> 2. 디바이스별 실시간 상태(online/offline/error)가 표시된다 <br/> 3. FPS, 지연, 관통률, GPU 온도/사용률 시계열 차트가 표시된다 <br/> 4. 알림 조건(GPU 과열, FPS 저하, 컨테이너 재시작 등) 충족 시 알림이 표시된다 |
| **대안흐름** | 없음 |
| **예외흐름** | 2a. 파이프라인 미응답(heartbeat 60초 초과) 시 디바이스를 offline으로 표시 |
| **사후조건** | 없음 (읽기 전용) |

#### UC-013: QoS 자동 강등

| 항목 | 내용 |
|------|------|
| **ID** | UC-013 |
| **이름** | QoS 자동 강등 |
| **액터** | 파이프라인 (시스템) |
| **사전조건** | 파이프라인이 실행 중인 상태 |
| **기본흐름** | 1. QoS Controller가 매 프레임 FPS와 지연을 모니터링한다 <br/> 2. FPS가 임계값 이하로 떨어지면 해당 레벨로 강등한다 (L0→L1→L2→L3→L4) <br/> 3. FPS가 회복되면 상위 레벨로 복귀한다 <br/> 4. QoS 레벨 변경을 로그에 기록하고 메트릭으로 노출한다 |
| **대안흐름** | 없음 |
| **예외흐름** | 2a. GPU 과열(95도) 또는 추적 완전 실패 시 L4로 즉시 강등 |
| **사후조건** | 시스템이 현재 QoS 레벨에 맞는 품질로 동작함 |

#### UC-014: 개점 전 셀프테스트

| 항목 | 내용 |
|------|------|
| **ID** | UC-014 |
| **이름** | 개점 전 셀프테스트 |
| **액터** | 파이프라인 (시스템), 시스템 관리자 |
| **사전조건** | 시스템이 부팅되고 Docker 서비스가 실행된 상태 |
| **기본흐름** | 1. `make self-test` 명령 또는 시스템 시작 시 자동 실행 <br/> 2. GPU 상태 확인 (nvidia-smi) <br/> 3. 카메라 캡처 테스트 (10프레임) <br/> 4. RTMPose 추론 테스트 (더미 프레임) <br/> 5. Warp 물리 초기화 테스트 <br/> 6. OpenGL 렌더링 테스트 <br/> 7. DB/Redis 연결 테스트 <br/> 8. E2E 파이프라인 테스트 (5프레임) <br/> 9. 결과를 Prometheus 메트릭으로 기록하고 PASS/FAIL 반환 |
| **대안흐름** | 없음 |
| **예외흐름** | 9a. FAIL 시 관리자에게 알림, 시스템은 L4(카메라 미러만) 모드로 가동 |
| **사후조건** | 셀프테스트 결과가 기록됨, PASS 시 전체 기능 가동 |

#### UC-015: 설치 캘리브레이션

| 항목 | 내용 |
|------|------|
| **ID** | UC-015 |
| **이름** | 설치 캘리브레이션 |
| **액터** | 시스템 관리자 (설치 기사) |
| **사전조건** | 스마트 미러가 매장에 물리적으로 설치되고, 카메라 거리/높이가 확정된 상태 |
| **기본흐름** | 1. 설치자가 `make calibrate` 명령을 실행한다 <br/> 2. 빈 방에서 Depth 프레임 10장을 촬영한다 <br/> 3. 설치자가 줄자로 측정한 카메라 높이(m)를 입력한다 <br/> 4. SVD로 바닥면 방정식을 피팅한다 <br/> 5. 카메라 intrinsics, 바닥면 파라미터를 `data/floor_config.json`에 저장한다 <br/> 6. 캘리브레이션 결과를 검증한다 (바닥면 법선 방향 확인) |
| **대안흐름** | 없음 |
| **예외흐름** | 4a. 바닥 포인트 부족 시 카메라 각도 조정 후 재시도 |
| **사후조건** | `data/floor_config.json`에 바닥면 방정식과 카메라 파라미터 저장됨 |

---

## 7. 데이터 요구사항

### 7.1 핵심 엔티티 및 관계

```mermaid
erDiagram
    stores ||--o{ devices : "보유"
    stores ||--o{ fitting_sessions : "발생"
    stores ||--o{ users : "소속 (nullable)"
    devices ||--o{ fitting_sessions : "사용"
    fitting_sessions ||--o{ fitting_events : "포함"
    garments ||--o{ fitting_events : "대상"
    garments ||--o{ garment_sizes : "사이즈 보유"
    garments ||--|| garment_materials : "재질 보유"

    stores {
        UUID id PK
        VARCHAR name
        VARCHAR location
        VARCHAR status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    devices {
        UUID id PK
        UUID store_id FK
        VARCHAR device_code UK
        VARCHAR gpu_model
        VARCHAR status
        VARCHAR api_key_hash
        TIMESTAMPTZ api_key_issued_at
        TIMESTAMPTZ last_heartbeat
        TIMESTAMPTZ created_at
    }

    garments {
        UUID id PK
        VARCHAR brand
        VARCHAR category
        VARCHAR sku_code UK
        VARCHAR name
        TEXT description
        TEXT texture_uri
        TEXT mesh_uri
        TEXT thumbnail_uri
        VARCHAR status
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }

    garment_sizes {
        UUID id PK
        UUID garment_id FK
        VARCHAR size_label
        NUMERIC chest_cm
        NUMERIC shoulder_cm
        NUMERIC waist_cm
        NUMERIC sleeve_cm
        NUMERIC length_cm
    }

    garment_materials {
        UUID id PK
        UUID garment_id FK_UK
        VARCHAR material_group
        NUMERIC stretch_warp
        NUMERIC stretch_weft
        NUMERIC bending_stiffness
        NUMERIC shear_coeff
        NUMERIC areal_density
        VARCHAR quality_grade
    }

    fitting_sessions {
        UUID id PK
        UUID store_id FK
        UUID device_id FK
        TIMESTAMPTZ started_at
        TIMESTAMPTZ ended_at
        NUMERIC avg_fps
        NUMERIC p95_latency_ms
        INT error_count
    }

    fitting_events {
        UUID id PK
        UUID session_id FK
        UUID garment_id FK
        VARCHAR selected_size
        VARCHAR fit_class
        JSONB fit_scores
        JSONB body_measurements
        NUMERIC confidence
        VARCHAR recommendation
        TIMESTAMPTZ timestamp
    }

    users {
        UUID id PK
        VARCHAR email UK
        VARCHAR password_hash
        VARCHAR full_name
        VARCHAR role
        UUID store_id FK
        BOOLEAN is_active
        TIMESTAMPTZ created_at
        TIMESTAMPTZ updated_at
    }
```

### 7.2 엔티티 설명

| 엔티티 | 설명 | 주요 제약조건 |
|--------|------|-------------|
| **stores** | 매장 정보 | status IN ('active', 'inactive', 'maintenance') |
| **devices** | 스마트 미러 디바이스 | device_code UNIQUE, status IN ('online', 'offline', 'error'), api_key_hash/api_key_issued_at 동시 NULL 또는 동시 NOT NULL |
| **garments** | 의류 기본 정보 | sku_code UNIQUE, category IN ('tshirt', 'shirt', 'jacket', 'pants'), status IN ('draft', 'active', 'inactive') |
| **garment_sizes** | 의류 사이즈별 치수 | (garment_id, size_label) UNIQUE, size_label IN ('XS','S','M','L','XL','XXL'), 모든 치수 > 0 |
| **garment_materials** | 의류 재질 물성 | garment_id UNIQUE (1:1), material_group IN ('knit','cotton_woven','stretch_blend','default'), stretch 0-1, stiffness > 0 |
| **fitting_sessions** | 피팅 세션 | ended_at > started_at (종료 시), (store_id, device_id) 복합 FK, device_id 활성 세션 Partial UNIQUE(ended_at IS NULL) |
| **fitting_events** | 프레임 단위 피팅 결과 | fit_class IN ('tight','slim','regular','relaxed','oversized'), confidence 0-1, selected_size/recommendation 복합 FK, fit_scores JSONB 필수 키/범위 CHECK |
| **users** | 대시보드 관리자 | email UNIQUE + 정규식 검증, role IN ('admin','store_manager','viewer'), role-store_id 조합 CHECK(admin=NULL, store_manager=NOT NULL), password_hash 필수 |

### 7.3 데이터 보존 정책

| 데이터 | 보관 기간 | 삭제 방법 | 비고 |
|--------|----------|----------|------|
| 사용자 원본 프레임 (RGB/Depth) | **저장 안 함** | GPU 메모리에서 즉시 폐기 | 개인영상정보 보호 |
| 피팅 이벤트 | 90일 | 자동 파티셔닝/삭제 | 성능 지표 + 핏 결과만 (비식별) |
| 피팅 세션 집계 | 1년 | 자동 삭제 | 통계 용도 |
| 시스템 메트릭 (Prometheus) | 30일 | Prometheus 보관 정책 | 성능 모니터링 |
| 감사 로그 | 1년 | 자동 아카이빙 | 관리자 행동 추적 |
| 의류 데이터 | 영구 (soft delete) | 수동 삭제만 가능 | 비즈니스 자산 |

### 7.4 개인정보 처리 방침

- **최소 수집 원칙**: 피팅 기능에 필수인 카메라 영상만 실시간 처리, 저장하지 않음
- **사전 고지**: 카메라 활성화 시 "촬영 중" 시각적 표시, "저장 안 함" 정책 미러에 안내
- **선택권 보장**: 사용자가 원하면 즉시 세션을 종료할 수 있음
- **비식별화**: 피팅 이벤트에는 개인 식별 정보 없이 성능/핏 데이터만 저장
- **접근 제어**: 관리 콘솔 RBAC + 감사 로그로 데이터 접근 추적

---

## 8. 인터페이스 요구사항

### 8.1 사용자 인터페이스

#### 8.1.1 미러 UI (PySide6 + QML)

**화면 구성**:
```
+------------------------------------------------------+
|                                                      |
|           QOpenGLWidget (전체 화면)                    |
|           GPU에서 직접 렌더링된 합성 영상               |
|                                                      |
|     +----------------+                               |
|     | FitOverlay     |  <-- QML 반투명 오버레이        |
|     | 어깨: 정사이즈   |                               |
|     | 가슴: 타이트     |                               |
|     +----------------+                               |
|                                                      |
+------------------------------------------------------+
|  [S] [M *] [L] [XL]     TSHIRT-001 / Cotton     88% |
|  SizeSelector            GarmentInfo          신뢰도  |
+------------------------------------------------------+
```

**UI 요구사항**:
- 전체 화면 4K (3840x2160) 렌더링
- 터치 입력 지원 (사이즈 선택, 의류 전환)
- QML 오버레이: 핏 정보, 사이즈 바, 의류 정보, 캘리브레이션 가이드, 상태 바
- 60fps 이상의 UI 갱신 주기 (파이프라인 FPS와 독립)
- 어두운 테마, 고대비 텍스트 (매장 조명 환경에서 가시성 확보)

#### 8.1.2 관리 대시보드 (React)

**페이지 구성**:

| 페이지 | 경로 | 주요 컴포넌트 | 접근 권한 |
|--------|------|-------------|----------|
| 로그인 | `/login` | 이메일/비밀번호 폼 | 공개 |
| 종합 현황 | `/dashboard` | KPI 카드, 최근 세션 목록, 활성 디바이스 | admin, store_manager, viewer |
| 의류 관리 | `/garments` | 의류 테이블, 필터, 등록/편집 폼 | admin, store_manager |
| 의류 상세 | `/garments/:id` | 의류 상세, 사이즈 표, 재질 정보 | admin, store_manager, viewer |
| 세션 로그 | `/sessions` | 세션 테이블, 기간/매장 필터, 상세 모달 | admin, store_manager, viewer |
| 모니터링 | `/monitoring` | 디바이스 상태, FPS/지연 차트, 알림 | admin |
| 매장 관리 | `/stores` | 매장 목록, 디바이스 관리 | admin |
| 사용자 관리 | `/users` | 사용자 목록, 등록/편집 폼 | admin |

### 8.2 시스템 인터페이스

#### 8.2.1 REST API (FastAPI)

| 메서드 | 경로 | 설명 | 인증 |
|--------|------|------|:----:|
| POST | `/api/v1/auth/login` | JWT 발급 | 불필요 |
| POST | `/api/v1/auth/refresh` | 토큰 갱신 | refresh token |
| GET | `/api/v1/garments` | 의류 목록 (페이지네이션) | 필요 |
| GET | `/api/v1/garments/{sku_code}` | 의류 상세 | 필요 |
| POST | `/api/v1/garments` | 의류 등록 | admin, store_manager |
| PUT | `/api/v1/garments/{id}` | 의류 수정 | admin, store_manager |
| DELETE | `/api/v1/garments/{id}` | 의류 삭제 | admin |
| GET | `/api/v1/fitting/sessions` | 세션 목록 | 필요 |
| GET | `/api/v1/fitting/sessions/{id}` | 세션 상세 | 필요 |
| POST | `/api/v1/fitting/sessions` | 세션 생성 | device |
| POST | `/api/v1/fitting/sessions/{id}/close` | 세션 종료 | device |
| GET | `/api/v1/stores` | 매장 목록 | 필요 |
| GET | `/api/v1/stores/{id}/metrics` | 매장 메트릭 | admin, store_manager |
| POST | `/api/v1/stores` | 매장 등록 | admin |
| POST | `/api/v1/stores/{id}/devices` | 디바이스 등록 | admin |
| GET | `/api/v1/health` | 헬스체크 | 불필요 |

#### 8.2.2 Redis Pub/Sub (파이프라인 -> API 서버)

| 채널 | 메시지 형식 | 용도 |
|------|-----------|------|
| `fitting:events` | msgpack 직렬화 FitResult | 피팅 이벤트 전달 |
| `fitting:sessions` | msgpack 직렬화 세션 시작/종료 | 세션 라이프사이클 |
| `device:heartbeat` | msgpack 직렬화 디바이스 상태 | heartbeat 전달 |
| `device:metrics` | msgpack 직렬화 파이프라인 메트릭 | 성능 메트릭 전달 |

#### 8.2.3 Redis 캐시 (의류 데이터)

| 키 패턴 | 값 | TTL | 용도 |
|---------|-----|-----|------|
| `garment:{sku_code}` | msgpack 직렬화 의류 전체 데이터 | 1시간 | 파이프라인 의류 로드 캐시 |
| `garment:list:active` | msgpack 직렬화 활성 의류 목록 | 5분 | 미러 의류 카탈로그 |

### 8.3 하드웨어 인터페이스

| 장치 | 사양 | 인터페이스 | 용도 |
|------|------|----------|------|
| **Intel RealSense D435i** | RGB 1280x720@30fps + Depth 848x480@30fps + IMU | USB 3.2 | RGB+Depth 영상 캡처 |
| **NVIDIA RTX 4090** | 24GB VRAM, 16384 CUDA 코어 | PCIe 4.0 | ML 추론, 물리 시뮬레이션, 렌더링 |
| **55인치 4K 디스플레이** | 3840x2160, 700nit 이상 | HDMI 2.1 / DisplayPort 1.4 | 미러 출력 |
| **터치 패널** | 정전식 멀티터치 | USB HID | 사용자 입력 |

---

## 9. 제약 조건

### 9.1 기술적 제약

| ID | 제약 | 설명 |
|----|------|------|
| TC-001 | GPU 의존성 | NVIDIA CUDA 12.x 호환 GPU 필수. AMD/Intel GPU 미지원 |
| TC-002 | 단일 사용자 | 한 번에 한 명의 사용자만 미러 앞에서 피팅 가능 |
| TC-003 | 상반신 전용 | Phase A에서는 상반신 의류(티셔츠, 셔츠, 재킷)만 지원 |
| TC-004 | 고정 설치 | 카메라 위치/높이가 고정된 매장 설치 환경 전제 |
| TC-005 | 네트워크 | 인터넷 연결 필수 아님 (로컬 실행 우선). 모니터링/대시보드는 네트워크 필요 |
| TC-006 | 조명 | 매장 실내 간접 조명 환경 전제. IR 간섭 최소화 필요 |
| TC-007 | Python GIL | 파이프라인이 단일 Python 프로세스이므로 CPU-bound 작업은 C 확장 또는 GPU로 오프로드 필요 |
| TC-008 | 메쉬 해상도 | 실시간 물리 시뮬레이션을 위해 의류 메쉬는 500-1000 vertex로 제한 |

### 9.2 비즈니스 제약

| ID | 제약 | 설명 |
|----|------|------|
| BC-001 | 개발 기간 | 2026-02-19 ~ 2026-04-03 (6.5주), Phase A 범위 |
| BC-002 | 팀 규모 | 6인 (CV/ML, 물리/그래픽스, 백엔드, 미러 UI, 인프라/대시보드, PM/QA) |
| BC-003 | 의류 데이터 | MVP 3-5벌 (GarmentCodeData 오픈소스 + CLO3D 보완). 실 브랜드 의류 온보딩은 Pilot Phase |
| BC-004 | 재질 파라미터 | 문헌 값 기반 대표 3셋(knit/cotton_woven/stretch_blend). 실측은 Pilot Phase |

### 9.3 규제 제약

| ID | 제약 | 설명 |
|----|------|------|
| RC-001 | 개인정보보호법 | 카메라 영상은 개인영상정보에 해당. 저장 금지, 실시간 처리 후 즉시 폐기 |
| RC-002 | 촬영 안내 의무 | 카메라 작동 시 사용자에게 시각적 안내 표시 필수 |
| RC-003 | 라이선스 | 상용 배포 경로에 Non-Commercial 라이선스 모델/가중치 사용 금지. Apache 2.0, MIT 등 상용 가능 라이선스만 |
| RC-004 | 접근성 | 매장 공용 디스플레이 특성상 일정 수준의 접근성 고려 (고대비 텍스트, 큰 터치 영역) |

---

## 10. 추적성 매트릭스

### 10.1 기능 요구사항 -> 유스케이스 매핑

| 유스케이스 | 관련 기능 요구사항 |
|-----------|------------------|
| UC-001: 가상 피팅 세션 시작 | FR-001, FR-002, FR-003, FR-011 |
| UC-002: 체형 캘리브레이션 | FR-003, FR-004, FR-012, FR-013, FR-014, FR-015, FR-016, FR-017, FR-018 |
| UC-003: 의류 가상 피팅 | FR-005, FR-007, FR-008, FR-009, FR-019, FR-020, FR-022, FR-023, FR-024, FR-025, FR-026 |
| UC-004: 사이즈 전환 | FR-006, FR-007, FR-021 |
| UC-005: 핏 결과 확인 | FR-008, FR-027, FR-028, FR-029, FR-030, FR-031, FR-032 |
| UC-006: 의류 등록/수정 | FR-033, FR-034, FR-035, FR-038, FR-039, FR-040, FR-059 |
| UC-007: 의류 조회 | FR-036, FR-037, FR-059 |
| UC-008: 피팅 세션 기록 | FR-041, FR-042, FR-043, FR-046 |
| UC-009: 세션 통계 조회 | FR-044, FR-045, FR-060 |
| UC-010: 매장/디바이스 관리 | FR-047, FR-048, FR-049, FR-050, FR-051, FR-052 |
| UC-011: 사용자 인증 | FR-053, FR-054, FR-055, FR-056, FR-057, FR-062 |
| UC-012: 시스템 모니터링 | FR-010, FR-051, FR-052, FR-058, FR-061, FR-065, FR-066 |
| UC-013: QoS 자동 강등 | FR-064, FR-068 |
| UC-014: 개점 전 셀프테스트 | FR-067 |
| UC-015: 설치 캘리브레이션 | (설치 시 1회 수행, 별도 FR 불필요) |

### 10.2 기능 요구사항 -> 시스템 컴포넌트 매핑

| 컴포넌트 | 관련 기능 요구사항 |
|---------|------------------|
| **Pipeline - Vision** | FR-001, FR-002, FR-014 |
| **Pipeline - Body Estimator** | FR-012, FR-013, FR-015, FR-016, FR-017, FR-018 |
| **Pipeline - Fit Engine** | FR-027, FR-028, FR-029, FR-030, FR-031, FR-032 |
| **Pipeline - Physics** | FR-019, FR-020, FR-021, FR-022 |
| **Pipeline - Renderer** | FR-023, FR-024, FR-025, FR-026 |
| **Pipeline - Display** | FR-001, FR-003, FR-004, FR-005, FR-006, FR-007, FR-008, FR-009, FR-010, FR-011 |
| **Pipeline - QoS** | FR-064, FR-067, FR-068 |
| **Backend - API** | FR-033~FR-057, FR-065, FR-066 |
| **Backend - Worker** | FR-042, FR-046 |
| **Dashboard** | FR-058~FR-063 |

### 10.3 비기능 요구사항 -> 검증 방법

| NFR ID | 검증 방법 |
|--------|----------|
| NFR-001 | 파이프라인 벤치마크: 1분간 평균 FPS 측정 |
| NFR-002 | Prometheus 히스토그램: p95 지연 대시보드 확인 |
| NFR-003 | 전용 측정 도구: 카메라 입력 → 화면 출력 시차 측정 |
| NFR-004 | pytest 부하 테스트: 동시 10개 요청 p95 응답 시간 |
| NFR-005 | 수동 테스트: 사이즈 버튼 터치 후 화면 갱신까지 타이머 측정 |
| NFR-006 | 10시간 연속 가동 테스트: 다운타임 기록 |
| NFR-007 | 프로세스 강제 종료 후 watchdog 복구 시간 측정 |
| NFR-008 | GPU 과열 시뮬레이션 후 L4 강등까지 소요 시간 |
| NFR-009~010 | 시드 데이터 투입 후 기능 테스트 |
| NFR-011~014 | 보안 체크리스트 기반 수동 검증 |
| NFR-015~018 | 감사: 로그/DB에 개인정보 미포함 확인 |
| NFR-019~022 | CI 파이프라인: 린트/테스트/커버리지 자동 측정 |
| NFR-023~025 | 호환성 테스트: 대상 환경에서 기능 확인 |

---

## 11. 부록

### 11.1 프레임 예산 (목표)

| 단계 | 목표 시간 | 담당 모듈 |
|------|----------|----------|
| 캡처 + GPU 업로드 | ≤3ms | Vision - Camera |
| 포즈/세그/깊이 추정 | ≤10ms | Vision - Tracker |
| Body State 업데이트 | ≤2ms | Vision - Body Estimator |
| 핏 엔진 계산 | ≤2ms | Physics - Fit Engine |
| 물리 상태 적분 | ≤6ms | Physics - Warp XPBD |
| 렌더 + 블렌딩 | ≤8ms | Rendering - GL Renderer |
| 출력 | ≤2ms | Display - QOpenGLWidget |
| **총합** | **≤33ms (약 30fps)** | |

### 11.2 QoS 강등 정책 상세

| 레벨 | 조건 | 조치 | 예상 FPS |
|------|------|------|:--------:|
| **L0** | fps >= 24, p95 <= 120ms | 전체 기능 | 24-30 |
| **L1** | fps 20-24 | 렌더 해상도 720p 강등 | 20-24 |
| **L2** | fps 15-20 | 물리 스텝 수 감소, 충돌 해상도 낮춤 | 15-20 |
| **L3** | fps < 15 | 물리 중단, 정적 텍스처 매핑만 | 15-24 |
| **L4** | 추적 실패 또는 GPU 과열 | 카메라 미러만 + 오류 표시 | 30+ |

### 11.3 핏 클래스 임계값

| 핏 클래스 | fit_score 범위 | 한국어 표시 |
|----------|:-------------:|-----------|
| tight | < 0.25 | 타이트 |
| slim | 0.25 - 0.40 | 슬림 |
| regular | 0.40 - 0.60 | 정사이즈 |
| relaxed | 0.60 - 0.75 | 여유 |
| oversized | >= 0.75 | 오버사이즈 |

### 11.4 RBAC 권한 매트릭스

| 리소스 | admin | store_manager | viewer | device |
|--------|:-----:|:------------:|:------:|:------:|
| 의류 등록/수정/삭제 | O | O (소속 매장) | X | X |
| 의류 조회 | O | O | O | O |
| 세션 조회 | O | O (소속 매장) | O (소속 매장) | X |
| 매장 관리 | O | X | X | X |
| 디바이스 관리 | O | X | X | X |
| 사용자 관리 | O | X | X | X |
| 시스템 모니터링 | O | O (소속 매장) | O (소속 매장) | X |
| 피팅 세션/이벤트 API | O | X | X | O |
| 메트릭 노출 | O | X | X | O |

### 11.5 GPU VRAM 배분

| 항목 | 예상 사용량 |
|------|-----------|
| RTMDet TensorRT 엔진 (인물 검출) | ~100MB |
| RTMPose TensorRT 엔진 (포즈 추정) | ~150MB |
| HMR 2.0 TensorRT 엔진 (3D 메쉬) | ~800MB |
| Warp 물리 시뮬레이션 버퍼 | ~500MB |
| OpenGL 렌더링 버퍼 (더블 버퍼링) | ~200MB |
| 의류 메쉬/텍스처 캐시 (10 SKU) | ~500MB |
| 프레임 처리 임시 버퍼 | ~300MB |
| **합계** | **~2.55GB / 24GB** |

### 11.6 재질 파라미터 프리셋 (MVP 기준)

| 재질군 | stretch_warp | stretch_weft | bending_stiffness | shear_coeff | areal_density (g/m2) |
|--------|:-----------:|:-----------:|:-----------------:|:-----------:|:-------------------:|
| **knit** | 0.15 | 0.20 | 0.003 | 0.002 | 180.0 |
| **cotton_woven** | 0.02 | 0.03 | 0.015 | 0.010 | 220.0 |
| **stretch_blend** | 0.08 | 0.12 | 0.008 | 0.006 | 280.0 |

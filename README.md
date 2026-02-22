# AutoFit

실시간 3D 가상 피팅 시스템. 매장 미러 디스플레이에서 고객의 신체를 실시간으로 인식하고, GPU 기반 물리 시뮬레이션으로 의류 핏을 가상으로 예측한다.

## 아키텍처

```
Camera ─→ RTMPose(TensorRT) ─→ BodyState ─→ FitEngine ─→ PhysicsEngine(Warp) ─→ Renderer(OpenGL)
                                                                                       │
                                                                              CUDA-GL interop
                                                                                       │
                                                                              PySide6 Display
Pipeline ──(Redis Pub/Sub)──→ API Server ──→ PostgreSQL
API Server ←──(REST)──→ React Dashboard
```

### 배포 모델

| 컴포넌트 | 실행 환경 | 비고 |
|----------|----------|------|
| 파이프라인 + 미러 UI | 호스트 OS (systemd) | GPU 직접 접근, X11 필수 |
| API / DB / Redis / 모니터링 | Docker Compose | 컨테이너화 |
| 관리 대시보드 | Nginx (정적 빌드) | SPA 서빙 |

## 기술 스택

| 영역 | 스택 |
|------|------|
| 미러 디스플레이 | PySide6 + QML + QOpenGLWidget |
| 관리 대시보드 | React 18 + TypeScript + Vite + Tailwind CSS |
| Backend | FastAPI + SQLAlchemy 2.0 + Alembic |
| Database | PostgreSQL 16 + Redis 7 |
| ML/CV | PyTorch 2.x + RTMPose + HMR 2.0 + TensorRT |
| 물리 시뮬레이션 | NVIDIA Warp (XPBD solver) |
| 렌더링 | OpenGL (moderngl) + CUDA-GL interop |
| 모니터링 | Prometheus + Grafana |
| 테스트 | pytest-bdd (BE) + Vitest (FE) |
| 패키지 관리 | uv (Python) + pnpm (Node.js) |

## 사전 요구사항

- **Python** 3.11+
- **Node.js** 18+ (22.x LTS 권장)
- **Docker** 20.10+ / Docker Compose 2.0+
- **NVIDIA GPU** (CUDA 12.x 호환, RTX 1660 Ti 이상 권장)
- **CUDA Toolkit** 12.x + cuDNN 8.x
- **X11 Display** (파이프라인 실행 시)

### 패키지 관리자 설치

```bash
# uv (Python)
curl -LsSf https://astral.sh/uv/install.sh | sh

# pnpm (Node.js)
npm install -g pnpm
```

## 빠른 시작

### 1. 환경 변수 설정

```bash
cp .env.example .env
# .env 파일을 열어 DB 비밀번호, JWT 시크릿 등을 수정
```

### 2. 인프라 시작

```bash
make dev-up
```

PostgreSQL, Redis, Prometheus, Grafana가 Docker Compose로 기동된다.

### 3. 백엔드

```bash
cd backend
uv sync                                    # 의존성 설치
uv run alembic upgrade head                # DB 마이그레이션
uv run python -m scripts.seed              # 시드 데이터 로드
uv run uvicorn app.main:app --reload       # 개발 서버 (http://localhost:8000)
```

### 4. 관리 대시보드

```bash
cd admin-dashboard
pnpm install                               # 의존성 설치
pnpm dev                                   # 개발 서버 (http://localhost:5173)
```

### 5. 파이프라인 (GPU 환경 필요)

```bash
cd pipeline
uv sync --extra gpu --extra dev            # 의존성 설치
uv run python app.py                       # 미러 앱 실행
```

## 주요 명령어

```bash
# 인프라
make dev-up              # 개발 환경 시작
make dev-down            # 개발 환경 종료
make dev-logs            # Docker 로그 확인

# 코드 품질
make lint                # 전체 린팅 (ruff + eslint)
make format              # 전체 포맷팅
make self-test           # 전체 테스트 실행

# 백엔드
cd backend
uv run pytest                              # 전체 테스트
uv run pytest tests/features/ -v           # BDD 시나리오 실행
uv run pytest tests/unit/ -v              # 단위 테스트

# 대시보드
cd admin-dashboard
pnpm test                                  # Vitest 실행
pnpm build                                 # 프로덕션 빌드

# 데이터
make seed                # 시드 데이터 로드
make openapi-export      # OpenAPI 스키마 내보내기
make api-types           # API 타입 자동 생성
```

## 프로젝트 구조

```
auto_fit/
├── backend/                 # FastAPI 백엔드
│   ├── app/
│   │   ├── api/v1/          # REST 라우터
│   │   ├── models/          # ORM 모델
│   │   ├── schemas/         # Pydantic 스키마
│   │   ├── services/        # 비즈니스 로직
│   │   ├── core/            # 보안, DI, 로깅, 메트릭
│   │   └── workers/         # Redis 이벤트 소비자
│   ├── alembic/             # DB 마이그레이션
│   └── tests/               # pytest + BDD
│
├── pipeline/                # 실시간 파이프라인 + 미러 UI
│   ├── core/                # 파이프라인 루프, QoS
│   ├── vision/              # RTMPose, 카메라
│   ├── physics/             # Warp XPBD, Fit Engine
│   ├── rendering/           # OpenGL, CUDA-GL interop
│   ├── display/             # QOpenGLWidget
│   └── ui/                  # QML
│
├── admin-dashboard/         # React 관리 대시보드
│   └── src/
│       ├── routes/          # 페이지 컴포넌트
│       ├── components/      # 재사용 컴포넌트
│       ├── hooks/           # TanStack Query 훅
│       ├── stores/          # Zustand 상태
│       └── api/             # API 클라이언트
│
├── infra/                   # Docker Compose, Nginx, Prometheus
├── docs/                    # 기술 문서
├── CLAUDE.md                # AI 개발 가이드
├── plan.md                  # 마스터 플랜
└── TASKS.md                 # 실행 태스크
```

## Docker Compose 서비스

| 서비스 | 포트 | 설명 |
|--------|------|------|
| postgres | 5432 | PostgreSQL 16 |
| redis | 6379 | Redis 7 (Pub/Sub + 캐시) |
| prometheus | 9090 | 메트릭 수집 |
| grafana | 3001 | 메트릭 시각화 |
| postgres-exporter | - | PostgreSQL 메트릭 |
| redis-exporter | - | Redis 메트릭 |

## 환경 변수

`.env.example` 참조. 주요 변수:

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL 연결 URL |
| `REDIS_URL` | `redis://:...@localhost:6379/0` | Redis 연결 URL |
| `JWT_SECRET_KEY` | `dev-secret-...` | JWT 서명 키 (프로덕션에서 변경 필수) |
| `APP_ENV` | `development` | 실행 환경 |
| `CORS_ALLOWED_ORIGINS` | `["http://localhost",...]` | CORS 허용 출처 |

## 시스템 서비스 등록 (프로덕션)

파이프라인을 systemd 서비스로 등록하여 자동 재시작을 설정한다:

```bash
# 서비스 계정 생성
sudo useradd -r -s /usr/sbin/nologin -G video autofit

# 서비스 파일 링크
sudo ln -s /opt/autofit/infra/scripts/autofit-pipeline.service /etc/systemd/system/

# 서비스 활성화 및 시작
sudo systemctl daemon-reload
sudo systemctl enable autofit-pipeline
sudo systemctl start autofit-pipeline

# 로그 확인
journalctl -u autofit-pipeline -f
```

## 개발 방법론

- **DB-First**: 스키마 → 마이그레이션 → ORM → 비즈니스 로직
- **BDD**: Given/When/Then 행동 스펙 → 구현 → 리팩토링
- **Tidy First**: 기능 구현 전 리팩토링 선행

## 팀

SSAFY 18기 4반 | 6명 | 2026.02.19 ~ 2026.04.03

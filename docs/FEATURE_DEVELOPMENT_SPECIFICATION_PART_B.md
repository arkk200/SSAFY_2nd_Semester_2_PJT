# AutoFit 기능개발명세서 Part B: 백엔드 API + 관리 대시보드

> **문서 버전**: v1.1
> **작성일**: 2026-02-22
> **작성자**: AutoFit 프로젝트팀
> **상태**: 확정
> **범위**: FastAPI 백엔드 (B1~B7) + React 관리 대시보드 (C1~C6)
> **관련 문서**: `docs/API_SPECIFICATION.md`, `docs/ERD.md`, `docs/DTO_SPECIFICATION.md`, `docs/REQUIREMENTS_SPECIFICATION.md`, `plan.md`
> **참고**: Part A는 파이프라인/미러 디스플레이를 다룬다.

---

### 문서 변경 이력

| 버전 | 날짜 | 작성자 | 변경 내용 |
|------|------|--------|----------|
| v1.1 | 2026-02-22 | AutoFit 팀 | ERD v1.1 무결성 규칙 반영 (세션 복합 FK/Partial UNIQUE, 이벤트 사이즈/JSONB CHECK, 배치 제한/오류 코드 정합화) |
| v1.0 | 2026-02-22 | AutoFit 팀 | 최초 작성 — Part B (백엔드 API + 관리 대시보드) |

---

## 목차

1. [문서 정보](#1-문서-정보)
2. [백엔드 API 기능 상세 (B1~B7)](#2-백엔드-api-기능-상세-b1b7)
3. [관리 대시보드 기능 상세 (C1~C6)](#3-관리-대시보드-기능-상세-c1c6)
4. [백엔드 데이터 흐름도](#4-백엔드-데이터-흐름도)
5. [대시보드 라우팅 구조](#5-대시보드-라우팅-구조)
6. [리스크 및 대안](#6-리스크-및-대안)

---

## 1. 문서 정보

### 1.1 목적

본 문서는 AutoFit 프로젝트의 **백엔드 API**와 **관리 대시보드**에 대한 기능개발명세를 정의한다. 각 기능 항목(B1~B7, C1~C6)에 대해 처리 흐름, BDD 시나리오, 예외 처리, 테스트 전략을 명시한다.

### 1.2 기술 스택 요약

| 계층 | 스택 |
|------|------|
| Backend | Python 3.11+ / FastAPI / SQLAlchemy 2.0 (async) / Pydantic v2 / Alembic |
| Database | PostgreSQL 16 / Redis 7 (Pub/Sub + 캐시) |
| Auth | JWT (python-jose + passlib[bcrypt]) |
| Frontend | React 18 + TypeScript / Vite / Zustand / TanStack Query / Tailwind CSS / Shadcn UI |
| Event | Redis Pub/Sub (파이프라인 -> API 워커) |
| Test | pytest + pytest-bdd (BE) / Vitest + Playwright (FE) |

### 1.3 공통 규격 참조

- API Base URL: `/api/v1`
- 공통 응답/에러 형식: `docs/API_SPECIFICATION.md` 1절 참조
- DTO 상세: `docs/DTO_SPECIFICATION.md` 참조
- DB 스키마: `docs/ERD.md` 참조

### 1.4 대시보드 공통 요건

- **반응형 레이아웃** (FR-063): Tailwind CSS로 데스크톱(1280px+), 태블릿(1024px+) 해상도에서 정상 표시. 모든 C1~C6 페이지에 공통 적용.

---

## 2. 백엔드 API 기능 상세 (B1~B7)

---

### B1. 인증/인가 (JWT, RBAC)

**설명**: JWT 기반 인증과 Role-Based Access Control을 통해 모든 API 접근을 제어한다.

**관련 요구사항**: FR-053, FR-054, FR-055, FR-056, FR-057

#### 처리 흐름

```
1. POST /api/v1/auth/login
   - 클라이언트: email + password 전송
   - 서버: users 테이블에서 email 조회 -> is_active 확인 -> bcrypt.verify(password, password_hash)
   - 성공: access_token(30분) + refresh_token(7일) 발급
   - 실패: AUTH_CREDENTIALS_INVALID (401)

2. 인증된 API 요청
   - Authorization: Bearer {access_token}
   - JWT 디코딩 -> sub(user_id), role, store_id 추출
   - 만료/무효 -> AUTH_TOKEN_EXPIRED / AUTH_TOKEN_INVALID (401)

3. RBAC 검증
   - admin: 전체 리소스 접근
   - store_manager: 소속 매장(store_id 일치) 리소스만 접근
   - viewer: 읽기 전용 (GET만 허용)
   - device: 피팅 이벤트/세션 쓰기만 허용 (X-Device-API-Key 인증)

4. 토큰 갱신
   - POST /api/v1/auth/refresh: refresh_token -> 새 access_token + refresh_token

5. 로그아웃
   - POST /api/v1/auth/logout: access_token을 Redis 블랙리스트에 추가 (TTL = 남은 만료시간)
```

#### 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| POST | `/auth/login` | 로그인 | 공개 |
| POST | `/auth/refresh` | 토큰 갱신 | 공개 (refresh_token 필요) |
| POST | `/auth/logout` | 로그아웃 | 인증 필요 |
| GET | `/auth/me` | 내 프로필 | 인증 필요 |

#### 보안 정책

- bcrypt cost factor: 12
- JWT 알고리즘: HS256
- HTTPS 필수 (프로덕션)
- Rate Limit: 로그인 5회/분 (IP 기준, Redis 카운터)
- 비밀번호 5회 연속 실패 -> 계정 15분 잠금 (Redis TTL)

#### BDD 시나리오

```gherkin
Feature: 인증
  Scenario: 유효한 자격 증명으로 로그인
    Given 이메일 "admin@autofit.kr" 비밀번호 "Secure123!" 사용자가 존재하고 활성 상태
    When POST /auth/login 요청
    Then 200 응답과 access_token, refresh_token 반환

  Scenario: 만료된 토큰으로 API 요청
    Given access_token이 만료된 상태
    When 인증 필요 API 요청
    Then 401 AUTH_TOKEN_EXPIRED 반환

  Scenario: store_manager가 타 매장 데이터 접근
    Given store_id="A" 소속 store_manager 사용자
    When store_id="B" 의류 목록 조회 요청
    Then 403 AUTH_PERMISSION_DENIED 반환

  Scenario: 비밀번호 5회 연속 실패 시 계정 잠금
    Given 유효한 이메일의 사용자
    When 잘못된 비밀번호로 5회 연속 로그인 시도
    Then 6번째 시도에서 AUTH_ACCOUNT_LOCKED 반환 (15분)
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| ORM 모델 | `backend/app/models/user.py` | users 테이블 매핑 |
| 보안 유틸 | `backend/app/core/security.py` | JWT 생성/검증, bcrypt, RBAC 의존성 |
| 라우터 | `backend/app/api/v1/auth.py` | 인증 엔드포인트 |
| 서비스 | `backend/app/services/auth_service.py` | 인증 비즈니스 로직 |

#### 테스트 전략

- **단위**: 토큰 생성/검증, bcrypt 해싱, RBAC 권한 판정
- **통합**: 로그인 -> 토큰 발급 -> 인증 요청 -> 갱신 -> 로그아웃 전체 흐름
- **BDD**: `backend/tests/features/auth.feature`

---

### B2. 의류 관리 CRUD

**설명**: 의류(garments), 사이즈(garment_sizes), 재질(garment_materials)을 하나의 도메인으로 관리한다. 생성/수정 시 sizes와 material을 트랜잭션 단위로 함께 처리한다.

**관련 요구사항**: FR-033, FR-034, FR-035, FR-036, FR-037, FR-038, FR-039, FR-040

#### 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| GET | `/garments` | 목록 조회 (필터/페이징) | admin, store_manager, viewer |
| GET | `/garments/{id}` | 상세 조회 (sizes + material JOIN) | admin, store_manager, viewer |
| POST | `/garments` | 생성 (sizes + material 동시) | admin, store_manager |
| PUT | `/garments/{id}` | 수정 | admin, store_manager |
| DELETE | `/garments/{id}` | Soft Delete (status -> inactive) | admin |
| PATCH | `/garments/{id}/status` | 상태 변경 (draft/active/inactive) | admin, store_manager |
| GET | `/garments/{id}/sizes` | 사이즈 목록 조회 | admin, store_manager, viewer |
| PUT | `/garments/{id}/sizes` | 사이즈 일괄 수정 | admin, store_manager |
| GET | `/garments/{id}/materials` | 재질 조회 | admin, store_manager, viewer |
| PUT | `/garments/{id}/materials` | 재질 수정 | admin, store_manager |

#### 필터/검색 파라미터 (GET /garments)

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `category` | string | tshirt, shirt, jacket |
| `brand` | string | 브랜드명 부분 일치 |
| `status` | string | draft, active, inactive |
| `search` | string | name 또는 sku_code 부분 일치 |
| `offset` | int | 페이징 오프셋 (기본 0) |
| `limit` | int | 페이징 크기 (기본 20, 최대 100) |
| `sort_by` | string | created_at, name, brand |
| `sort_order` | string | asc, desc |

#### 처리 흐름

```
POST /garments 생성 예시:
1. Pydantic 스키마 검증 (GarmentCreateRequest)
2. SKU 중복 검사 (SELECT ... WHERE sku_code = ?)
3. 트랜잭션 시작
   a. garments INSERT
   b. garment_sizes BULK INSERT (sizes 배열)
   c. garment_materials INSERT (material 객체)
4. 트랜잭션 커밋
5. 생성된 의류 상세 반환 (201)

DELETE /garments/{id}:
1. 의류 존재 확인
2. status = 'inactive' 로 UPDATE (soft delete)
3. 200 반환
```

#### 비즈니스 규칙

- SKU 코드는 전체 시스템에서 고유해야 한다 (DB UNIQUE 제약)
- `active` 상태의 의류만 파이프라인(미러 디스플레이)에서 사용 가능
- 삭제는 물리 삭제가 아닌 soft delete (`status = 'inactive'`)
- sizes 배열은 최소 1개 이상 필수
- material은 의류당 1개 (1:1 관계)

#### BDD 시나리오

```gherkin
Feature: 의류 관리
  Scenario: admin 권한으로 의류 생성 (sizes 포함)
    Given admin 역할의 인증된 사용자
    When POST /garments 요청 (name, sku_code, sizes 3개, material 포함)
    Then 201 응답과 생성된 의류 ID 반환
    And garment_sizes 테이블에 3건 생성 확인

  Scenario: 존재하는 SKU로 중복 생성 시도
    Given sku_code "TSH-001" 의류가 이미 존재
    When POST /garments 요청 (sku_code="TSH-001")
    Then 409 RESOURCE_ALREADY_EXISTS 반환

  Scenario: 카테고리 필터로 목록 조회
    Given tshirt 2건, shirt 1건 의류 존재
    When GET /garments?category=tshirt
    Then 200 응답과 items 2건 반환

  Scenario: soft delete 후 목록에서 제외
    Given active 상태 의류 1건
    When DELETE /garments/{id}
    Then status가 inactive로 변경
    And GET /garments?status=active 에서 해당 의류 제외
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| ORM 모델 | `backend/app/models/garment.py` | garments, garment_sizes, garment_materials |
| 스키마 | `backend/app/schemas/garment.py` | 요청/응답 Pydantic 스키마 |
| 라우터 | `backend/app/api/v1/garments.py` | REST 엔드포인트 |
| 서비스 | `backend/app/services/garment_service.py` | 트랜잭션 관리, 비즈니스 로직 |

#### 테스트 전략

- **단위**: 서비스 로직(SKU 중복 검사, soft delete 로직)
- **통합**: API 엔드포인트 전체 CRUD + 필터/페이징 검증
- **BDD**: `backend/tests/features/garment.feature`

---

### B3. 피팅 세션 관리

**설명**: 파이프라인(미러 디바이스)에서 시작/종료하는 피팅 세션의 생명주기를 관리한다.

**관련 요구사항**: FR-041, FR-043, FR-044, FR-045

#### 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| POST | `/fitting/sessions` | 세션 시작 | device |
| GET | `/fitting/sessions` | 목록 조회 (필터/페이징) | admin, store_manager, viewer |
| GET | `/fitting/sessions/{id}` | 상세 (이벤트 포함) | admin, store_manager, viewer |
| POST | `/fitting/sessions/{id}/close` | 세션 종료 | device |

#### 처리 흐름

```
세션 시작 (POST /fitting/sessions):
1. X-Device-API-Key로 디바이스 인증
2. store_id, device_id 존재 + device.status='online' 검증
3. (store_id, device_id) 조합이 devices 테이블과 일치하는지 복합 FK 규칙으로 검증
4. device_id 기준 열린 세션(ended_at IS NULL) 중복 여부를 Partial UNIQUE 규칙으로 검증
5. fitting_sessions INSERT (started_at = NOW())
6. 세션 ID 반환 (201)

세션 종료 (POST /fitting/sessions/{id}/close):
1. 세션 존재 + ended_at IS NULL 확인
2. 요청 본문에서 성능 지표 수신:
   - avg_fps, p95_latency_ms, error_count
3. UPDATE: ended_at = NOW(), 성능 지표 기록
4. 200 반환

목록 조회 필터:
- store_id, device_id, date_from, date_to, is_active(ended_at IS NULL)
```

#### BDD 시나리오

```gherkin
Feature: 피팅 세션
  Scenario: 유효한 디바이스에서 세션 시작
    Given store_id="S1" device_id="D1" 이 active 상태
    When POST /fitting/sessions 요청 (store_id, device_id)
    Then 201 응답과 session_id 반환
    And started_at이 현재 시각으로 기록

  Scenario: 활성 세션 종료 시 성능 지표 저장
    Given session_id="SS1" 이 활성 상태 (ended_at IS NULL)
    When POST /fitting/sessions/SS1/close (avg_fps=25.3, p95_latency_ms=85.2, error_count=2)
    Then ended_at이 기록되고 성능 지표가 저장

  Scenario: 이미 종료된 세션 재종료 시도
    Given session_id="SS1" 이 이미 종료 (ended_at IS NOT NULL)
    When POST /fitting/sessions/SS1/close
    Then 400 BUSINESS_RULE_VIOLATION 반환

  Scenario: 동일 디바이스에서 활성 세션 중복 생성 시도
    Given device_id="D1" 에 활성 세션(ended_at IS NULL)이 이미 존재
    When POST /fitting/sessions 요청 (device_id="D1")
    Then 400 BUSINESS_RULE_VIOLATION 반환 ("해당 디바이스에 이미 진행 중인 세션이 있습니다")
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| ORM 모델 | `backend/app/models/fitting.py` | fitting_sessions |
| 라우터 | `backend/app/api/v1/fitting.py` | 세션 엔드포인트 |
| 서비스 | `backend/app/services/fitting_service.py` | 세션 생명주기 관리 |

---

### B4. 피팅 이벤트 기록 (Redis Pub/Sub)

**설명**: 파이프라인이 Redis Pub/Sub으로 발행한 피팅 이벤트를 API 워커가 소비하여 PostgreSQL에 저장한다. 대시보드/디바이스용 REST 엔드포인트도 제공한다.

**관련 요구사항**: FR-042, FR-046

#### Redis Pub/Sub 처리 흐름

```
1. 파이프라인 (발행자)
   - Redis PUBLISH "fitting:events" {msgpack 인코딩된 이벤트}
   - 이벤트 필드: session_id, garment_id, selected_size, fit_class,
     fit_scores(JSONB), body_measurements(JSONB), confidence, recommendation, timestamp

2. API 워커 (소비자) - backend/app/workers/event_consumer.py
   - Redis SUBSCRIBE "fitting:events"
   - 메시지 수신 -> msgpack 디코딩 -> Pydantic 검증
   - 버퍼에 축적 (최대 100건 또는 1초 timeout)
   - Bulk INSERT (SQLAlchemy executemany)
   - 성공 -> 버퍼 초기화
   - 실패 -> DLQ(Dead Letter Queue) 채널에 재발행

3. 배치 처리 최적화
   - 최대 버퍼 크기: 100건
   - 플러시 간격: 1초 (타이머 기반)
   - 둘 중 하나 조건 충족 시 bulk insert 실행
```

#### REST 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| POST | `/fitting/events` | 이벤트 단건/배치 등록 | device |
| GET | `/fitting/sessions/{id}/events` | 세션별 이벤트 조회 | admin, store_manager, viewer |

#### BDD 시나리오

```gherkin
Feature: 피팅 이벤트
  Scenario: Redis 이벤트 발행 후 DB 저장 확인
    Given 활성 세션 session_id="SS1" 존재
    When 파이프라인이 Redis "fitting:events"에 이벤트 발행
    Then 워커가 소비하여 fitting_events 테이블에 저장

  Scenario: 50건 배치 이벤트 REST 등록
    Given 활성 세션 session_id="SS1" 존재
    When POST /fitting/events (events 배열 50건)
    Then 201 응답과 50건 전부 저장 확인

  Scenario: 유효성 실패 이벤트 DLQ 처리
    Given fit_class 값이 허용 범위 외인 이벤트
    When Redis 워커가 소비
    Then Pydantic 검증 실패 -> DLQ 채널에 전달
```

#### 예외 처리

| 예외 | 처리 |
|------|------|
| Redis 연결 끊김 | 재연결 3회 시도 (1초, 2초, 4초 간격), 실패 시 로컬 메모리 버퍼 |
| Pydantic 검증 실패 | DLQ Redis 채널(`fitting:events:dlq`)에 원본 메시지 + 에러 정보 발행 |
| PostgreSQL bulk insert 실패 | 트랜잭션 롤백 -> 건별 재시도 -> 개별 실패 건 DLQ |
| 세션 ID 미존재 | 이벤트 무시 + 경고 로그 |

#### 데이터 무결성 규칙 (ERD v1.1 반영)

- `selected_size`/`recommendation`은 `garment_sizes(garment_id, size_label)`에 존재하는 라벨만 허용한다 (복합 FK).
- `fit_scores`는 `chest`, `shoulder`, `waist`, `sleeve` 4개 키를 모두 포함해야 하며 값은 0~1 범위여야 한다 (DB CHECK).
- 이벤트는 열린 세션(`ended_at IS NULL`)에서만 허용한다.

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 이벤트 소비자 | `backend/app/workers/event_consumer.py` | Redis SUBSCRIBE + 배치 처리 |
| ORM 모델 | `backend/app/models/fitting.py` | fitting_events |
| 라우터 | `backend/app/api/v1/fitting.py` | 이벤트 REST 엔드포인트 |

---

### B5. 매장/디바이스 관리

**설명**: 매장 CRUD와 디바이스 등록/상태 관리. 디바이스는 주기적 하트비트로 생존 상태를 보고한다.

**관련 요구사항**: FR-047, FR-048, FR-049, FR-050, FR-051, FR-052

#### 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| GET | `/stores` | 매장 목록 | admin, store_manager(소속), viewer |
| GET | `/stores/{id}` | 매장 상세 (디바이스 포함) | admin, store_manager(소속), viewer |
| POST | `/stores` | 매장 생성 | admin |
| PUT | `/stores/{id}` | 매장 수정 | admin |
| DELETE | `/stores/{id}` | 매장 비활성화 | admin |
| GET | `/devices` | 디바이스 목록 | admin, store_manager(소속), viewer |
| GET | `/devices/{id}` | 디바이스 상세 | admin, store_manager(소속), viewer |
| POST | `/devices` | 디바이스 등록 | admin |
| PUT | `/devices/{id}` | 디바이스 수정 | admin |
| POST | `/devices/{id}/heartbeat` | 하트비트 수신 | device |

#### 디바이스 하트비트 처리

```
1. 파이프라인 -> POST /devices/{id}/heartbeat (30초 간격)
   - X-Device-API-Key 인증
   - last_heartbeat = NOW(), status = 'online' 갱신

2. 상태 감시 (백그라운드 태스크, 30초 주기)
   - SELECT * FROM devices WHERE status = 'online'
     AND last_heartbeat < NOW() - INTERVAL '60 seconds'
   - 해당 디바이스 status = 'offline' 갱신
   - Redis PUBLISH "device:status" {device_id, status: "offline"} (대시보드 알림용)
```

#### BDD 시나리오

```gherkin
Feature: 매장/디바이스 관리
  Scenario: 매장에 디바이스 등록
    Given store_id="S1" 매장이 active 상태
    When POST /devices (store_id="S1", device_code="MIRROR-001", gpu_model="GTX 1660 Ti")
    Then 201 응답과 디바이스 생성 확인
    And store_id 연결 확인

  Scenario: 디바이스 60초 무응답 시 offline 전환
    Given device_id="D1" 이 online 상태, last_heartbeat이 70초 전
    When 백그라운드 상태 감시 태스크 실행
    Then device_id="D1" status가 offline으로 변경

  Scenario: 하트비트 수신 시 상태 갱신
    Given device_id="D1" 이 offline 상태
    When POST /devices/D1/heartbeat
    Then status='online', last_heartbeat 갱신
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| ORM 모델 | `backend/app/models/store.py` | stores, devices |
| 라우터 | `backend/app/api/v1/stores.py`, `backend/app/api/v1/devices.py` | REST 엔드포인트 |
| 서비스 | `backend/app/services/store_service.py`, `backend/app/services/device_service.py` | 비즈니스 로직 |

---

### B6. 대시보드 통계 API

**설명**: 관리 대시보드에 표시할 집계 데이터를 제공한다. 자주 호출되는 통계는 Redis 캐시로 성능을 최적화한다.

**관련 요구사항**: FR-058

#### 엔드포인트

| Method | Path | 설명 | 캐시 TTL |
|--------|------|------|:--------:|
| GET | `/dashboard/overview` | 전체 요약 | 60초 |
| GET | `/dashboard/sessions/stats` | 기간별 세션 통계 | 60초 |
| GET | `/dashboard/garments/popular` | 인기 의류 TOP 10 | 300초 |
| GET | `/dashboard/performance` | 디바이스별 성능 지표 | 30초 |

#### 응답 구조

**GET /dashboard/overview**
```json
{
  "total_stores": 2,
  "active_devices": 3,
  "total_garments": 15,
  "total_sessions_today": 47,
  "avg_fps_today": 24.7,
  "online_device_ratio": 0.75
}
```

**GET /dashboard/sessions/stats?date_from=2026-02-15&date_to=2026-02-22&group_by=day**
```json
{
  "items": [
    {"date": "2026-02-15", "session_count": 32, "avg_fps": 25.1, "avg_duration_sec": 180},
    {"date": "2026-02-16", "session_count": 45, "avg_fps": 24.8, "avg_duration_sec": 210}
  ]
}
```

**GET /dashboard/garments/popular?limit=10&date_from=2026-02-01**
```json
{
  "items": [
    {"garment_id": "uuid", "sku_code": "TSH-001", "name": "기본 티셔츠", "event_count": 156, "most_selected_size": "M"}
  ]
}
```

**GET /dashboard/performance?store_id=uuid**
```json
{
  "items": [
    {"device_id": "uuid", "device_code": "MIRROR-001", "status": "online",
     "avg_fps": 25.3, "p95_latency_ms": 82.1, "uptime_ratio": 0.97, "error_rate": 0.02}
  ]
}
```

#### 처리 흐름

```
1. Redis 캐시 키 확인: dashboard:{endpoint}:{params_hash}
2. 캐시 히트 -> JSON 반환
3. 캐시 미스:
   a. PostgreSQL 집계 쿼리 실행
   b. 결과를 Redis SET (TTL 적용)
   c. JSON 반환
```

#### BDD 시나리오

```gherkin
Feature: 대시보드 통계
  Scenario: overview 조회 시 오늘 세션 수 정확도
    Given 오늘 피팅 세션 5건 완료
    When GET /dashboard/overview
    Then total_sessions_today = 5

  Scenario: 캐시 TTL 내 재요청 시 캐시 응답
    Given overview 최초 조회 완료 (캐시 생성)
    When 30초 이내 재조회
    Then PostgreSQL 쿼리 없이 캐시 응답 반환

  Scenario: 기간별 세션 통계 조회
    Given 2월 20일 세션 3건, 2월 21일 세션 5건 완료
    When GET /dashboard/sessions/stats?date_from=2026-02-20&date_to=2026-02-21&group_by=day
    Then items 배열에 2일치 통계가 반환되어야 한다
    And 각 항목에 session_count, avg_fps, avg_duration_sec이 포함되어야 한다

  Scenario: 인기 의류 TOP 10 조회
    Given 피팅 이벤트가 20건 이상 존재
    When GET /dashboard/garments/popular?limit=10
    Then 최대 10건의 의류가 event_count 내림차순으로 반환
    And 각 항목에 most_selected_size가 포함되어야 한다
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 라우터 | `backend/app/api/v1/dashboard.py` | 통계 엔드포인트 |
| 서비스 | `backend/app/services/dashboard_service.py` | 집계 쿼리 + 캐시 관리 |

---

### B7. 헬스체크 및 모니터링

**설명**: 시스템 상태 확인 및 Prometheus 메트릭 노출 엔드포인트를 제공한다.

**관련 요구사항**: FR-065, FR-066, FR-067

#### 엔드포인트

| Method | Path | 설명 | 권한 |
|--------|------|------|------|
| GET | `/health` | 기본 헬스체크 | 공개 |
| GET | `/health/detailed` | 상세 헬스체크 (DB/Redis) | admin, store_manager, viewer |
| GET | `/metrics` | Prometheus 메트릭 | 공개 (내부망) |

#### 응답 구조

**GET /health**
```json
{"status": "ok", "version": "1.0.0", "timestamp": "2026-02-22T09:00:00+09:00"}
```

**GET /health/detailed**
```json
{
  "status": "ok",
  "version": "1.0.0",
  "checks": {
    "postgresql": {"status": "ok", "latency_ms": 2.3},
    "redis": {"status": "ok", "latency_ms": 0.8}
  }
}
```

#### Prometheus 메트릭

| 메트릭 | 타입 | 설명 |
|--------|------|------|
| `autofit_http_requests_total` | Counter | HTTP 요청 수 (method, path, status) |
| `autofit_http_request_duration_seconds` | Histogram | 요청 처리 시간 |
| `autofit_fitting_events_total` | Counter | 처리된 피팅 이벤트 수 |
| `autofit_fitting_events_dlq_total` | Counter | DLQ 전달 이벤트 수 |
| `autofit_active_sessions` | Gauge | 현재 활성 세션 수 |
| `autofit_devices_online` | Gauge | 온라인 디바이스 수 |

#### BDD 시나리오

```gherkin
Feature: 헬스체크
  Scenario: 기본 헬스체크 정상
    When GET /health
    Then 200 응답과 status="ok" 반환

  Scenario: PostgreSQL 연결 실패 시 상세 헬스체크
    Given PostgreSQL 연결 불가 상태
    When GET /health/detailed
    Then 503 응답과 postgresql.status="error" 반환

  Scenario: Redis 연결 실패 시 상세 헬스체크
    Given Redis 연결 불가 상태
    When GET /health/detailed
    Then 503 응답과 redis.status="error" 반환
    And postgresql.status="ok" 반환 (독립 검증)

  Scenario: Prometheus 메트릭 노출
    Given API 서버가 정상 가동 중인 상태
    When GET /metrics
    Then autofit_http_requests_total 메트릭이 Prometheus 텍스트 형식으로 반환
    And autofit_active_sessions 게이지 메트릭이 포함되어야 한다
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 라우터 | `backend/app/api/v1/system.py` | 헬스체크 + 메트릭 |
| 미들웨어 | `backend/app/core/middleware.py` | 요청 계측 (Prometheus) |

---

## 3. 관리 대시보드 기능 상세 (C1~C6)

---

### C1. 로그인/로그아웃

**설명**: JWT 기반 인증 UI. 토큰은 메모리(Zustand store) 또는 httpOnly cookie에 저장한다.

**관련 요구사항**: FR-062

#### 화면 구성

- **로그인 페이지** (`/login`): 이메일 + 비밀번호 입력 폼, 에러 메시지 표시 영역
- **인증 후**: 대시보드(`/dashboard`)로 리다이렉트
- **토큰 만료**: Axios 인터셉터가 401 감지 -> refresh_token으로 자동 갱신 -> 실패 시 로그인 리다이렉트

#### 상태 관리 (Zustand)

```typescript
interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: UserProfile | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  refreshAccessToken: () => Promise<void>
}
```

#### 처리 흐름

```
1. 사용자: 이메일 + 비밀번호 입력 -> 로그인 버튼 클릭
2. Zod 폼 유효성 검증 (이메일 형식, 비밀번호 8자 이상)
3. POST /api/v1/auth/login 호출
4. 성공: Zustand store에 토큰 + 사용자 정보 저장 -> /dashboard 이동
5. 실패: 에러 메시지 표시

Axios 인터셉터:
- 요청: Authorization 헤더에 accessToken 자동 첨부
- 응답 401: refreshAccessToken() 호출 -> 성공 시 원래 요청 재시도 -> 실패 시 logout()
```

#### BDD 시나리오

```gherkin
Feature: 대시보드 로그인
  Scenario: 유효한 인증으로 대시보드 이동
    Given 로그인 페이지가 표시된 상태
    When 유효한 이메일과 비밀번호 입력 후 로그인 버튼 클릭
    Then /dashboard 페이지로 이동
    And 상단에 사용자 이름 표시

  Scenario: 토큰 만료 시 자동 갱신
    Given 대시보드에서 작업 중 access_token 만료
    When API 요청 발생
    Then refresh_token으로 새 access_token 발급
    And 원래 요청이 자동 재시도되어 성공

  Scenario: refresh_token도 만료 시 로그인 리다이렉트
    Given access_token과 refresh_token 모두 만료
    When API 요청 발생
    Then /login 페이지로 리다이렉트
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 페이지 | `admin-dashboard/src/routes/LoginPage.tsx` | 로그인 UI |
| 스토어 | `admin-dashboard/src/stores/authStore.ts` | 인증 상태 관리 |
| API 클라이언트 | `admin-dashboard/src/api/client.ts` | Axios 인스턴스 + 인터셉터 |
| 타입 | `admin-dashboard/src/api/types/auth.ts` | 인증 관련 TypeScript 타입 |

#### 테스트 전략

- **단위**: Zustand store 로직 (login, logout, refreshAccessToken)
- **컴포넌트**: LoginPage 렌더링 + 폼 유효성 + 에러 표시
- **E2E**: 로그인 -> 대시보드 이동 -> 로그아웃 전체 흐름 (Playwright)

---

### C2. 의류 SKU 관리

**설명**: 의류 CRUD를 위한 목록/상세/등록/수정 화면. TanStack Query로 서버 상태를 관리하고 Zod로 폼 유효성을 검증한다.

**관련 요구사항**: FR-059

#### 화면 구성

**목록 페이지** (`/garments`)
- 테이블 컬럼: 썸네일, SKU, 이름, 브랜드, 카테고리, 상태(뱃지), 생성일
- 상단 필터 바: 카테고리 셀렉트, 상태 셀렉트, 브랜드 검색, 텍스트 검색
- 페이징: offset/limit 기반, 이전/다음 버튼
- 행 클릭: 상세 페이지로 이동
- "+ 의류 등록" 버튼: 등록 페이지로 이동

**상세 페이지** (`/garments/:id`)
- 기본 정보 섹션: SKU, 이름, 브랜드, 카테고리, 상태, 설명
- 사이즈 탭: 사이즈별 치수 테이블 (chest_cm, shoulder_cm, waist_cm, sleeve_cm, length_cm)
- 재질 탭: material_group, stretch, bending_stiffness 등
- 액션 버튼: 수정, 상태 변경, 삭제 (권한별 표시)

**등록/수정 페이지** (`/garments/new`, `/garments/:id/edit`)
- 기본 정보 폼: name, sku_code, brand, category, description, texture_uri, mesh_uri
- 사이즈 동적 폼: 사이즈 행 추가/삭제, 각 행에 size_label + 5개 치수
- 재질 폼: material_group 셀렉트, 물성값 5개 입력
- 저장: POST/PUT -> 성공 시 상세 페이지로 이동

#### TanStack Query 훅

```typescript
// 의류 목록 조회
function useGarments(params: GarmentListParams): UseQueryResult<PaginatedResponse<Garment>>

// 의류 상세 조회
function useGarment(id: string): UseQueryResult<GarmentDetail>

// 의류 생성
function useCreateGarment(): UseMutationResult<Garment, Error, GarmentCreateRequest>

// 의류 수정
function useUpdateGarment(id: string): UseMutationResult<Garment, Error, GarmentUpdateRequest>

// 의류 삭제
function useDeleteGarment(): UseMutationResult<void, Error, string>
```

#### 처리 흐름

```
목록 조회:
1. 페이지 진입 -> useGarments(params) 호출
2. TanStack Query: 캐시 확인 -> 없으면 GET /garments?{params} 호출
3. 필터 변경 -> params 갱신 -> 쿼리 자동 재실행
4. 캐시 키: ['garments', params]

등록/수정:
1. 폼 입력 -> Zod 스키마 실시간 유효성 검증
2. 제출 -> useCreateGarment/useUpdateGarment mutation 호출
3. 성공 -> queryClient.invalidateQueries(['garments']) -> 목록 캐시 무효화
4. 실패 -> 서버 에러 메시지 표시
```

#### BDD 시나리오

```gherkin
Feature: 의류 SKU 관리 (대시보드)
  Scenario: 카테고리 필터로 목록 조회
    Given 의류 목록 페이지 표시
    When 카테고리 필터에서 "tshirt" 선택
    Then 테이블에 카테고리가 tshirt인 의류만 표시

  Scenario: 등록 폼에서 사이즈 미입력 시 유효성 에러
    Given 의류 등록 페이지 표시
    When 기본 정보만 입력하고 사이즈 0건인 상태에서 저장
    Then "사이즈를 최소 1개 이상 추가해주세요" 에러 메시지 표시

  Scenario: 의류 수정 후 목록 자동 갱신
    Given 의류 상세 페이지에서 이름 수정
    When 저장 버튼 클릭
    Then 의류 목록 페이지의 데이터가 자동 갱신
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 목록 페이지 | `admin-dashboard/src/routes/GarmentsPage.tsx` | 의류 목록 |
| 상세 페이지 | `admin-dashboard/src/routes/GarmentDetailPage.tsx` | 의류 상세 |
| 등록/수정 폼 | `admin-dashboard/src/routes/GarmentFormPage.tsx` | 의류 등록/수정 |
| Query 훅 | `admin-dashboard/src/hooks/useGarments.ts` | TanStack Query 훅 |
| API 타입 | `admin-dashboard/src/api/types/garment.ts` | 의류 관련 타입 |
| 컴포넌트 | `admin-dashboard/src/components/garments/` | GarmentTable, SizeForm, MaterialForm 등 |

#### 테스트 전략

- **단위**: Zod 스키마 유효성 검증, TanStack Query 훅 로직
- **컴포넌트**: 목록 테이블 렌더링, 폼 입력/유효성, 필터 동작
- **E2E**: 목록 -> 등록 -> 상세 -> 수정 -> 삭제 전체 흐름 (Playwright)

---

### C3. 피팅 세션 모니터링

**설명**: 피팅 세션 이력을 조회하고, 활성 세션을 실시간으로 모니터링한다.

**관련 요구사항**: FR-060

#### 화면 구성

**목록 페이지** (`/sessions`)
- 테이블 컬럼: 세션 ID(축약), 매장명, 디바이스 코드, 시작 시각, 종료 시각, 시간(분), 평균 FPS, 상태(뱃지)
- 필터: 날짜 범위(date picker), 매장 셀렉트, 디바이스 셀렉트, 활성/종료 필터
- 활성 세션 강조: ended_at IS NULL -> 녹색 뱃지 "진행 중"
- 실시간 업데이트: SSE(`/api/v1/sse/sessions`) 구독 -> 활성 세션 목록 자동 갱신

**상세 페이지** (`/sessions/:id`)
- 세션 기본 정보: 매장, 디바이스, 시작/종료, 성능 지표
- 이벤트 타임라인: 시간순으로 피팅 이벤트 목록 표시
  - 각 이벤트: garment name, selected_size, fit_class, confidence, timestamp
- 차트: 세션 내 FPS 추이 (시간축), 이벤트 분포 (파이 차트)

#### 실시간 업데이트 (SSE)

```
GET /api/v1/sse/sessions (Server-Sent Events)
- 이벤트 타입: session_started, session_closed, session_updated
- 데이터: {session_id, store_name, device_code, status, started_at, ...}
- 대시보드: EventSource API로 구독 -> 목록 자동 갱신
```

#### BDD 시나리오

```gherkin
Feature: 피팅 세션 모니터링
  Scenario: 날짜 필터로 세션 목록 조회
    Given 2월 20일 세션 3건, 2월 21일 세션 5건
    When 날짜 필터 "2026-02-21" 설정
    Then 5건의 세션만 표시

  Scenario: 활성 세션 실시간 표시
    Given 세션 목록 페이지 표시 중
    When 새 세션이 시작됨 (SSE 이벤트 수신)
    Then 목록 최상단에 "진행 중" 뱃지와 함께 새 세션 표시

  Scenario: 세션 상세에서 이벤트 타임라인 확인
    Given 세션 상세 페이지 (피팅 이벤트 10건)
    When 페이지 로드
    Then 시간순으로 10건의 이벤트 카드 표시
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 목록 페이지 | `admin-dashboard/src/routes/SessionsPage.tsx` | 세션 목록 |
| 상세 페이지 | `admin-dashboard/src/routes/SessionDetailPage.tsx` | 세션 상세 + 이벤트 타임라인 |
| Query 훅 | `admin-dashboard/src/hooks/useSessions.ts` | 세션 조회 훅 |
| SSE 훅 | `admin-dashboard/src/hooks/useSessionSSE.ts` | SSE 연결 + 실시간 갱신 |

---

### C4. 매장/디바이스 상태 대시보드

**설명**: 매장별 디바이스 현황을 카드 형태로 표시하고, 디바이스 상태 변경을 실시간으로 반영한다.

**관련 요구사항**: FR-048, FR-051

#### 화면 구성

**매장 관리 페이지** (`/stores`)
- 매장 카드 그리드: 매장명, 위치, 상태 뱃지, 디바이스 수, 온라인 수
- 카드 클릭: 매장 상세 (디바이스 목록) 확장
- "+ 매장 등록" 버튼 (admin 전용)

**디바이스 목록** (매장 상세 내)
- 테이블 컬럼: 디바이스 코드, GPU 모델, 상태(online/offline/error 뱃지), 마지막 하트비트
- 상태 뱃지 색상: online=녹색, offline=회색, error=빨강
- 실시간: SSE(`/api/v1/sse/devices`) 구독 -> 상태 변경 시 뱃지 자동 갱신

#### BDD 시나리오

```gherkin
Feature: 매장/디바이스 상태
  Scenario: 매장 카드에서 온라인 디바이스 수 확인
    Given 매장 "강남점" 디바이스 3대 중 2대 온라인
    When /stores 페이지 로드
    Then 강남점 카드에 "2/3 온라인" 표시

  Scenario: 디바이스 offline 전환 실시간 반영
    Given 매장 상세에서 디바이스 목록 표시 중
    When MIRROR-001 디바이스가 offline으로 전환 (SSE 이벤트)
    Then MIRROR-001 상태 뱃지가 회색 "offline"으로 변경

  Scenario: admin 전용 매장 등록 버튼 노출
    Given admin 역할로 /stores 페이지 접근
    When 페이지 로드
    Then "+ 매장 등록" 버튼이 표시되어야 한다
    And store_manager 역할에서는 해당 버튼이 숨겨져야 한다
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 페이지 | `admin-dashboard/src/routes/StoresPage.tsx` | 매장 + 디바이스 관리 |
| 컴포넌트 | `admin-dashboard/src/components/stores/StoreCard.tsx` | 매장 카드 |
| 컴포넌트 | `admin-dashboard/src/components/devices/DeviceTable.tsx` | 디바이스 테이블 |
| SSE 훅 | `admin-dashboard/src/hooks/useDeviceSSE.ts` | 디바이스 상태 실시간 |

---

### C5. 성능 모니터링

**설명**: 디바이스별 파이프라인 성능 지표를 시각화하고, 임계치 초과 시 경고를 표시한다.

**관련 요구사항**: FR-061

#### 화면 구성

**모니터링 페이지** (`/monitoring`)
- 매장 필터: 셀렉트 박스 (전체 / 개별 매장)
- 성능 카드 그리드 (디바이스별):
  - 평균 FPS (게이지 차트)
  - p95 레이턴시 (숫자 + 단위)
  - 가동률 (퍼센트 바)
  - 에러율 (퍼센트 + 경고 뱃지)
- 시계열 차트 (Recharts):
  - FPS 추이 (라인 차트, 최근 24시간)
  - 레이턴시 추이 (라인 차트)
- 임계치 경고:
  - FPS < 20: 주황 경고 뱃지
  - FPS < 15: 빨강 위험 뱃지
  - 에러율 > 5%: 빨강 경고 뱃지

#### 처리 흐름

```
1. 페이지 진입 -> GET /dashboard/performance?store_id={selected}
2. TanStack Query: 30초 주기 자동 갱신 (refetchInterval: 30000)
3. 데이터 수신 -> 카드 + 차트 렌더링
4. 임계치 초과 확인 -> 경고 뱃지 표시
```

#### BDD 시나리오

```gherkin
Feature: 성능 모니터링
  Scenario: FPS 저하 시 경고 뱃지 표시
    Given MIRROR-001 평균 FPS가 18
    When 모니터링 페이지 로드
    Then MIRROR-001 카드에 주황색 "FPS 저하" 경고 뱃지 표시

  Scenario: 에러율 초과 시 위험 뱃지
    Given MIRROR-002 에러율이 7%
    When 모니터링 페이지 로드
    Then MIRROR-002 카드에 빨간색 "에러율 초과" 뱃지 표시

  Scenario: 매장 필터 변경 시 데이터 갱신
    Given 전체 매장 성능 표시 중
    When 매장 필터를 "강남점"으로 변경
    Then 강남점 디바이스만 표시
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 페이지 | `admin-dashboard/src/routes/MonitoringPage.tsx` | 성능 모니터링 |
| 컴포넌트 | `admin-dashboard/src/components/monitoring/PerformanceCard.tsx` | 디바이스 성능 카드 |
| 컴포넌트 | `admin-dashboard/src/components/monitoring/FpsChart.tsx` | FPS 시계열 차트 |
| Query 훅 | `admin-dashboard/src/hooks/usePerformance.ts` | 성능 데이터 조회 |

---

### C6. 사용자 관리 (admin 전용)

**설명**: admin 역할만 접근 가능한 사용자 CRUD. 역할 할당과 매장 소속을 관리한다.

**관련 요구사항**: FR-056

#### 화면 구성

**사용자 관리 페이지** (`/users`) - admin 전용
- 테이블 컬럼: 이름, 이메일, 역할(뱃지), 소속 매장, 활성 여부, 생성일
- "+ 사용자 추가" 버튼 -> 생성 모달
- 행 클릭 -> 수정 모달

**생성/수정 모달**
- 입력 필드: full_name, email, password(생성 시만), role(셀렉트), store_id(store_manager인 경우), is_active(토글)
- role이 store_manager일 때만 store_id 셀렉트 표시
- 저장: POST/PUT /api/v1/users

#### RBAC 연동

```
- 라우트 가드: /users 경로 접근 시 authStore.user.role === 'admin' 확인
- admin이 아닌 경우 -> /dashboard로 리다이렉트
- 사이드바 메뉴: role 기반 필터링
  - admin: 모든 메뉴 표시
  - store_manager: 사용자 관리 메뉴 숨김
  - viewer: 쓰기 관련 버튼 숨김
```

#### BDD 시나리오

```gherkin
Feature: 사용자 관리
  Scenario: admin이 store_manager 계정 생성
    Given admin 역할로 사용자 관리 페이지 접근
    When "+ 사용자 추가" 클릭 후 role="store_manager", store_id="강남점" 입력하고 저장
    Then 사용자 목록에 새 store_manager 표시

  Scenario: store_manager가 사용자 관리 접근 시도
    Given store_manager 역할로 로그인
    When /users URL 직접 입력
    Then /dashboard로 리다이렉트

  Scenario: admin이 사용자 비활성화
    Given 활성 상태 사용자 "user@autofit.kr"
    When 수정 모달에서 is_active 토글 OFF 후 저장
    Then 해당 사용자의 다음 로그인 시도 시 AUTH_ACCOUNT_INACTIVE 반환
```

#### 관련 파일

| 파일 | 위치 | 역할 |
|------|------|------|
| 페이지 | `admin-dashboard/src/routes/UsersPage.tsx` | 사용자 목록 |
| 컴포넌트 | `admin-dashboard/src/components/users/UserFormModal.tsx` | 생성/수정 모달 |
| 라우트 가드 | `admin-dashboard/src/components/common/AdminGuard.tsx` | admin 전용 라우트 보호 |
| Query 훅 | `admin-dashboard/src/hooks/useUsers.ts` | 사용자 CRUD 훅 |

---

## 4. 백엔드 데이터 흐름도

```mermaid
sequenceDiagram
    participant P as 파이프라인
    participant R as Redis
    participant W as API 워커
    participant DB as PostgreSQL
    participant API as FastAPI
    participant D as 대시보드

    Note over P,D: 피팅 이벤트 흐름

    P->>R: PUBLISH "fitting:events" (msgpack)
    R->>W: SUBSCRIBE 수신
    W->>W: msgpack 디코딩 + Pydantic 검증
    W->>W: 버퍼 축적 (최대 100건 / 1초)
    W->>DB: Bulk INSERT fitting_events
    W-->>R: 실패 시 DLQ 발행

    Note over P,D: 디바이스 하트비트 흐름

    P->>API: POST /devices/{id}/heartbeat
    API->>DB: UPDATE last_heartbeat, status='online'
    API->>R: PUBLISH "device:status" (SSE 전파용)

    Note over P,D: 대시보드 조회 흐름

    D->>API: GET /dashboard/overview
    API->>R: 캐시 확인
    alt 캐시 히트
        R-->>API: 캐시 데이터
    else 캐시 미스
        API->>DB: 집계 쿼리 실행
        API->>R: SET 캐시 (TTL 60초)
    end
    API-->>D: JSON 응답

    Note over P,D: SSE 실시간 흐름

    D->>API: GET /sse/sessions (EventSource)
    R->>API: SUBSCRIBE "session:events"
    API-->>D: SSE event: session_started
    API-->>D: SSE event: session_closed
```

---

## 5. 대시보드 라우팅 구조

### React Router 구성

| 경로 | 컴포넌트 | 권한 | 설명 |
|------|---------|------|------|
| `/login` | `LoginPage` | 공개 | 로그인 |
| `/dashboard` | `DashboardPage` | 인증 필요 | 전체 요약 (overview) |
| `/garments` | `GarmentsPage` | 인증 필요 | 의류 목록 |
| `/garments/new` | `GarmentFormPage` | admin, store_manager | 의류 등록 |
| `/garments/:id` | `GarmentDetailPage` | 인증 필요 | 의류 상세 |
| `/garments/:id/edit` | `GarmentFormPage` | admin, store_manager | 의류 수정 |
| `/sessions` | `SessionsPage` | 인증 필요 | 세션 목록 |
| `/sessions/:id` | `SessionDetailPage` | 인증 필요 | 세션 상세 + 이벤트 |
| `/stores` | `StoresPage` | 인증 필요 | 매장/디바이스 관리 |
| `/monitoring` | `MonitoringPage` | 인증 필요 | 성능 모니터링 |
| `/users` | `UsersPage` | admin 전용 | 사용자 관리 |

### 레이아웃 구조

```
<App>
  <Routes>
    <Route path="/login" element={<LoginPage />} />
    <Route element={<AuthGuard />}>          {/* 인증 확인 */}
      <Route element={<DashboardLayout />}>  {/* 사이드바 + 헤더 */}
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/garments" element={<GarmentsPage />} />
        <Route path="/garments/new" element={<GarmentFormPage />} />
        <Route path="/garments/:id" element={<GarmentDetailPage />} />
        <Route path="/garments/:id/edit" element={<GarmentFormPage />} />
        <Route path="/sessions" element={<SessionsPage />} />
        <Route path="/sessions/:id" element={<SessionDetailPage />} />
        <Route path="/stores" element={<StoresPage />} />
        <Route path="/monitoring" element={<MonitoringPage />} />
        <Route element={<AdminGuard />}>     {/* admin 전용 */}
          <Route path="/users" element={<UsersPage />} />
        </Route>
      </Route>
    </Route>
  </Routes>
</App>
```

### 사이드바 메뉴 (역할별 필터링)

| 메뉴 | 아이콘 | admin | store_manager | viewer |
|------|--------|:-----:|:------------:|:------:|
| 대시보드 | LayoutDashboard | O | O | O |
| 의류 관리 | Shirt | O | O | O |
| 세션 모니터링 | Activity | O | O | O |
| 매장/디바이스 | Store | O | O | O |
| 성능 모니터링 | Gauge | O | O | O |
| 사용자 관리 | Users | O | X | X |

---

## 6. 리스크 및 대안

### 6.1 백엔드 리스크

| ID | 리스크 | 확률 | 영향 | 완화 전략 | 대안 |
|----|--------|:----:|:----:|----------|------|
| BR-1 | Redis Pub/Sub 메시지 유실 | 중간 | 높음 | 워커 재연결 로직 + 로컬 버퍼 | Redis Streams(XADD/XREADGROUP) 전환으로 메시지 보장 |
| BR-2 | 피팅 이벤트 대량 유입 시 DB 부하 | 중간 | 중간 | bulk insert + 배치 처리 (100건/1초) | 이벤트 샘플링 비율 조정 (전수 -> 1/N 저장) |
| BR-3 | JWT 토큰 탈취 | 낮음 | 높음 | HTTPS 필수, 짧은 access_token 만료(30분), Redis 블랙리스트 | access_token 15분으로 축소, IP 바인딩 검증 추가 |
| BR-4 | SQLAlchemy async 세션 누수 | 낮음 | 중간 | 의존성 주입으로 세션 생명주기 관리, contextmanager 패턴 | 연결 풀 모니터링 + max_overflow 제한 |
| BR-5 | Alembic 마이그레이션 충돌 | 중간 | 낮음 | 마이그레이션은 한 명만 생성 규칙 | alembic merge heads로 충돌 해결 |
| BR-6 | Redis 캐시 정합성 | 낮음 | 낮음 | 짧은 TTL(30-300초) + write-through 무효화 | 캐시 미사용 fallback (직접 DB 쿼리) |

### 6.2 대시보드 리스크

| ID | 리스크 | 확률 | 영향 | 완화 전략 | 대안 |
|----|--------|:----:|:----:|----------|------|
| DR-1 | SSE 연결 불안정 | 중간 | 중간 | 자동 재연결 로직 (EventSource 기본 지원) + 폴링 fallback | 30초 주기 polling으로 대체 |
| DR-2 | 대시보드 개발 일정 지연 | 중간 | 낮음 | 크리티컬 패스 아님 (plan.md S4). W5까지 최소 기능만 구현 | 의류 CRUD + 세션 목록만 구현, 차트/모니터링은 Phase B |
| DR-3 | Shadcn UI 커스터마이징 한계 | 낮음 | 낮음 | 기본 컴포넌트 최대 활용, 필요 시 직접 구현 | Headless UI (Radix) 직접 사용 |
| DR-4 | TanStack Query 캐시 무효화 누락 | 중간 | 낮음 | mutation onSuccess에서 관련 쿼리 invalidate 패턴 표준화 | staleTime 짧게 설정 (10초) |
| DR-5 | 브라우저 호환성 | 낮음 | 낮음 | Chrome 최신 2버전만 지원 (매장 관리 환경 통제) | - |

### 6.3 우선순위별 구현 순서

대시보드는 크리티컬 패스가 아니므로, 백엔드 API를 우선 완성하고 대시보드는 단계적으로 구현한다.

**Phase 1 (W3): 필수**
- B1 인증/인가
- B2 의류 CRUD
- C1 로그인

**Phase 2 (W4): 핵심**
- B3 피팅 세션
- B4 피팅 이벤트 (Redis 워커)
- B5 매장/디바이스
- C2 의류 SKU 관리

**Phase 3 (W5-W6): 완성**
- B6 대시보드 통계
- B7 헬스체크/모니터링
- C3 세션 모니터링
- C4 매장/디바이스 대시보드
- C5 성능 모니터링
- C6 사용자 관리

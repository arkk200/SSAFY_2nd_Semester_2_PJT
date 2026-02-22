# AutoFit ERD (Entity-Relationship Diagram)

> **문서 버전**: v1.1
> **작성일**: 2026-02-22
> **대상 DBMS**: PostgreSQL 16
> **마이그레이션 도구**: Alembic (SQLAlchemy 2.0)
> **관련 문서**: `plan.md`, `docs/TECH_STACK_AND_ARCHITECTURE.md` v2.0, `CLAUDE.md`

---

## 목차

1. [개요](#1-개요)
2. [데이터 모델 설계 원칙](#2-데이터-모델-설계-원칙)
3. [전체 ERD](#3-전체-erd)
4. [엔티티 상세 명세](#4-엔티티-상세-명세)
5. [관계 상세](#5-관계-상세)
6. [인덱스 전략](#6-인덱스-전략)
7. [데이터 보존 정책](#7-데이터-보존-정책)
8. [시드 데이터](#8-시드-데이터)
9. [마이그레이션 전략](#9-마이그레이션-전략)
10. [DDL 스크립트](#10-ddl-스크립트)

---

## 1. 개요

AutoFit은 리테일 매장의 스마트 미러에서 고객이 의류를 가상으로 입어보고, 실시간으로 사이즈 적합도와 재질별 거동 차이를 확인하는 서비스이다. 본 문서는 AutoFit 서비스의 전체 데이터 모델을 정의한다.

### 1.1 핵심 도메인

| 도메인 | 설명 | 핵심 엔티티 |
|--------|------|------------|
| **매장 관리** | 매장, 디바이스(미러 하드웨어), 관리자 계정 | `stores`, `devices`, `users` |
| **의류 관리** | 의류 메타데이터, 사이즈별 치수, 재질 물성 | `garments`, `garment_sizes`, `garment_materials` |
| **피팅 분석** | 피팅 세션, 프레임 단위 핏 결과 | `fitting_sessions`, `fitting_events` |

### 1.2 데이터 규모 예상

| 엔티티 | Phase A (MVP) | Pilot | Production v1 |
|--------|:------------:|:-----:|:-------------:|
| stores | 1-2 | 5-10 | 50+ |
| devices | 2-4 | 10-30 | 100+ |
| garments | 3-5 | 30-50 | 500+ |
| fitting_sessions | 수백/일 | 수천/일 | 수만/일 |
| fitting_events | 수천/일 | 수만/일 | 수십만/일 |

---

## 2. 데이터 모델 설계 원칙

### 2.1 DB-First 접근법

CLAUDE.md에 명시된 DB-First 원칙을 엄격히 따른다.

1. **스키마 우선**: DDL을 먼저 작성하고, 제약조건을 데이터베이스 레벨에서 강제한다
2. **애플리케이션 검증은 2차 방어**: Pydantic 스키마는 보조적 역할이며, 최종 데이터 무결성은 DB가 보장한다
3. **마이그레이션 추적**: 모든 스키마 변경은 Alembic 마이그레이션으로 버전 관리한다

### 2.2 설계 결정 근거

| 결정 | 근거 |
|------|------|
| PK를 UUID로 통일 | 분산 환경에서 충돌 없는 ID 생성, 디바이스 로컬 생성 후 서버 동기화 가능 |
| TIMESTAMPTZ 사용 | 다중 타임존 매장 운영 대비, UTC 기준 저장 |
| CHECK 제약조건 적극 활용 | 잘못된 데이터가 DB에 들어오는 것 자체를 원천 차단 |
| JSONB 타입 활용 | 핏 스코어, 신체 측정값 등 구조가 유동적인 데이터에 한정 사용 |
| ON DELETE CASCADE/SET NULL 명시 | 참조 무결성 정책을 관계별로 명확히 정의 |
| NUMERIC 타입 (FLOAT 미사용) | 치수/물성값의 정확한 소수점 연산 보장, 부동소수점 오차 방지 |
| 교차 무결성은 복합 FK로 강제 | `fitting_sessions.store_id`와 `device_id` 불일치 데이터 유입 방지 |
| 활성 세션 단일성은 Partial UNIQUE로 강제 | 디바이스당 동시 활성 세션 1개 보장을 애플리케이션/DB 이중 방어 |
| 디바이스 API 키는 해시만 저장 | 원문 API 키 비저장으로 유출 시 피해 최소화 |
| JSONB 핵심 필드는 DB CHECK로 스키마 고정 | `fit_scores` 필수 키/범위를 DB 레벨에서 직접 보장 |

### 2.3 네이밍 규칙

| 대상 | 규칙 | 예시 |
|------|------|------|
| 테이블 | 복수형 snake_case | `garment_sizes` |
| 컬럼 | snake_case | `chest_cm`, `fit_class` |
| PK | `id` | `id UUID` |
| FK | `참조테이블_단수_id` | `store_id`, `garment_id` |
| 인덱스 | `idx_테이블_컬럼` | `idx_devices_store_id` |
| CHECK | `chk_테이블_설명` | `chk_garments_status` |
| UNIQUE | `uq_테이블_컬럼` | `uq_garment_sizes_garment_size` |

---

## 3. 전체 ERD

### 3.1 Mermaid ER 다이어그램

```mermaid
erDiagram
    stores {
        UUID id PK "매장 고유 식별자"
        VARCHAR(100) name "매장명"
        VARCHAR(200) location "매장 위치 (주소)"
        VARCHAR(16) status "매장 상태: active, inactive, maintenance"
        TIMESTAMPTZ created_at "생성 일시"
        TIMESTAMPTZ updated_at "수정 일시"
    }

    devices {
        UUID id PK "디바이스 고유 식별자"
        UUID store_id FK "소속 매장 ID"
        VARCHAR(32) device_code "디바이스 고유 코드 (UNIQUE)"
        VARCHAR(64) gpu_model "GPU 모델명"
        VARCHAR(16) status "디바이스 상태: online, offline, error"
        VARCHAR(255) api_key_hash "디바이스 API 키 해시 (bcrypt, nullable)"
        TIMESTAMPTZ api_key_issued_at "API 키 발급/회전 시각"
        TIMESTAMPTZ last_heartbeat "최근 하트비트 시각"
        TIMESTAMPTZ created_at "생성 일시"
    }

    users {
        UUID id PK "사용자 고유 식별자"
        VARCHAR(255) email "이메일 (UNIQUE)"
        VARCHAR(255) password_hash "비밀번호 해시"
        VARCHAR(100) full_name "이름"
        VARCHAR(16) role "역할: admin, store_manager, viewer"
        UUID store_id FK "소속 매장 ID (nullable)"
        BOOLEAN is_active "활성 여부"
        TIMESTAMPTZ created_at "생성 일시"
        TIMESTAMPTZ updated_at "수정 일시"
    }

    garments {
        UUID id PK "의류 고유 식별자"
        VARCHAR(64) brand "브랜드명"
        VARCHAR(32) category "카테고리: tshirt, shirt, jacket, pants"
        VARCHAR(64) sku_code "SKU 코드 (UNIQUE)"
        VARCHAR(200) name "의류명"
        TEXT description "설명"
        TEXT texture_uri "텍스처 파일 URI"
        TEXT mesh_uri "3D 메쉬 파일 URI"
        TEXT thumbnail_uri "썸네일 이미지 URI"
        VARCHAR(16) status "상태: draft, active, inactive"
        TIMESTAMPTZ created_at "생성 일시"
        TIMESTAMPTZ updated_at "수정 일시"
    }

    garment_sizes {
        UUID id PK "사이즈 항목 고유 식별자"
        UUID garment_id FK "의류 ID"
        VARCHAR(8) size_label "사이즈 라벨: XS, S, M, L, XL, XXL"
        NUMERIC chest_cm "가슴 둘레 (cm)"
        NUMERIC shoulder_cm "어깨 너비 (cm)"
        NUMERIC waist_cm "허리 둘레 (cm)"
        NUMERIC sleeve_cm "소매 길이 (cm)"
        NUMERIC length_cm "총 길이 (cm)"
    }

    garment_materials {
        UUID id PK "재질 속성 고유 식별자"
        UUID garment_id FK "의류 ID (UNIQUE, 1:1)"
        VARCHAR(32) material_group "재질 그룹: knit, cotton_woven, stretch_blend, default"
        NUMERIC stretch_warp "경사 방향 신축률 (0~1)"
        NUMERIC stretch_weft "위사 방향 신축률 (0~1)"
        NUMERIC bending_stiffness "굽힘 강성"
        NUMERIC shear_coeff "전단 계수"
        NUMERIC areal_density "면적 밀도 (g/m2)"
        CHAR(1) quality_grade "품질 등급: A, B, C"
    }

    fitting_sessions {
        UUID id PK "세션 고유 식별자"
        UUID store_id FK "매장 ID"
        UUID device_id FK "디바이스 ID"
        TIMESTAMPTZ started_at "세션 시작 시각"
        TIMESTAMPTZ ended_at "세션 종료 시각 (nullable)"
        NUMERIC avg_fps "평균 FPS"
        NUMERIC p95_latency_ms "p95 지연 시간 (ms)"
        INT error_count "오류 횟수"
    }

    fitting_events {
        UUID id PK "이벤트 고유 식별자"
        UUID session_id FK "세션 ID"
        UUID garment_id FK "의류 ID"
        VARCHAR(8) selected_size "선택된 사이즈"
        VARCHAR(16) fit_class "핏 클래스: tight, slim, regular, relaxed, oversized"
        JSONB fit_scores "부위별 핏 점수"
        JSONB body_measurements "신체 측정값"
        NUMERIC confidence "추정 신뢰도 (0~1)"
        VARCHAR(8) recommendation "추천 사이즈"
        TIMESTAMPTZ timestamp "이벤트 발생 시각"
    }

    %% 관계 정의
    stores ||--o{ devices : "매장에 디바이스 배치"
    stores ||--o{ users : "매장 관리자 소속"
    stores ||--o{ fitting_sessions : "매장에서 세션 발생"
    devices ||--o{ fitting_sessions : "디바이스에서 세션 실행"
    garments ||--o{ garment_sizes : "의류별 사이즈 치수"
    garment_sizes ||--o{ fitting_events : "선택/추천 사이즈 무결성"
    garments ||--o| garment_materials : "의류별 재질 속성"
    garments ||--o{ fitting_events : "의류별 피팅 이벤트"
    fitting_sessions ||--o{ fitting_events : "세션 내 피팅 이벤트"
```

### 3.2 관계 요약 다이어그램

```
stores (매장)
├── 1:N → devices (디바이스)
├── 1:N → users (관리자 - store_manager만 해당)
└── 1:N → fitting_sessions (피팅 세션)
                └── 1:N → fitting_events (피팅 이벤트)

devices (디바이스)
└── 1:N → fitting_sessions (피팅 세션, store_id+device_id 복합 무결성)

garments (의류)
├── 1:N → garment_sizes (사이즈별 치수)
├── 1:1 → garment_materials (재질 속성)
└── 1:N → fitting_events (피팅 이벤트)

garment_sizes (의류 사이즈)
└── 1:N → fitting_events (selected_size/recommendation 무결성)
```

---

## 4. 엔티티 상세 명세

### 4.1 stores (매장)

**목적**: 서비스가 배포된 리테일 매장 정보를 관리한다. 모든 디바이스, 관리자, 피팅 세션은 특정 매장에 소속된다. 매장은 시스템의 최상위 조직 단위이다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 매장 고유 식별자 |
| `name` | `VARCHAR(100)` | `NOT NULL` | - | 매장명 (예: "강남 플래그십") |
| `location` | `VARCHAR(200)` | - | `NULL` | 매장 위치 (주소) |
| `status` | `VARCHAR(16)` | `NOT NULL`, `CHECK` | `'active'` | 매장 상태 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 생성 일시 |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 최종 수정 일시 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_stores_status` | `status IN ('active', 'inactive', 'maintenance')` | 매장은 운영, 비운영, 점검 중 세 가지 상태만 허용 |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_stores` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `idx_stores_status` | `status` | B-Tree | 상태별 매장 목록 조회 (대시보드 필터링) |

#### 비즈니스 규칙

- `maintenance` 상태인 매장의 디바이스는 대시보드에서 경고 표시
- `inactive` 매장은 신규 피팅 세션 생성 불가 (애플리케이션 레벨 검증)
- `updated_at`은 매장 정보 변경 시 트리거 또는 애플리케이션에서 갱신

---

### 4.2 devices (디바이스)

**목적**: 매장에 설치된 미러 하드웨어(스마트 미러) 정보를 관리한다. 각 디바이스는 GPU 모델, 온/오프라인 상태, 마지막 하트비트 시각을 기록하여 실시간 모니터링을 지원한다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 디바이스 고유 식별자 |
| `store_id` | `UUID` | `NOT NULL`, `FK → stores(id)` | - | 소속 매장 ID |
| `device_code` | `VARCHAR(32)` | `UNIQUE`, `NOT NULL` | - | 디바이스 고유 코드 (예: "MR-GN-001") |
| `gpu_model` | `VARCHAR(64)` | - | `NULL` | GPU 모델명 (예: "NVIDIA GTX 1660 Ti") |
| `status` | `VARCHAR(16)` | `NOT NULL`, `CHECK` | `'offline'` | 디바이스 상태 |
| `api_key_hash` | `VARCHAR(255)` | - | `NULL` | 디바이스 API 키 해시 (bcrypt) |
| `api_key_issued_at` | `TIMESTAMPTZ` | - | `NULL` | API 키 발급/회전 시각 |
| `last_heartbeat` | `TIMESTAMPTZ` | - | `NULL` | 최근 하트비트 수신 시각 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 생성 일시 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_devices_status` | `status IN ('online', 'offline', 'error')` | 디바이스는 세 가지 상태만 허용 |
| `chk_devices_api_key_pair` | `(api_key_hash IS NULL AND api_key_issued_at IS NULL) OR (api_key_hash IS NOT NULL AND api_key_issued_at IS NOT NULL)` | API 키 해시와 발급시각은 함께 존재하거나 함께 비어 있어야 함 |

#### UNIQUE 제약조건

| 제약조건명 | 컬럼 | 비즈니스 규칙 |
|-----------|------|-------------|
| `uq_devices_store_id_id` | `(store_id, id)` | `fitting_sessions(store_id, device_id)` 복합 FK 참조를 위한 고유성 보장 |

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `store_id` | `stores(id)` | `CASCADE` | `CASCADE` | 매장 삭제 시 해당 디바이스도 함께 삭제 |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_devices` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `uq_devices_device_code` | `device_code` | UNIQUE (자동) | 코드로 디바이스 식별 |
| `uq_devices_store_id_id` | `(store_id, id)` | UNIQUE (자동) | 세션 복합 FK 참조 키 |
| `idx_devices_store_id` | `store_id` | B-Tree | 매장별 디바이스 목록 조회 |
| `idx_devices_status` | `status` | B-Tree | 상태별 필터링 (온라인 디바이스 모니터링) |
| `idx_devices_last_heartbeat` | `last_heartbeat` | B-Tree | 하트비트 기반 오프라인 디바이스 탐지 |

#### 비즈니스 규칙

- 파이프라인이 주기적으로 하트비트를 전송하며, `last_heartbeat`가 갱신된다
- `last_heartbeat`가 현재 시각 기준 60초 이상 이전이면 `status`를 `offline`으로 전환 (워커 처리)
- `error` 상태는 파이프라인에서 복구 불가능한 오류 발생 시 설정
- 원문 API 키는 DB에 저장하지 않고 `api_key_hash`(bcrypt)만 저장한다
- API 키는 `afk_{device_id}_{random}` 형식으로 발급하여, `device_id` 기반 단건 조회 후 bcrypt 검증한다

---

### 4.3 users (관리자 계정)

**목적**: 관리 대시보드에 접근하는 관리자 계정을 관리한다. 역할 기반 접근 제어(RBAC)를 통해 `admin`(전체 관리), `store_manager`(소속 매장 관리), `viewer`(조회 전용)로 권한을 분리한다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 사용자 고유 식별자 |
| `email` | `VARCHAR(255)` | `UNIQUE`, `NOT NULL`, `CHECK` | - | 로그인 이메일 |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | - | bcrypt 해시된 비밀번호 |
| `full_name` | `VARCHAR(100)` | `NOT NULL` | - | 사용자 이름 |
| `role` | `VARCHAR(16)` | `NOT NULL`, `CHECK` | - | 역할 (admin/store_manager/viewer) |
| `store_id` | `UUID` | `FK → stores(id)` | `NULL` | 소속 매장 ID (store_manager만 해당) |
| `is_active` | `BOOLEAN` | `NOT NULL` | `true` | 계정 활성 여부 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 생성 일시 |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 최종 수정 일시 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_users_email_format` | `email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'` | 유효한 이메일 형식만 허용 |
| `chk_users_email_lowercase` | `email = lower(email)` | 이메일 소문자 정규화 강제 (대소문자 중복 계정 방지) |
| `chk_users_role` | `role IN ('admin', 'store_manager', 'viewer')` | 정의된 역할만 허용 |
| `chk_users_role_store_scope` | `(role <> 'store_manager' OR store_id IS NOT NULL) AND (role <> 'admin' OR store_id IS NULL)` | 역할-매장 매핑 규칙(DB 강제): `store_manager`는 매장 필수, `admin`은 매장 비허용 |

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `store_id` | `stores(id)` | `SET NULL` | `CASCADE` | 매장 삭제 시 사용자의 매장 연결만 해제 (계정은 유지) |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_users` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `uq_users_email` | `email` | UNIQUE (자동) | 이메일 기반 로그인 조회 |
| `idx_users_store_id` | `store_id` | B-Tree | 매장별 관리자 목록 조회 |
| `idx_users_role` | `role` | B-Tree | 역할별 사용자 필터링 |

#### 비즈니스 규칙

- `admin` 역할: `store_id`가 `NULL` (전체 매장 접근)
- `store_manager` 역할은 반드시 `store_id` 지정 (DB CHECK 강제)
- `viewer` 역할: `store_id`가 `NULL`이면 전체 조회, 지정되면 해당 매장만 조회
- `is_active = false`인 계정은 로그인 불가 (애플리케이션 레벨 검증)
- 비밀번호는 반드시 `passlib[bcrypt]`으로 해시 후 저장, 평문 저장 절대 금지

---

### 4.4 garments (의류)

**목적**: 가상 피팅 대상이 되는 의류의 메타데이터를 관리한다. 3D 메쉬, 텍스처, 썸네일 등 에셋 파일의 URI를 참조하며, SKU 코드로 실제 상품과 매핑된다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 의류 고유 식별자 |
| `brand` | `VARCHAR(64)` | `NOT NULL` | - | 브랜드명 (예: "UNIQLO") |
| `category` | `VARCHAR(32)` | `NOT NULL`, `CHECK` | - | 카테고리 |
| `sku_code` | `VARCHAR(64)` | `UNIQUE`, `NOT NULL` | - | SKU 코드 |
| `name` | `VARCHAR(200)` | `NOT NULL` | - | 의류명 (예: "에어리즘 크루넥 반팔 티셔츠") |
| `description` | `TEXT` | - | `NULL` | 의류 설명 |
| `texture_uri` | `TEXT` | - | `NULL` | 텍스처 이미지 파일 URI |
| `mesh_uri` | `TEXT` | - | `NULL` | 3D 메쉬 파일 URI (.obj/.glb) |
| `thumbnail_uri` | `TEXT` | - | `NULL` | 썸네일 이미지 URI |
| `status` | `VARCHAR(16)` | `NOT NULL`, `CHECK` | `'draft'` | 상태 |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 생성 일시 |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 최종 수정 일시 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_garments_category` | `category IN ('tshirt', 'shirt', 'jacket', 'pants')` | 상반신 3종 + 하반신 1종 지원 (API/DTO 명세와 일치) |
| `chk_garments_status` | `status IN ('draft', 'active', 'inactive')` | 의류 상태 흐름: draft → active ↔ inactive |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_garments` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `uq_garments_sku_code` | `sku_code` | UNIQUE (자동) | SKU 코드로 의류 식별 |
| `idx_garments_category` | `category` | B-Tree | 카테고리별 의류 목록 조회 |
| `idx_garments_status` | `status` | B-Tree | 상태별 필터링 (active 의류만 피팅 대상) |
| `idx_garments_brand` | `brand` | B-Tree | 브랜드별 의류 목록 조회 |

#### 비즈니스 규칙

- `draft` 상태의 의류는 피팅 세션에서 사용 불가, `active`만 피팅 가능
- `mesh_uri`와 `texture_uri`가 모두 설정되어야 `active`로 전환 가능 (애플리케이션 레벨 검증)
- `category`는 현재 `tshirt`, `shirt`, `jacket`, `pants` 4종을 지원하며, 추가 카테고리는 마이그레이션으로 CHECK 확장

---

### 4.5 garment_sizes (의류 사이즈별 치수)

**목적**: 의류 한 벌에 대해 사이즈 라벨(XS~XXL)별 실제 치수를 기록한다. Fit Engine이 신체 측정값과 의류 치수를 비교하여 `ease_r = garment_measure_r - body_measure_r` 공식으로 핏 클래스를 산출하는 데 사용된다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 사이즈 항목 고유 식별자 |
| `garment_id` | `UUID` | `NOT NULL`, `FK → garments(id)` | - | 소속 의류 ID |
| `size_label` | `VARCHAR(8)` | `NOT NULL`, `CHECK` | - | 사이즈 라벨 |
| `chest_cm` | `NUMERIC(5,2)` | `NOT NULL`, `CHECK > 0` | - | 가슴 둘레 (cm) |
| `shoulder_cm` | `NUMERIC(5,2)` | `NOT NULL`, `CHECK > 0` | - | 어깨 너비 (cm) |
| `waist_cm` | `NUMERIC(5,2)` | `NOT NULL`, `CHECK > 0` | - | 허리 둘레 (cm) |
| `sleeve_cm` | `NUMERIC(5,2)` | `NOT NULL`, `CHECK > 0` | - | 소매 길이 (cm) |
| `length_cm` | `NUMERIC(5,2)` | `NOT NULL`, `CHECK > 0` | - | 총 길이 (cm) |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_garment_sizes_size_label` | `size_label IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')` | 표준 사이즈 라벨만 허용 |
| `chk_garment_sizes_chest_cm` | `chest_cm > 0` | 양수 치수만 허용 |
| `chk_garment_sizes_shoulder_cm` | `shoulder_cm > 0` | 양수 치수만 허용 |
| `chk_garment_sizes_waist_cm` | `waist_cm > 0` | 양수 치수만 허용 |
| `chk_garment_sizes_sleeve_cm` | `sleeve_cm > 0` | 양수 치수만 허용 |
| `chk_garment_sizes_length_cm` | `length_cm > 0` | 양수 치수만 허용 |

#### UNIQUE 제약조건

| 제약조건명 | 컬럼 | 비즈니스 규칙 |
|-----------|------|-------------|
| `uq_garment_sizes_garment_size` | `(garment_id, size_label)` | 동일 의류에 동일 사이즈 라벨 중복 등록 방지 |

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `garment_id` | `garments(id)` | `CASCADE` | `CASCADE` | 의류 삭제 시 관련 사이즈 정보도 함께 삭제 |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_garment_sizes` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `uq_garment_sizes_garment_size` | `(garment_id, size_label)` | UNIQUE (자동) | 복합 유니크 검색 |
| `idx_garment_sizes_garment_id` | `garment_id` | B-Tree | 의류별 전체 사이즈 조회 |

#### 비즈니스 규칙

- 하나의 의류는 최소 1개, 최대 6개(XS~XXL)의 사이즈를 가진다
- `active` 상태의 의류는 최소 S/M/L 3개 사이즈가 등록되어야 한다 (애플리케이션 레벨 검증)
- 치수 값은 의류의 실제 완성 치수(finished measurement)이며, 신체 치수가 아니다

---

### 4.6 garment_materials (의류 재질 속성)

**목적**: 의류 1벌당 1개의 재질 물성 파라미터를 저장한다. NVIDIA Warp XPBD 물리 시뮬레이션 엔진에 직접 전달되어, 재질별 거동 차이(신축, 드레이프, 주름)를 실시간으로 시뮬레이션하는 데 사용된다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 재질 속성 고유 식별자 |
| `garment_id` | `UUID` | `UNIQUE`, `NOT NULL`, `FK → garments(id)` | - | 의류 ID (1:1 관계) |
| `material_group` | `VARCHAR(32)` | `NOT NULL`, `CHECK` | - | 재질 그룹 분류 |
| `stretch_warp` | `NUMERIC(6,4)` | `CHECK` | `NULL` | 경사(날실) 방향 신축률 (0~1, 예: 0.05 = 5%) |
| `stretch_weft` | `NUMERIC(6,4)` | `CHECK` | `NULL` | 위사(씨실) 방향 신축률 (0~1) |
| `bending_stiffness` | `NUMERIC(8,5)` | `CHECK` | `NULL` | 굽힘 강성 (N*m, 높을수록 뻣뻣함) |
| `shear_coeff` | `NUMERIC(8,5)` | `CHECK` | `NULL` | 전단 계수 (N/m, 사선 방향 저항) |
| `areal_density` | `NUMERIC(8,3)` | `CHECK` | `NULL` | 면적 밀도 (g/m2, 무게감) |
| `quality_grade` | `CHAR(1)` | `NOT NULL`, `CHECK` | `'C'` | 물성 데이터 품질 등급 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_garment_materials_group` | `material_group IN ('knit', 'cotton_woven', 'stretch_blend', 'default')` | 사전 정의된 재질 그룹만 허용 |
| `chk_garment_materials_stretch_warp` | `stretch_warp >= 0 AND stretch_warp <= 1` | 신축률은 0~1 범위 |
| `chk_garment_materials_stretch_weft` | `stretch_weft >= 0 AND stretch_weft <= 1` | 신축률은 0~1 범위 |
| `chk_garment_materials_bending` | `bending_stiffness > 0` | 물리적으로 양수만 유효 |
| `chk_garment_materials_shear` | `shear_coeff > 0` | 물리적으로 양수만 유효 |
| `chk_garment_materials_density` | `areal_density > 0` | 물리적으로 양수만 유효 |
| `chk_garment_materials_grade` | `quality_grade IN ('A', 'B', 'C')` | A: 실측값, B: 유사 재질 추정, C: 그룹 기본값 |

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `garment_id` | `garments(id)` | `CASCADE` | `CASCADE` | 의류 삭제 시 재질 속성도 함께 삭제 |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_garment_materials` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `uq_garment_materials_garment_id` | `garment_id` | UNIQUE (자동) | 1:1 관계 강제 + 의류별 재질 조회 |
| `idx_garment_materials_group` | `material_group` | B-Tree | 재질 그룹별 통계/필터링 |

#### 비즈니스 규칙

- 의류당 반드시 1개의 재질 속성만 존재한다 (`garment_id` UNIQUE)
- `quality_grade` 의미:
  - `A`: 실제 재질 시험 결과 기반 (실측값)
  - `B`: 유사 재질의 추정값
  - `C`: 재질 그룹의 문헌 기본값 (MVP에서 대부분 해당)
- `default` 그룹은 재질 정보를 알 수 없을 때의 범용 파라미터를 의미
- 물성 파라미터가 `NULL`이면 `material_group`의 기본 프리셋 값을 사용 (애플리케이션 레벨)

---

### 4.7 fitting_sessions (피팅 세션)

**목적**: 고객이 미러 앞에서 피팅을 시작하여 종료할 때까지의 전체 세션을 기록한다. 세션 단위로 성능 지표(평균 FPS, p95 지연, 오류 횟수)를 집계하여 서비스 품질 모니터링에 활용한다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 세션 고유 식별자 |
| `store_id` | `UUID` | `NOT NULL`, `FK → stores(id)` | - | 매장 ID |
| `device_id` | `UUID` | `NOT NULL`, `복합 FK (store_id, device_id) → devices(store_id, id)` | - | 디바이스 ID |
| `started_at` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 세션 시작 시각 |
| `ended_at` | `TIMESTAMPTZ` | `CHECK` | `NULL` | 세션 종료 시각 (진행 중이면 NULL) |
| `avg_fps` | `NUMERIC(5,2)` | `CHECK > 0 (nullable)` | `NULL` | 세션 평균 FPS (종료 시 집계) |
| `p95_latency_ms` | `NUMERIC(7,2)` | `CHECK > 0 (nullable)` | `NULL` | p95 지연 시간 (ms, 종료 시 집계) |
| `error_count` | `INT` | `NOT NULL`, `CHECK >= 0` | `0` | 세션 중 발생한 오류 횟수 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_fitting_sessions_time_range` | `ended_at IS NULL OR ended_at > started_at` | 종료 시각은 반드시 시작 시각 이후여야 함 |
| `chk_fitting_sessions_avg_fps` | `avg_fps IS NULL OR avg_fps > 0` | 평균 FPS는 양수만 허용 |
| `chk_fitting_sessions_p95_latency` | `p95_latency_ms IS NULL OR p95_latency_ms > 0` | p95 지연은 양수만 허용 |
| `chk_fitting_sessions_error_count` | `error_count >= 0` | 오류 횟수는 음수 불가 |

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `store_id` | `stores(id)` | `RESTRICT` | `CASCADE` | 세션 데이터가 있는 매장은 삭제 방지 |
| `(store_id, device_id)` | `devices(store_id, id)` | `RESTRICT` | `CASCADE` | 세션의 매장-디바이스 불일치 조합 저장 방지 |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_fitting_sessions` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `idx_fitting_sessions_store_id` | `store_id` | B-Tree | 매장별 세션 조회 |
| `idx_fitting_sessions_device_id` | `device_id` | B-Tree | 디바이스별 세션 조회 |
| `idx_fitting_sessions_started_at` | `started_at` | B-Tree | 시간 범위 조회 (대시보드 일별/주별 통계) |
| `idx_fitting_sessions_store_started` | `(store_id, started_at)` | B-Tree 복합 | 매장 + 기간 복합 조건 쿼리 최적화 |
| `uq_fitting_sessions_device_active` | `device_id` | UNIQUE Partial (`WHERE ended_at IS NULL`) | 디바이스당 활성 세션 1개 강제 |

#### 비즈니스 규칙

- 세션은 파이프라인이 Redis Pub/Sub로 `session_start` 이벤트를 발행할 때 생성
- `ended_at`이 `NULL`이면 현재 진행 중인 세션
- 세션 종료 시 `avg_fps`, `p95_latency_ms`, `error_count`가 집계되어 갱신
- 하나의 디바이스에서 동시에 1개의 활성 세션만 존재해야 함 (DB Partial UNIQUE + 애플리케이션 이중 검증)

---

### 4.8 fitting_events (피팅 이벤트)

**목적**: 피팅 세션 중 프레임 단위(또는 의류/사이즈 변경 시점)의 핏 분석 결과를 기록한다. 신체 측정값 대비 의류 치수의 여유량(ease)을 산출하여 핏 클래스를 분류하고, 적합한 사이즈를 추천한다. 대시보드에서 세션 리플레이, 사이즈 분포 분석, 추천 정확도 통계에 활용된다.

#### 컬럼 명세

| 컬럼명 | 타입 | 제약조건 | 기본값 | 설명 |
|--------|------|---------|--------|------|
| `id` | `UUID` | `PRIMARY KEY` | `gen_random_uuid()` | 이벤트 고유 식별자 |
| `session_id` | `UUID` | `NOT NULL`, `FK → fitting_sessions(id)` | - | 소속 세션 ID |
| `garment_id` | `UUID` | `NOT NULL`, `FK → garments(id)` | - | 피팅 대상 의류 ID |
| `selected_size` | `VARCHAR(8)` | `NOT NULL`, `CHECK`, `복합 FK` | - | 사용자가 선택한 사이즈 |
| `fit_class` | `VARCHAR(16)` | `NOT NULL`, `CHECK` | - | 핏 클래스 결과 |
| `fit_scores` | `JSONB` | `NOT NULL` | - | 부위별 핏 점수 |
| `body_measurements` | `JSONB` | - | `NULL` | 신체 측정값 |
| `confidence` | `NUMERIC(4,3)` | `CHECK` | `NULL` | 추정 신뢰도 (0~1) |
| `recommendation` | `VARCHAR(8)` | `CHECK`, `복합 FK (nullable)` | `NULL` | 추천 사이즈 |
| `timestamp` | `TIMESTAMPTZ` | `NOT NULL` | `now()` | 이벤트 발생 시각 |

#### CHECK 제약조건

| 제약조건명 | 조건 | 비즈니스 규칙 |
|-----------|------|-------------|
| `chk_fitting_events_selected_size` | `selected_size IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')` | 선택 사이즈는 표준 라벨만 허용 |
| `chk_fitting_events_fit_class` | `fit_class IN ('tight', 'slim', 'regular', 'relaxed', 'oversized')` | 5단계 핏 클래스만 허용 |
| `chk_fitting_events_fit_scores_schema` | `fit_scores`가 object이고 `chest`,`shoulder`,`waist`,`sleeve` 키를 모두 포함하며 각 값이 0~1 범위 | 핏 점수 JSON 구조/범위를 DB 레벨에서 강제 |
| `chk_fitting_events_confidence` | `confidence >= 0 AND confidence <= 1` | 신뢰도는 0~1 범위 |
| `chk_fitting_events_recommendation` | `recommendation IS NULL OR recommendation IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')` | 추천 사이즈는 표준 라벨만 허용 |

#### JSONB 스키마 명세

**fit_scores** (필수):
```json
{
  "chest": 0.72,
  "shoulder": 0.85,
  "waist": 0.45,
  "sleeve": 0.60
}
```
- 각 부위의 핏 점수 (0~1, 0.5에 가까울수록 regular 핏. 0에 가까우면 tight, 1에 가까우면 oversized)
- 최소 `chest`, `shoulder`, `waist`, `sleeve` 4개 키 필수

**body_measurements** (선택):
```json
{
  "height_cm": 175.2,
  "chest_cm": 95.0,
  "shoulder_cm": 44.5,
  "waist_cm": 82.3,
  "hip_cm": 96.0,
  "sleeve_cm": 58.0,
  "inseam_cm": 78.5,
  "torso_cm": 45.0
}
```
- 피팅 시점의 추정 신체 치수 (cm)
- 기능명세 A3의 BodyMeasurements와 동일한 8개 필드: height, chest, shoulder, waist, hip, sleeve, inseam, torso

#### FK 동작

| FK 컬럼 | 참조 | ON DELETE | ON UPDATE | 근거 |
|---------|------|-----------|-----------|------|
| `session_id` | `fitting_sessions(id)` | `CASCADE` | `CASCADE` | 세션 삭제 시 이벤트도 함께 삭제 |
| `garment_id` | `garments(id)` | `RESTRICT` | `CASCADE` | 피팅 기록이 있는 의류는 삭제 방지 |
| `(garment_id, selected_size)` | `garment_sizes(garment_id, size_label)` | `RESTRICT` | `CASCADE` | 선택 사이즈가 실제 등록된 의류 사이즈와 일치하도록 강제 |
| `(garment_id, recommendation)` | `garment_sizes(garment_id, size_label)` | `RESTRICT` | `CASCADE` | 추천 사이즈도 등록된 사이즈 라벨만 허용 (NULL 허용) |

#### 인덱스

| 인덱스명 | 컬럼 | 유형 | 근거 |
|---------|------|------|------|
| `pk_fitting_events` | `id` | PRIMARY KEY (자동) | PK 접근 |
| `idx_fitting_events_session_id` | `session_id` | B-Tree | 세션별 이벤트 목록 조회 |
| `idx_fitting_events_garment_id` | `garment_id` | B-Tree | 의류별 피팅 통계 |
| `idx_fitting_events_timestamp` | `timestamp` | B-Tree | 시간 범위 쿼리 + 보존 정책 적용 |
| `idx_fitting_events_fit_class` | `fit_class` | B-Tree | 핏 클래스별 분포 통계 |
| `idx_fitting_events_session_timestamp` | `(session_id, timestamp)` | B-Tree 복합 | 세션 내 시계열 이벤트 조회 최적화 |
| `idx_fitting_events_garment_fit` | `(garment_id, fit_class)` | B-Tree 복합 | 의류별 핏 분포 통계 쿼리 최적화 |
| `idx_fitting_events_garment_selected_size` | `(garment_id, selected_size)` | B-Tree 복합 | 의류-사이즈별 조회/집계 및 FK 참조 비용 최적화 |
| `idx_fitting_events_fit_scores` | `fit_scores` | GIN | JSONB 필드 내 조건 검색 (부위별 점수 필터) |

#### 비즈니스 규칙

- 이벤트는 파이프라인에서 Redis Pub/Sub로 발행 → API 서버의 Redis 소비자가 배치 저장
- `fit_class` 산출 로직: Fit Engine이 `ease_r = garment_measure_r - body_measure_r`를 부위별로 계산하여 가중 평균으로 분류
- `recommendation`은 모든 사이즈에 대한 핏 스코어를 비교하여 최적 사이즈를 산출
- `selected_size`/`recommendation`은 DB 복합 FK로 실제 등록된 사이즈 라벨만 허용된다
- `confidence`가 낮은 이벤트(< 0.5)는 대시보드에서 경고 표시
- 대량 데이터 적재를 위해 배치 INSERT 사용 (단건 INSERT 지양)

---

## 5. 관계 상세

### 5.1 관계 매트릭스

| 부모 엔티티 | 자식 엔티티 | 카디널리티 | FK 컬럼 | ON DELETE | ON UPDATE | 비즈니스 규칙 |
|------------|-----------|:---------:|---------|:---------:|:---------:|-------------|
| `stores` | `devices` | 1:N | `devices.store_id` | `CASCADE` | `CASCADE` | 매장 삭제 시 소속 디바이스 일괄 삭제 |
| `stores` | `users` | 1:N | `users.store_id` | `SET NULL` | `CASCADE` | 매장 삭제 시 사용자 매장 연결 해제 (계정 유지) |
| `stores` | `fitting_sessions` | 1:N | `fitting_sessions.store_id` | `RESTRICT` | `CASCADE` | 세션 이력이 있는 매장은 삭제 불가 |
| `devices` | `fitting_sessions` | 1:N | `fitting_sessions.(store_id, device_id)` | `RESTRICT` | `CASCADE` | 세션의 매장-디바이스 조합 일치 강제 |
| `garments` | `garment_sizes` | 1:N | `garment_sizes.garment_id` | `CASCADE` | `CASCADE` | 의류 삭제 시 사이즈 정보 일괄 삭제 |
| `garments` | `garment_materials` | 1:1 | `garment_materials.garment_id` | `CASCADE` | `CASCADE` | 의류 삭제 시 재질 속성 삭제 |
| `garments` | `fitting_events` | 1:N | `fitting_events.garment_id` | `RESTRICT` | `CASCADE` | 피팅 기록이 있는 의류는 삭제 불가 |
| `garment_sizes` | `fitting_events` | 1:N | `fitting_events.(garment_id, selected_size)` | `RESTRICT` | `CASCADE` | 선택 사이즈 무결성 보장 |
| `garment_sizes` | `fitting_events` | 1:N (nullable) | `fitting_events.(garment_id, recommendation)` | `RESTRICT` | `CASCADE` | 추천 사이즈 무결성 보장 |
| `fitting_sessions` | `fitting_events` | 1:N | `fitting_events.session_id` | `CASCADE` | `CASCADE` | 세션 삭제 시 이벤트 일괄 삭제 |

### 5.2 참조 무결성 정책 설계 근거

**CASCADE (연쇄 삭제)**:
- `stores → devices`: 매장 폐점 시 해당 매장의 디바이스 레코드는 더 이상 의미 없음
- `garments → garment_sizes`: 의류 삭제 시 사이즈 정보는 의류 종속 데이터
- `garments → garment_materials`: 의류 삭제 시 재질 속성은 의류 종속 데이터
- `fitting_sessions → fitting_events`: 세션 삭제 시 하위 이벤트도 함께 정리

**RESTRICT (삭제 방지)**:
- `stores → fitting_sessions`: 세션 데이터는 분석/통계에 사용되므로, 매장 삭제 전 세션 이전/아카이빙 필요
- `devices → fitting_sessions`: 동일 이유 (복합 FK로 매장-디바이스 일관성 동시 보장)
- `garments → fitting_events`: 피팅 기록이 있는 의류는 삭제 대신 `inactive` 상태로 전환
- `garment_sizes → fitting_events`: 이벤트 이력이 있는 사이즈 라벨 삭제 방지

**SET NULL (참조 해제)**:
- `stores → users`: 매장이 삭제되어도 관리자 계정은 유지 (다른 매장에 재배정 가능)

---

## 6. 인덱스 전략

### 6.1 쿼리 패턴별 인덱스 설계

#### 대시보드 조회 쿼리

| 쿼리 패턴 | 사용 인덱스 | 설명 |
|-----------|-----------|------|
| 매장별 디바이스 목록 | `idx_devices_store_id` | 매장 상세 페이지에서 디바이스 목록 로드 |
| 온라인 디바이스 필터 | `idx_devices_status` | 모니터링 대시보드 실시간 상태 표시 |
| 오프라인 디바이스 탐지 | `idx_devices_last_heartbeat` | 하트비트 타임아웃 디바이스 경고 |
| 매장별 일간 세션 수 | `idx_fitting_sessions_store_started` | 매장 + 기간 복합 필터 |
| 의류별 핏 분포 | `idx_fitting_events_garment_fit` | 의류 상세 페이지 핏 통계 차트 |
| 브랜드별 의류 목록 | `idx_garments_brand` | 의류 관리 페이지 필터 |

#### 파이프라인 이벤트 적재 쿼리

| 쿼리 패턴 | 사용 인덱스 | 설명 |
|-----------|-----------|------|
| 배치 INSERT fitting_events | - | 인덱스는 INSERT 비용 증가 → 대량 적재 시 COPY 명령 활용 고려 |
| 세션 내 이벤트 시계열 조회 | `idx_fitting_events_session_timestamp` | 세션 리플레이 기능 |
| 디바이스 활성 세션 존재 확인 | `uq_fitting_sessions_device_active` | 세션 시작 시 중복 활성 세션 차단 |

#### 분석/집계 쿼리

| 쿼리 패턴 | 사용 인덱스 | 설명 |
|-----------|-----------|------|
| 기간별 전체 세션 통계 | `idx_fitting_sessions_started_at` | 일별/주별/월별 집계 |
| JSONB 내부 점수 필터 | `idx_fitting_events_fit_scores` (GIN) | 특정 부위 점수 기준 필터 (예: chest > 0.8) |
| 보존 정책 만료 데이터 삭제 | `idx_fitting_events_timestamp` | 90일 이전 이벤트 배치 삭제 |

### 6.2 인덱스 유지보수 정책

| 항목 | 정책 |
|------|------|
| **VACUUM** | `fitting_events`에 대해 `autovacuum_vacuum_scale_factor = 0.05` (기본 0.2 대비 공격적) |
| **ANALYZE** | 대량 데이터 적재 후 수동 `ANALYZE` 실행으로 통계 갱신 |
| **인덱스 팽창 모니터링** | `pg_stat_user_indexes.idx_scan` 0인 인덱스 주기적 점검 |
| **REINDEX** | `fitting_events` 테이블 인덱스 월 1회 REINDEX (보존 정책 삭제 후) |

---

## 7. 데이터 보존 정책

### 7.1 보존 기간

| 데이터 유형 | 보존 기간 | 삭제 방식 | 근거 |
|-----------|----------|----------|------|
| `fitting_events` | **90일** | 배치 DELETE + VACUUM | 대량 프레임 단위 데이터, 상세 데이터는 단기 분석에만 필요 |
| `fitting_sessions` | **1년** | 배치 DELETE + VACUUM | 세션 통계는 중기 트렌드 분석에 필요 |
| `stores`, `devices`, `users` | **영구** | 수동 관리 | 마스터 데이터 |
| `garments`, `garment_sizes`, `garment_materials` | **영구** | 비활성화(`inactive`) 전환 | 마스터 데이터, 삭제 대신 비활성화 |
| 집계 데이터 (향후 구현) | **영구** | - | 일별/주별/월별 요약 통계 |

### 7.2 데이터 보존 실행 계획

```sql
-- 90일 이전 fitting_events 삭제 (일별 배치, 1000건씩 분할 삭제)
-- 한 번에 대량 삭제하면 테이블 락 + WAL 폭증 위험
DELETE FROM fitting_events
WHERE id IN (
    SELECT id FROM fitting_events
    WHERE timestamp < now() - INTERVAL '90 days'
    LIMIT 1000
);

-- 1년 이전 fitting_sessions 삭제 (세션 하위 이벤트는 이미 90일에 삭제됨)
DELETE FROM fitting_sessions
WHERE id IN (
    SELECT id FROM fitting_sessions
    WHERE started_at < now() - INTERVAL '1 year'
    AND ended_at IS NOT NULL
    LIMIT 500
);
```

### 7.3 향후 파티셔닝 전략 (Production v1)

`fitting_events` 테이블은 Production 단계에서 월별 레인지 파티셔닝 도입을 검토한다.

```sql
-- 향후 파티셔닝 예시 (참고용)
CREATE TABLE fitting_events (
    ...
) PARTITION BY RANGE (timestamp);

CREATE TABLE fitting_events_2026_03 PARTITION OF fitting_events
    FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
```

- Phase A에서는 단일 테이블로 운영 (일일 수천~수만 건 수준)
- Production v1에서 일일 수십만 건 이상 시 파티셔닝 적용

---

## 8. 시드 데이터

### 8.1 stores (매장)

```sql
INSERT INTO stores (id, name, location, status) VALUES
    ('a0000000-0000-0000-0000-000000000001', '강남 플래그십', '서울시 강남구 테헤란로 123', 'active'),
    ('a0000000-0000-0000-0000-000000000002', '판교 테크노밸리점', '경기도 성남시 분당구 판교역로 235', 'active');
```

### 8.2 devices (디바이스)

```sql
INSERT INTO devices (id, store_id, device_code, gpu_model, status) VALUES
    ('b0000000-0000-0000-0000-000000000001', 'a0000000-0000-0000-0000-000000000001',
     'MR-GN-001', 'NVIDIA GeForce GTX 1660 Ti', 'online'),
    ('b0000000-0000-0000-0000-000000000002', 'a0000000-0000-0000-0000-000000000001',
     'MR-GN-002', 'NVIDIA GeForce GTX 1660 Ti', 'offline'),
    ('b0000000-0000-0000-0000-000000000003', 'a0000000-0000-0000-0000-000000000002',
     'MR-PG-001', 'NVIDIA GeForce RTX 3060', 'online');

-- API 키는 디바이스 등록 API에서 발급되며, 원문은 반환 후 폐기된다.
-- DB에는 bcrypt 해시(`api_key_hash`)와 발급 시각(`api_key_issued_at`)만 저장한다.
```

### 8.3 users (관리자 계정)

```sql
-- 비밀번호: "admin1234!" (bcrypt 해시)
INSERT INTO users (id, email, password_hash, full_name, role, store_id) VALUES
    ('c0000000-0000-0000-0000-000000000001',
     'admin@autofit.kr',
     '$2b$12$LJ3m4ks5G8H7fKqR1vN2xOYz9wBcE6dA3pI0uT8nL5mQ4rS7gV1hW',
     '시스템 관리자', 'admin', NULL),
    ('c0000000-0000-0000-0000-000000000002',
     'manager.gangnam@autofit.kr',
     '$2b$12$LJ3m4ks5G8H7fKqR1vN2xOYz9wBcE6dA3pI0uT8nL5mQ4rS7gV1hW',
     '김강남', 'store_manager', 'a0000000-0000-0000-0000-000000000001'),
    ('c0000000-0000-0000-0000-000000000003',
     'viewer@autofit.kr',
     '$2b$12$LJ3m4ks5G8H7fKqR1vN2xOYz9wBcE6dA3pI0uT8nL5mQ4rS7gV1hW',
     '김열람', 'viewer', NULL);
```

### 8.4 garments (의류 - MVP 3벌)

```sql
INSERT INTO garments (id, brand, category, sku_code, name, description, texture_uri, mesh_uri, thumbnail_uri, status) VALUES
    ('d0000000-0000-0000-0000-000000000001',
     'AutoFit Demo', 'tshirt', 'AF-TS-001',
     '베이직 크루넥 반팔 티셔츠',
     '코튼 100% 라운드넥 반팔 티셔츠. 피팅 데모용 기본 아이템.',
     'data/textures/tshirt_basic.png',
     'data/garment_meshes/tshirt_basic.obj',
     'data/textures/tshirt_basic_thumb.png',
     'active'),
    ('d0000000-0000-0000-0000-000000000002',
     'AutoFit Demo', 'shirt', 'AF-SH-001',
     '옥스포드 버튼다운 셔츠',
     '코튼 우븐 옥스포드 셔츠. 드레이프와 주름 시뮬레이션 테스트용.',
     'data/textures/shirt_oxford.png',
     'data/garment_meshes/shirt_oxford.obj',
     'data/textures/shirt_oxford_thumb.png',
     'active'),
    ('d0000000-0000-0000-0000-000000000003',
     'AutoFit Demo', 'jacket', 'AF-JK-001',
     '스트레치 블레이저',
     '스트레치 블렌드 소재 블레이저. 신축성 시뮬레이션 테스트용.',
     'data/textures/jacket_blazer.png',
     'data/garment_meshes/jacket_blazer.obj',
     'data/textures/jacket_blazer_thumb.png',
     'active');
```

### 8.5 garment_sizes (사이즈별 치수)

```sql
-- 티셔츠 (AF-TS-001) 사이즈 치수
INSERT INTO garment_sizes (id, garment_id, size_label, chest_cm, shoulder_cm, waist_cm, sleeve_cm, length_cm) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000001', 'S',  96.00, 42.00, 90.00, 19.00, 66.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000001', 'M', 102.00, 44.50, 96.00, 20.00, 68.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000001', 'L', 108.00, 47.00, 102.00, 21.00, 70.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000001', 'XL', 114.00, 49.50, 108.00, 22.00, 72.00);

-- 셔츠 (AF-SH-001) 사이즈 치수
INSERT INTO garment_sizes (id, garment_id, size_label, chest_cm, shoulder_cm, waist_cm, sleeve_cm, length_cm) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000002', 'S',  98.00, 43.00, 92.00, 58.00, 72.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000002', 'M', 104.00, 45.50, 98.00, 60.00, 74.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000002', 'L', 110.00, 48.00, 104.00, 62.00, 76.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000002', 'XL', 116.00, 50.50, 110.00, 64.00, 78.00);

-- 블레이저 (AF-JK-001) 사이즈 치수
INSERT INTO garment_sizes (id, garment_id, size_label, chest_cm, shoulder_cm, waist_cm, sleeve_cm, length_cm) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000003', 'S', 100.00, 44.00, 94.00, 60.00, 68.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000003', 'M', 106.00, 46.50, 100.00, 62.00, 70.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000003', 'L', 112.00, 49.00, 106.00, 64.00, 72.00),
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000003', 'XL', 118.00, 51.50, 112.00, 66.00, 74.00);
```

### 8.6 garment_materials (재질 속성)

```sql
-- 티셔츠: knit (니트 - 높은 신축성, 낮은 강성)
INSERT INTO garment_materials (id, garment_id, material_group, stretch_warp, stretch_weft, bending_stiffness, shear_coeff, areal_density, quality_grade) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000001',
     'knit', 0.1500, 0.2000, 0.00300, 0.00200, 180.000, 'C');

-- 셔츠: cotton_woven (면 직물 - 낮은 신축성, 높은 강성)
INSERT INTO garment_materials (id, garment_id, material_group, stretch_warp, stretch_weft, bending_stiffness, shear_coeff, areal_density, quality_grade) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000002',
     'cotton_woven', 0.0200, 0.0300, 0.01500, 0.01000, 220.000, 'C');

-- 블레이저: stretch_blend (스트레치 혼방 - 중간 신축성, 중간 강성)
INSERT INTO garment_materials (id, garment_id, material_group, stretch_warp, stretch_weft, bending_stiffness, shear_coeff, areal_density, quality_grade) VALUES
    (gen_random_uuid(), 'd0000000-0000-0000-0000-000000000003',
     'stretch_blend', 0.0800, 0.1200, 0.00800, 0.00600, 280.000, 'C');
```

### 8.7 시드 데이터 로드 명령

```bash
# Makefile의 seed 타겟으로 실행
make seed

# 또는 직접 실행
cd backend && uv run python -m app.seed
```

---

## 9. 마이그레이션 전략

### 9.1 Alembic 설정

```
backend/
├── alembic.ini            # Alembic 설정 파일
└── alembic/
    ├── env.py             # 마이그레이션 환경 설정 (async engine 지원)
    ├── script.py.mako     # 마이그레이션 스크립트 템플릿
    └── versions/          # 마이그레이션 버전 파일
        ├── 001_initial_schema.py
        └── ...
```

### 9.2 마이그레이션 규칙

| 규칙 | 설명 |
|------|------|
| **버전 넘버링** | 숫자 접두사 사용 (예: `001_initial_schema`, `002_add_garment_status`) |
| **메시지 형식** | 한국어로 변경 내용 기술 (예: `"의류 테이블 상태 컬럼 추가"`) |
| **업그레이드/다운그레이드** | 모든 마이그레이션에 `upgrade()`와 `downgrade()` 모두 구현 |
| **데이터 마이그레이션** | 스키마 변경과 데이터 변경을 별도 마이그레이션으로 분리 |
| **테스트** | `dev` 환경에서 `upgrade head` + `downgrade base` + `upgrade head` 왕복 테스트 필수 |
| **리뷰** | 마이그레이션 파일은 PR에서 반드시 DBA 또는 백엔드 리드가 리뷰 |

### 9.3 초기 마이그레이션 실행 순서

```bash
# 1. PostgreSQL + Redis 기동
make dev-up

# 2. 마이그레이션 파일 자동 생성 (ORM 모델 기반)
cd backend && uv run alembic revision --autogenerate -m "초기 스키마 생성"

# 3. 마이그레이션 적용
uv run alembic upgrade head

# 4. 시드 데이터 로드
make seed

# 5. 마이그레이션 상태 확인
uv run alembic current
uv run alembic history
```

### 9.4 마이그레이션 주의사항

- **NOT NULL 컬럼 추가 시**: 기본값 지정 필수 또는 기존 데이터에 대한 UPDATE 마이그레이션 선행
- **인덱스 추가 시**: `CONCURRENTLY` 옵션 사용 (운영 중 락 방지)
- **컬럼 삭제 시**: 먼저 애플리케이션에서 해당 컬럼 사용을 제거 → 배포 → 이후 마이그레이션에서 컬럼 삭제
- **CHECK 제약조건 변경 시**: DROP → ADD 순서 (ALTER 불가)

---

## 10. DDL 스크립트

### 10.1 전체 CREATE TABLE 문 (PostgreSQL 16)

```sql
-- ============================================================
-- AutoFit 데이터베이스 DDL 스크립트
-- 대상 DBMS: PostgreSQL 16
-- 생성일: 2026-02-22
-- 참고: Alembic 마이그레이션으로 관리되므로, 이 스크립트는 참조용이다.
--       실제 스키마 적용은 반드시 Alembic을 통해 수행한다.
-- ============================================================

-- 확장 모듈 활성화
CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- gen_random_uuid() 지원

-- ============================================================
-- 1. stores (매장)
-- ============================================================
CREATE TABLE stores (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(100) NOT NULL,
    location    VARCHAR(200),
    status      VARCHAR(16) NOT NULL DEFAULT 'active'
                    CONSTRAINT chk_stores_status
                    CHECK (status IN ('active', 'inactive', 'maintenance')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 인덱스
CREATE INDEX idx_stores_status ON stores (status);

-- 코멘트
COMMENT ON TABLE stores IS '서비스가 배포된 리테일 매장 정보';
COMMENT ON COLUMN stores.id IS '매장 고유 식별자 (UUID)';
COMMENT ON COLUMN stores.name IS '매장명';
COMMENT ON COLUMN stores.location IS '매장 위치 (주소)';
COMMENT ON COLUMN stores.status IS '매장 상태: active(운영), inactive(비운영), maintenance(점검)';
COMMENT ON COLUMN stores.created_at IS '레코드 생성 일시 (UTC)';
COMMENT ON COLUMN stores.updated_at IS '레코드 최종 수정 일시 (UTC)';

-- ============================================================
-- 2. devices (디바이스 - 매장별 미러 하드웨어)
-- ============================================================
CREATE TABLE devices (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id        UUID        NOT NULL
                        REFERENCES stores (id)
                        ON DELETE CASCADE
                        ON UPDATE CASCADE,
    device_code     VARCHAR(32) UNIQUE NOT NULL,
    gpu_model       VARCHAR(64),
    status          VARCHAR(16) NOT NULL DEFAULT 'offline'
                        CONSTRAINT chk_devices_status
                        CHECK (status IN ('online', 'offline', 'error')),
    api_key_hash    VARCHAR(255),
    api_key_issued_at TIMESTAMPTZ,
    CONSTRAINT chk_devices_api_key_pair
        CHECK (
            (api_key_hash IS NULL AND api_key_issued_at IS NULL)
            OR (api_key_hash IS NOT NULL AND api_key_issued_at IS NOT NULL)
        ),
    CONSTRAINT uq_devices_store_id_id UNIQUE (store_id, id),
    last_heartbeat  TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 인덱스
CREATE INDEX idx_devices_store_id        ON devices (store_id);
CREATE INDEX idx_devices_status          ON devices (status);
CREATE INDEX idx_devices_last_heartbeat  ON devices (last_heartbeat);

-- 코멘트
COMMENT ON TABLE devices IS '매장에 설치된 미러 디바이스 (스마트 미러 하드웨어)';
COMMENT ON COLUMN devices.id IS '디바이스 고유 식별자 (UUID)';
COMMENT ON COLUMN devices.store_id IS '소속 매장 ID (FK → stores)';
COMMENT ON COLUMN devices.device_code IS '디바이스 고유 코드 (예: MR-GN-001)';
COMMENT ON COLUMN devices.gpu_model IS 'GPU 모델명 (예: NVIDIA GeForce GTX 1660 Ti)';
COMMENT ON COLUMN devices.status IS '디바이스 상태: online(가동), offline(중단), error(오류)';
COMMENT ON COLUMN devices.api_key_hash IS '디바이스 API 키 bcrypt 해시 (원문 비저장)';
COMMENT ON COLUMN devices.api_key_issued_at IS '디바이스 API 키 발급/회전 시각';
COMMENT ON COLUMN devices.last_heartbeat IS '최근 하트비트 수신 시각';
COMMENT ON COLUMN devices.created_at IS '레코드 생성 일시 (UTC)';

-- ============================================================
-- 3. users (관리자 계정)
-- ============================================================
CREATE TABLE users (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) UNIQUE NOT NULL
                        CONSTRAINT chk_users_email_format
                        CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
                        CONSTRAINT chk_users_email_lowercase
                        CHECK (email = lower(email)),
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(100) NOT NULL,
    role            VARCHAR(16) NOT NULL
                        CONSTRAINT chk_users_role
                        CHECK (role IN ('admin', 'store_manager', 'viewer')),
    store_id        UUID
                        REFERENCES stores (id)
                        ON DELETE SET NULL
                        ON UPDATE CASCADE,
    is_active       BOOLEAN     NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_users_role_store_scope
        CHECK (
            (role <> 'store_manager' OR store_id IS NOT NULL)
            AND (role <> 'admin' OR store_id IS NULL)
        )
);

-- 인덱스
CREATE INDEX idx_users_store_id ON users (store_id);
CREATE INDEX idx_users_role     ON users (role);

-- 코멘트
COMMENT ON TABLE users IS '관리 대시보드 접근용 관리자 계정';
COMMENT ON COLUMN users.id IS '사용자 고유 식별자 (UUID)';
COMMENT ON COLUMN users.email IS '로그인 이메일 (UNIQUE)';
COMMENT ON COLUMN users.password_hash IS 'bcrypt 해시된 비밀번호';
COMMENT ON COLUMN users.full_name IS '사용자 이름';
COMMENT ON COLUMN users.role IS '역할: admin(전체관리), store_manager(매장관리), viewer(조회전용)';
COMMENT ON COLUMN users.store_id IS '소속 매장 ID (store_manager만 해당, nullable)';
COMMENT ON COLUMN users.is_active IS '계정 활성 여부';
COMMENT ON COLUMN users.created_at IS '레코드 생성 일시 (UTC)';
COMMENT ON COLUMN users.updated_at IS '레코드 최종 수정 일시 (UTC)';

-- ============================================================
-- 4. garments (의류)
-- ============================================================
CREATE TABLE garments (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    brand           VARCHAR(64) NOT NULL,
    category        VARCHAR(32) NOT NULL
                        CONSTRAINT chk_garments_category
                        CHECK (category IN ('tshirt', 'shirt', 'jacket', 'pants')),
    sku_code        VARCHAR(64) UNIQUE NOT NULL,
    name            VARCHAR(200) NOT NULL,
    description     TEXT,
    texture_uri     TEXT,
    mesh_uri        TEXT,
    thumbnail_uri   TEXT,
    status          VARCHAR(16) NOT NULL DEFAULT 'draft'
                        CONSTRAINT chk_garments_status
                        CHECK (status IN ('draft', 'active', 'inactive')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 인덱스
CREATE INDEX idx_garments_category ON garments (category);
CREATE INDEX idx_garments_status   ON garments (status);
CREATE INDEX idx_garments_brand    ON garments (brand);

-- 코멘트
COMMENT ON TABLE garments IS '가상 피팅 대상 의류 메타데이터';
COMMENT ON COLUMN garments.id IS '의류 고유 식별자 (UUID)';
COMMENT ON COLUMN garments.brand IS '브랜드명';
COMMENT ON COLUMN garments.category IS '카테고리: tshirt(티셔츠), shirt(셔츠), jacket(재킷), pants(바지)';
COMMENT ON COLUMN garments.sku_code IS 'SKU 코드 (UNIQUE)';
COMMENT ON COLUMN garments.name IS '의류명';
COMMENT ON COLUMN garments.description IS '의류 설명';
COMMENT ON COLUMN garments.texture_uri IS '텍스처 이미지 파일 URI';
COMMENT ON COLUMN garments.mesh_uri IS '3D 메쉬 파일 URI (.obj/.glb)';
COMMENT ON COLUMN garments.thumbnail_uri IS '썸네일 이미지 URI';
COMMENT ON COLUMN garments.status IS '상태: draft(초안), active(활성), inactive(비활성)';
COMMENT ON COLUMN garments.created_at IS '레코드 생성 일시 (UTC)';
COMMENT ON COLUMN garments.updated_at IS '레코드 최종 수정 일시 (UTC)';

-- ============================================================
-- 5. garment_sizes (의류 사이즈별 치수)
-- ============================================================
CREATE TABLE garment_sizes (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    garment_id      UUID        NOT NULL
                        REFERENCES garments (id)
                        ON DELETE CASCADE
                        ON UPDATE CASCADE,
    size_label      VARCHAR(8)  NOT NULL
                        CONSTRAINT chk_garment_sizes_size_label
                        CHECK (size_label IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')),
    chest_cm        NUMERIC(5,2) NOT NULL
                        CONSTRAINT chk_garment_sizes_chest_cm
                        CHECK (chest_cm > 0),
    shoulder_cm     NUMERIC(5,2) NOT NULL
                        CONSTRAINT chk_garment_sizes_shoulder_cm
                        CHECK (shoulder_cm > 0),
    waist_cm        NUMERIC(5,2) NOT NULL
                        CONSTRAINT chk_garment_sizes_waist_cm
                        CHECK (waist_cm > 0),
    sleeve_cm       NUMERIC(5,2) NOT NULL
                        CONSTRAINT chk_garment_sizes_sleeve_cm
                        CHECK (sleeve_cm > 0),
    length_cm       NUMERIC(5,2) NOT NULL
                        CONSTRAINT chk_garment_sizes_length_cm
                        CHECK (length_cm > 0),

    CONSTRAINT uq_garment_sizes_garment_size UNIQUE (garment_id, size_label)
);

-- 인덱스 (복합 UNIQUE가 커버하지만, garment_id 단독 조회를 위해 추가)
CREATE INDEX idx_garment_sizes_garment_id ON garment_sizes (garment_id);

-- 코멘트
COMMENT ON TABLE garment_sizes IS '의류별 사이즈 라벨(XS~XXL)에 대한 실제 완성 치수';
COMMENT ON COLUMN garment_sizes.id IS '사이즈 항목 고유 식별자 (UUID)';
COMMENT ON COLUMN garment_sizes.garment_id IS '소속 의류 ID (FK → garments)';
COMMENT ON COLUMN garment_sizes.size_label IS '사이즈 라벨: XS, S, M, L, XL, XXL';
COMMENT ON COLUMN garment_sizes.chest_cm IS '가슴 둘레 (cm)';
COMMENT ON COLUMN garment_sizes.shoulder_cm IS '어깨 너비 (cm)';
COMMENT ON COLUMN garment_sizes.waist_cm IS '허리 둘레 (cm)';
COMMENT ON COLUMN garment_sizes.sleeve_cm IS '소매 길이 (cm)';
COMMENT ON COLUMN garment_sizes.length_cm IS '총 길이 (cm)';

-- ============================================================
-- 6. garment_materials (의류 재질 속성)
-- ============================================================
CREATE TABLE garment_materials (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    garment_id          UUID        UNIQUE NOT NULL
                            REFERENCES garments (id)
                            ON DELETE CASCADE
                            ON UPDATE CASCADE,
    material_group      VARCHAR(32) NOT NULL
                            CONSTRAINT chk_garment_materials_group
                            CHECK (material_group IN ('knit', 'cotton_woven', 'stretch_blend', 'default')),
    stretch_warp        NUMERIC(6,4)
                            CONSTRAINT chk_garment_materials_stretch_warp
                            CHECK (stretch_warp >= 0 AND stretch_warp <= 1),
    stretch_weft        NUMERIC(6,4)
                            CONSTRAINT chk_garment_materials_stretch_weft
                            CHECK (stretch_weft >= 0 AND stretch_weft <= 1),
    bending_stiffness   NUMERIC(8,5)
                            CONSTRAINT chk_garment_materials_bending
                            CHECK (bending_stiffness > 0),
    shear_coeff         NUMERIC(8,5)
                            CONSTRAINT chk_garment_materials_shear
                            CHECK (shear_coeff > 0),
    areal_density       NUMERIC(8,3)
                            CONSTRAINT chk_garment_materials_density
                            CHECK (areal_density > 0),
    quality_grade       CHAR(1)     NOT NULL DEFAULT 'C'
                            CONSTRAINT chk_garment_materials_grade
                            CHECK (quality_grade IN ('A', 'B', 'C'))
);

-- 인덱스
CREATE INDEX idx_garment_materials_group ON garment_materials (material_group);

-- 코멘트
COMMENT ON TABLE garment_materials IS '의류별 재질 물성 파라미터 (Warp XPBD 시뮬레이션 입력)';
COMMENT ON COLUMN garment_materials.id IS '재질 속성 고유 식별자 (UUID)';
COMMENT ON COLUMN garment_materials.garment_id IS '의류 ID (UNIQUE, 1:1 관계, FK → garments)';
COMMENT ON COLUMN garment_materials.material_group IS '재질 그룹: knit(니트), cotton_woven(면직물), stretch_blend(스트레치혼방), default(기본)';
COMMENT ON COLUMN garment_materials.stretch_warp IS '경사 방향 신축률 (0~1)';
COMMENT ON COLUMN garment_materials.stretch_weft IS '위사 방향 신축률 (0~1)';
COMMENT ON COLUMN garment_materials.bending_stiffness IS '굽힘 강성 (N*m)';
COMMENT ON COLUMN garment_materials.shear_coeff IS '전단 계수 (N/m)';
COMMENT ON COLUMN garment_materials.areal_density IS '면적 밀도 (g/m2)';
COMMENT ON COLUMN garment_materials.quality_grade IS '물성 데이터 품질: A(실측), B(추정), C(그룹 기본값)';

-- ============================================================
-- 7. fitting_sessions (피팅 세션)
-- ============================================================
CREATE TABLE fitting_sessions (
    id              UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    store_id        UUID        NOT NULL
                        REFERENCES stores (id)
                        ON DELETE RESTRICT
                        ON UPDATE CASCADE,
    device_id       UUID        NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at        TIMESTAMPTZ
                        CONSTRAINT chk_fitting_sessions_time_range
                        CHECK (ended_at IS NULL OR ended_at > started_at),
    avg_fps         NUMERIC(5,2)
                        CONSTRAINT chk_fitting_sessions_avg_fps
                        CHECK (avg_fps IS NULL OR avg_fps > 0),
    p95_latency_ms  NUMERIC(7,2)
                        CONSTRAINT chk_fitting_sessions_p95_latency
                        CHECK (p95_latency_ms IS NULL OR p95_latency_ms > 0),
    error_count     INT         NOT NULL DEFAULT 0
                        CONSTRAINT chk_fitting_sessions_error_count
                        CHECK (error_count >= 0),
    CONSTRAINT fk_fitting_sessions_store_device
        FOREIGN KEY (store_id, device_id)
        REFERENCES devices (store_id, id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

-- 인덱스
CREATE INDEX idx_fitting_sessions_store_id        ON fitting_sessions (store_id);
CREATE INDEX idx_fitting_sessions_device_id       ON fitting_sessions (device_id);
CREATE INDEX idx_fitting_sessions_started_at      ON fitting_sessions (started_at);
CREATE INDEX idx_fitting_sessions_store_started   ON fitting_sessions (store_id, started_at);
CREATE UNIQUE INDEX uq_fitting_sessions_device_active
    ON fitting_sessions (device_id)
    WHERE ended_at IS NULL;

-- 코멘트
COMMENT ON TABLE fitting_sessions IS '고객 피팅 세션 (미러 앞에서 시작~종료)';
COMMENT ON COLUMN fitting_sessions.id IS '세션 고유 식별자 (UUID)';
COMMENT ON COLUMN fitting_sessions.store_id IS '매장 ID (FK → stores)';
COMMENT ON COLUMN fitting_sessions.device_id IS '디바이스 ID (복합 FK: (store_id, device_id) → devices(store_id, id))';
COMMENT ON COLUMN fitting_sessions.started_at IS '세션 시작 시각 (UTC)';
COMMENT ON COLUMN fitting_sessions.ended_at IS '세션 종료 시각 (NULL이면 진행 중)';
COMMENT ON COLUMN fitting_sessions.avg_fps IS '세션 평균 FPS (종료 시 집계)';
COMMENT ON COLUMN fitting_sessions.p95_latency_ms IS 'p95 지연 시간 밀리초 (종료 시 집계)';
COMMENT ON COLUMN fitting_sessions.error_count IS '세션 중 발생한 오류 횟수';

-- ============================================================
-- 8. fitting_events (피팅 이벤트 - 프레임 단위 핏 분석 결과)
-- ============================================================
CREATE TABLE fitting_events (
    id                  UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id          UUID        NOT NULL
                            REFERENCES fitting_sessions (id)
                            ON DELETE CASCADE
                            ON UPDATE CASCADE,
    garment_id          UUID        NOT NULL
                            REFERENCES garments (id)
                            ON DELETE RESTRICT
                            ON UPDATE CASCADE,
    selected_size       VARCHAR(8)  NOT NULL
                            CONSTRAINT chk_fitting_events_selected_size
                            CHECK (selected_size IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')),
    fit_class           VARCHAR(16) NOT NULL
                            CONSTRAINT chk_fitting_events_fit_class
                            CHECK (fit_class IN ('tight', 'slim', 'regular', 'relaxed', 'oversized')),
    fit_scores          JSONB       NOT NULL
                            CONSTRAINT chk_fitting_events_fit_scores_schema
                            CHECK (
                                jsonb_typeof(fit_scores) = 'object'
                                AND fit_scores ?& ARRAY['chest', 'shoulder', 'waist', 'sleeve']
                                AND fit_scores @? '$.chest ? (@ >= 0 && @ <= 1)'
                                AND fit_scores @? '$.shoulder ? (@ >= 0 && @ <= 1)'
                                AND fit_scores @? '$.waist ? (@ >= 0 && @ <= 1)'
                                AND fit_scores @? '$.sleeve ? (@ >= 0 && @ <= 1)'
                            ),
    body_measurements   JSONB,
    confidence          NUMERIC(4,3)
                            CONSTRAINT chk_fitting_events_confidence
                            CHECK (confidence >= 0 AND confidence <= 1),
    recommendation      VARCHAR(8)
                            CONSTRAINT chk_fitting_events_recommendation
                            CHECK (recommendation IS NULL OR recommendation IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')),
    timestamp           TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT fk_fitting_events_selected_size
        FOREIGN KEY (garment_id, selected_size)
        REFERENCES garment_sizes (garment_id, size_label)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,
    CONSTRAINT fk_fitting_events_recommendation
        FOREIGN KEY (garment_id, recommendation)
        REFERENCES garment_sizes (garment_id, size_label)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

-- 인덱스
CREATE INDEX idx_fitting_events_session_id          ON fitting_events (session_id);
CREATE INDEX idx_fitting_events_garment_id          ON fitting_events (garment_id);
CREATE INDEX idx_fitting_events_timestamp           ON fitting_events (timestamp);
CREATE INDEX idx_fitting_events_fit_class           ON fitting_events (fit_class);
CREATE INDEX idx_fitting_events_session_timestamp   ON fitting_events (session_id, timestamp);
CREATE INDEX idx_fitting_events_garment_fit         ON fitting_events (garment_id, fit_class);
CREATE INDEX idx_fitting_events_garment_selected_size ON fitting_events (garment_id, selected_size);
CREATE INDEX idx_fitting_events_fit_scores          ON fitting_events USING GIN (fit_scores);

-- 코멘트
COMMENT ON TABLE fitting_events IS '피팅 세션 중 프레임 단위 핏 분석 결과';
COMMENT ON COLUMN fitting_events.id IS '이벤트 고유 식별자 (UUID)';
COMMENT ON COLUMN fitting_events.session_id IS '소속 세션 ID (FK → fitting_sessions)';
COMMENT ON COLUMN fitting_events.garment_id IS '피팅 대상 의류 ID (FK → garments)';
COMMENT ON COLUMN fitting_events.selected_size IS '사용자가 선택한 사이즈';
COMMENT ON COLUMN fitting_events.fit_class IS '핏 클래스: tight, slim, regular, relaxed, oversized';
COMMENT ON COLUMN fitting_events.fit_scores IS '부위별 핏 점수 (JSONB: {"chest":0.72, "shoulder":0.85, ...})';
COMMENT ON COLUMN fitting_events.body_measurements IS '신체 측정값 (JSONB: {"height_cm":175.2, "chest_cm":95.0, ...})';
COMMENT ON COLUMN fitting_events.confidence IS '추정 신뢰도 (0~1)';
COMMENT ON COLUMN fitting_events.recommendation IS '추천 사이즈 (예: M, L)';
COMMENT ON COLUMN fitting_events.timestamp IS '이벤트 발생 시각 (UTC)';

-- ============================================================
-- updated_at 자동 갱신 트리거 함수
-- ============================================================
CREATE OR REPLACE FUNCTION trigger_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- stores 테이블 updated_at 자동 갱신
CREATE TRIGGER trg_stores_updated_at
    BEFORE UPDATE ON stores
    FOR EACH ROW
    EXECUTE FUNCTION trigger_set_updated_at();

-- users 테이블 updated_at 자동 갱신
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION trigger_set_updated_at();

-- garments 테이블 updated_at 자동 갱신
CREATE TRIGGER trg_garments_updated_at
    BEFORE UPDATE ON garments
    FOR EACH ROW
    EXECUTE FUNCTION trigger_set_updated_at();

-- ============================================================
-- 끝
-- ============================================================
```

---

## 부록 A: 용어 사전

| 용어 | 설명 |
|------|------|
| **ease (여유량)** | 의류 치수와 신체 치수의 차이. `ease = garment_measure - body_measure`. 양수이면 여유, 음수이면 조임 |
| **fit_class (핏 클래스)** | 여유량 기반 5단계 분류: tight(조임), slim(슬림), regular(적정), relaxed(여유), oversized(과대) |
| **fit_score (핏 점수)** | 부위별 적합도 (0~1). 1에 가까울수록 해당 부위가 이상적 핏에 근접 |
| **material_group (재질 그룹)** | 물리 시뮬레이션용 재질 분류: knit(니트), cotton_woven(면직물), stretch_blend(스트레치혼방) |
| **quality_grade (품질 등급)** | 물성 데이터의 출처 신뢰도: A(실측), B(유사 재질 추정), C(문헌 기본값) |
| **areal_density (면적 밀도)** | 단위 면적당 직물 무게 (g/m2). 드레이프와 관성에 영향 |
| **bending_stiffness (굽힘 강성)** | 직물이 굽힘에 저항하는 정도 (N*m). 높을수록 뻣뻣함 |
| **shear_coeff (전단 계수)** | 직물이 사선 방향 변형에 저항하는 정도 (N/m) |
| **stretch_warp/weft (경사/위사 신축률)** | 날실/씨실 방향 신축 비율 (0~1). 니트는 높고, 직물은 낮음 |
| **XPBD** | eXtended Position Based Dynamics. GPU 기반 실시간 물리 시뮬레이션 알고리즘 |
| **SKU** | Stock Keeping Unit. 재고 관리 단위 코드 |

## 부록 B: 변경 이력

| 버전 | 날짜 | 작성자 | 변경 내용 |
|------|------|--------|----------|
| v1.1 | 2026-02-22 | DBA | 디바이스 API 키 해시 컬럼, 세션/이벤트 복합 FK, Partial UNIQUE, 사용자 역할-매장 CHECK, JSONB 스키마 CHECK 추가 |
| v1.0 | 2026-02-22 | DBA | 초기 버전 작성. 8개 엔티티, DDL, 시드 데이터, 보존 정책 포함 |

# AutoFit API 명세서

> **문서 버전**: v1.0
> **최종 갱신**: 2026-02-22
> **작성 기준**: `docs/TECH_STACK_AND_ARCHITECTURE.md` v2.0, `plan.md` v1.0, `TASKS.md`
> **Base URL**: `/api/v1`
> **프로토콜**: HTTPS (개발 환경: HTTP)

---

## 목차

1. [공통 규격](#1-공통-규격)
2. [인증 흐름](#2-인증-흐름)
3. [인증 API (Auth)](#3-인증-api-auth)
4. [의류 API (Garments)](#4-의류-api-garments)
5. [의류 사이즈 API (Garment Sizes)](#5-의류-사이즈-api-garment-sizes)
6. [의류 재질 API (Garment Materials)](#6-의류-재질-api-garment-materials)
7. [피팅 세션 API (Fitting Sessions)](#7-피팅-세션-api-fitting-sessions)
8. [피팅 이벤트 API (Fitting Events)](#8-피팅-이벤트-api-fitting-events)
9. [매장 API (Stores)](#9-매장-api-stores)
10. [디바이스 API (Devices)](#10-디바이스-api-devices)
11. [사용자 관리 API (Users)](#11-사용자-관리-api-users)
12. [대시보드 통계 API (Dashboard)](#12-대시보드-통계-api-dashboard)
13. [시스템 API (System)](#13-시스템-api-system)
14. [Rate Limiting 정책](#14-rate-limiting-정책)
15. [API 버전 관리 전략](#15-api-버전-관리-전략)
16. [WebSocket / SSE](#16-websocket--sse)
17. [Redis Pub/Sub 이벤트 형식](#17-redis-pubsub-이벤트-형식)

---

## 1. 공통 규격

### 1.1 요청 헤더

| 헤더 | 값 | 필수 | 설명 |
|------|-----|:----:|------|
| `Content-Type` | `application/json` | O | 요청 본문 형식 |
| `Authorization` | `Bearer {access_token}` | 조건부 | 인증 필요 엔드포인트 |
| `X-Device-API-Key` | `{api_key}` | 조건부 | 디바이스 인증 (피팅 이벤트 전용) |
| `Accept-Language` | `ko` | X | 에러 메시지 언어 (기본: ko) |

### 1.2 공통 응답 형식

#### 단일 리소스 응답

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "field1": "value1",
  "field2": "value2",
  "created_at": "2026-02-22T09:00:00+09:00",
  "updated_at": "2026-02-22T09:00:00+09:00"
}
```

#### 페이지네이션 응답

```json
{
  "items": [],
  "total": 100,
  "offset": 0,
  "limit": 20,
  "has_next": true
}
```

#### 페이지네이션 쿼리 파라미터

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `20` | 1 ~ 100 | 조회 레코드 수 |
| `sort_by` | string | 엔드포인트별 상이 | 허용 필드만 | 정렬 기준 필드 |
| `sort_order` | string | `desc` | `asc` / `desc` | 정렬 방향 |

### 1.3 공통 에러 응답 형식

```json
{
  "detail": "사람이 읽을 수 있는 에러 메시지",
  "error_code": "MACHINE_READABLE_CODE",
  "field": "문제가 발생한 필드명 (유효성 에러 시)"
}
```

### 1.4 HTTP 상태 코드 정의

| 코드 | 의미 | 사용 상황 |
|:----:|------|----------|
| `200` | 성공 | 조회, 수정, 삭제 성공 |
| `201` | 생성 성공 | 리소스 생성 성공 |
| `204` | 내용 없음 | 삭제 성공 (본문 없음) |
| `400` | 잘못된 요청 | 비즈니스 규칙 위반 |
| `401` | 인증 실패 | 토큰 없음, 만료, 무효 |
| `403` | 권한 부족 | RBAC 권한 미충족 |
| `404` | 미존재 | 리소스를 찾을 수 없음 |
| `409` | 충돌 | 중복 데이터 (UNIQUE 위반) |
| `422` | 유효성 실패 | Pydantic 검증 실패 |
| `429` | 요청 과다 | Rate Limit 초과 |
| `500` | 서버 오류 | 예상치 못한 내부 오류 |

### 1.5 공통 에러 코드 목록

| 에러 코드 | HTTP | 설명 |
|-----------|:----:|------|
| `AUTH_TOKEN_MISSING` | 401 | Authorization 헤더 없음 |
| `AUTH_TOKEN_EXPIRED` | 401 | 토큰 만료 |
| `AUTH_TOKEN_INVALID` | 401 | 토큰 디코딩/검증 실패 |
| `AUTH_CREDENTIALS_INVALID` | 401 | 이메일 또는 비밀번호 불일치 |
| `AUTH_ACCOUNT_INACTIVE` | 403 | 비활성 계정 |
| `AUTH_PERMISSION_DENIED` | 403 | 역할 권한 부족 |
| `RESOURCE_NOT_FOUND` | 404 | 요청한 리소스 미존재 |
| `RESOURCE_ALREADY_EXISTS` | 409 | 고유 필드 중복 |
| `VALIDATION_ERROR` | 422 | 입력 데이터 유효성 실패 |
| `BUSINESS_RULE_VIOLATION` | 400 | 비즈니스 규칙 위반 |
| `RATE_LIMIT_EXCEEDED` | 429 | 요청 빈도 초과 |
| `INTERNAL_SERVER_ERROR` | 500 | 내부 서버 오류 |

### 1.6 UUID 형식

모든 리소스의 `id` 필드는 UUID v4 형식을 사용한다.

```
예시: "550e8400-e29b-41d4-a716-446655440000"
```

### 1.7 날짜/시간 형식

ISO 8601 + 타임존 오프셋을 사용한다.

```
예시: "2026-02-22T09:00:00+09:00"
```

### 1.8 RBAC 권한 매트릭스

| 엔드포인트 그룹 | admin | store_manager | viewer | device |
|----------------|:-----:|:------------:|:------:|:------:|
| Auth (로그인/갱신) | O | O | O | X |
| Garments 읽기 | O | O (소속 매장) | O | X |
| Garments 쓰기 | O | O (소속 매장) | X | X |
| Fitting Sessions 읽기 | O | O (소속 매장) | O | X |
| Fitting Sessions 쓰기 | O | X | X | O |
| Fitting Events 쓰기 | O | X | X | O |
| Stores 읽기 | O | O (소속 매장) | O | X |
| Stores 쓰기 | O | X | X | X |
| Devices 읽기 | O | O (소속 매장) | O | X |
| Devices 쓰기 | O | X | X | X |
| Users | O | X | X | X |
| Dashboard | O | O (소속 매장) | O | X |
| System | O | O | O | X |

---

## 2. 인증 흐름

### 2.1 JWT 토큰 구조

**Access Token (단기)**:
- 알고리즘: HS256
- 만료: 30분 (설정 가능: `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`)
- Payload:

```json
{
  "sub": "user-uuid",
  "email": "user@example.com",
  "role": "admin",
  "store_id": "store-uuid 또는 null",
  "exp": 1740200000,
  "iat": 1740198200,
  "type": "access"
}
```

**Refresh Token (장기)**:
- 알고리즘: HS256
- 만료: 7일 (설정 가능: `JWT_REFRESH_TOKEN_EXPIRE_DAYS`)
- Payload:

```json
{
  "sub": "user-uuid",
  "exp": 1740802200,
  "iat": 1740198200,
  "type": "refresh"
}
```

### 2.2 인증 시퀀스

```
1. 로그인 요청
   클라이언트 ──POST /auth/login──→ 서버
   서버: 이메일/비밀번호 검증 → access_token + refresh_token 발급

2. API 요청
   클라이언트 ──GET /garments (Authorization: Bearer {access_token})──→ 서버
   서버: 토큰 검증 → RBAC 확인 → 응답

3. 토큰 갱신 (access_token 만료 시)
   클라이언트 ──POST /auth/refresh (refresh_token)──→ 서버
   서버: refresh_token 검증 → 새 access_token + refresh_token 발급

4. 로그아웃
   클라이언트 ──POST /auth/logout (access_token)──→ 서버
   서버: 토큰을 Redis 블랙리스트에 등록 (남은 만료 시간만큼 TTL)
```

### 2.3 디바이스 인증 (API 키 기반)

파이프라인 디바이스는 JWT 대신 API 키를 사용한다.

```
X-Device-API-Key: {device_api_key}
```

- 디바이스 등록 시 API 키 발급 (1회)
- 피팅 세션 시작/이벤트 기록에만 사용 가능
- 매 요청 시 API 키의 `device_id` prefix를 파싱하여 `devices` 단건 조회 후 `api_key_hash`(bcrypt) 검증 + `status = 'online'` 확인

---

## 3. 인증 API (Auth)

### 3.1 POST /api/v1/auth/login

**설명**: 이메일과 비밀번호로 로그인하여 JWT 토큰 쌍을 발급받는다.

**인증**: 불필요

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `email` | string | O | 이메일 형식, 최대 255자 | 사용자 이메일 |
| `password` | string | O | 최소 8자, 최대 128자 | 비밀번호 |

```json
{
  "email": "admin@autofit.com",
  "password": "securepassword123"
}
```

**Response 200**:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

| 필드 | 타입 | 설명 |
|------|------|------|
| `access_token` | string | 액세스 토큰 (JWT) |
| `refresh_token` | string | 리프레시 토큰 (JWT) |
| `token_type` | string | 토큰 유형 (항상 `"bearer"`) |
| `expires_in` | integer | 액세스 토큰 만료 시간 (초) |

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_CREDENTIALS_INVALID` | 이메일 미존재 또는 비밀번호 불일치 |
| 403 | `AUTH_ACCOUNT_INACTIVE` | `is_active = false`인 계정 |
| 422 | `VALIDATION_ERROR` | 이메일 형식 오류 또는 필수 필드 누락 |

```json
{
  "detail": "이메일 또는 비밀번호가 올바르지 않습니다.",
  "error_code": "AUTH_CREDENTIALS_INVALID",
  "field": null
}
```

**사용 예시**:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@autofit.com", "password": "securepassword123"}'
```

**비즈니스 규칙**:
- 비밀번호는 bcrypt로 해시 비교한다 (passlib).
- 로그인 실패 시에도 "이메일 또는 비밀번호가 올바르지 않습니다"로 통일하여 이메일 존재 여부를 노출하지 않는다.
- 비활성 계정(`is_active = false`)은 인증 자체를 거부한다.

---

### 3.2 POST /api/v1/auth/refresh

**설명**: 리프레시 토큰으로 새로운 토큰 쌍을 발급받는다.

**인증**: 불필요 (리프레시 토큰을 본문에 전달)

**Request Body**:

| 필드 | 타입 | 필수 | 설명 |
|------|------|:----:|------|
| `refresh_token` | string | O | 기존 발급받은 리프레시 토큰 |

```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Response 200**:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_EXPIRED` | 리프레시 토큰 만료 |
| 401 | `AUTH_TOKEN_INVALID` | 토큰 디코딩 실패 또는 `type != "refresh"` |

**비즈니스 규칙**:
- 리프레시 토큰을 사용하면 기존 리프레시 토큰은 무효화된다 (토큰 로테이션).
- 무효화된 리프레시 토큰으로 재요청 시 해당 사용자의 모든 토큰을 즉시 무효화한다 (탈취 감지).

---

### 3.3 POST /api/v1/auth/logout

**설명**: 현재 액세스 토큰을 블랙리스트에 등록하여 무효화한다.

**인증**: Bearer Token (모든 역할)

**Request Body**: 없음

**Response 200**:

```json
{
  "message": "로그아웃 되었습니다."
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_MISSING` | Authorization 헤더 없음 |
| 401 | `AUTH_TOKEN_INVALID` | 토큰 검증 실패 |

**비즈니스 규칙**:
- 토큰을 Redis에 블랙리스트로 등록한다 (`blacklist:{token_jti}` 키, TTL = 남은 만료 시간).
- 이후 블랙리스트에 있는 토큰으로 API 요청 시 401을 반환한다.

---

### 3.4 GET /api/v1/auth/me

**설명**: 현재 인증된 사용자의 정보를 반환한다.

**인증**: Bearer Token (모든 역할)

**Response 200**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "admin@autofit.com",
  "full_name": "관리자",
  "role": "admin",
  "store_id": null,
  "is_active": true,
  "created_at": "2026-02-20T09:00:00+09:00"
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_MISSING` | Authorization 헤더 없음 |
| 401 | `AUTH_TOKEN_EXPIRED` | 토큰 만료 |

---

## 4. 의류 API (Garments)

### 4.1 GET /api/v1/garments

**설명**: 의류 목록을 페이지네이션하여 조회한다. 필터와 검색을 지원한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `20` | 1 ~ 100 | 조회 레코드 수 |
| `sort_by` | string | `created_at` | `created_at`, `brand`, `category`, `sku_code` | 정렬 기준 |
| `sort_order` | string | `desc` | `asc`, `desc` | 정렬 방향 |
| `category` | string | - | `tshirt`, `shirt`, `jacket`, `pants` | 카테고리 필터 |
| `brand` | string | - | 최대 64자 | 브랜드 필터 (부분 일치) |
| `status` | string | - | `draft`, `active`, `inactive` | 상태 필터 |
| `search` | string | - | 최소 2자, 최대 100자 | SKU 코드 또는 브랜드 통합 검색 |

**Response 200**:

```json
{
  "items": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "sku_code": "TSHIRT-001",
      "brand": "UNIQLO",
      "category": "tshirt",
      "name": "에어리즘 크루넥 반팔 티셔츠",
      "thumbnail_uri": "/data/thumbnails/tshirt_001_thumb.jpg",
      "status": "active",
      "size_count": 4,
      "material_group": "cotton_woven",
      "created_at": "2026-02-22T09:00:00+09:00"
    }
  ],
  "total": 15,
  "offset": 0,
  "limit": 20,
  "has_next": false
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_MISSING` | 인증 토큰 없음 |
| 422 | `VALIDATION_ERROR` | 쿼리 파라미터 유효성 실패 |

**사용 예시**:

```bash
curl -X GET "http://localhost:8000/api/v1/garments?category=tshirt&status=active&limit=10" \
  -H "Authorization: Bearer {access_token}"
```

**비즈니스 규칙**:
- `store_manager` 역할은 자신의 소속 매장에 배정된 의류만 조회할 수 있다.
- `search` 파라미터는 `sku_code`와 `brand` 필드에 대해 ILIKE 검색을 수행한다.
- 목록 응답에는 `sizes`, `material` 상세가 포함되지 않는다 (성능 최적화). 상세 조회 시 포함.

---

### 4.2 GET /api/v1/garments/{id}

**설명**: 특정 의류의 상세 정보를 사이즈 목록 및 재질 정보와 함께 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Response 200**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "sku_code": "TSHIRT-001",
  "brand": "UNIQLO",
  "category": "tshirt",
  "name": "에어리즘 크루넥 반팔 티셔츠",
  "description": "통기성이 우수한 에어리즘 소재",
  "texture_uri": "/data/textures/tshirt_001.png",
  "mesh_uri": "/data/garment_meshes/tshirt_lowpoly.obj",
  "thumbnail_uri": "/data/thumbnails/tshirt_001_thumb.jpg",
  "status": "active",
  "created_at": "2026-02-22T09:00:00+09:00",
  "updated_at": "2026-02-22T09:00:00+09:00",
  "sizes": [
    {
      "id": "660e8400-e29b-41d4-a716-446655440001",
      "size_label": "S",
      "chest_cm": 88.0,
      "shoulder_cm": 42.0,
      "waist_cm": 76.0,
      "sleeve_cm": 58.0,
      "length_cm": 66.0
    },
    {
      "id": "660e8400-e29b-41d4-a716-446655440002",
      "size_label": "M",
      "chest_cm": 92.0,
      "shoulder_cm": 44.0,
      "waist_cm": 80.0,
      "sleeve_cm": 60.0,
      "length_cm": 68.0
    },
    {
      "id": "660e8400-e29b-41d4-a716-446655440003",
      "size_label": "L",
      "chest_cm": 96.0,
      "shoulder_cm": 46.0,
      "waist_cm": 84.0,
      "sleeve_cm": 62.0,
      "length_cm": 70.0
    },
    {
      "id": "660e8400-e29b-41d4-a716-446655440004",
      "size_label": "XL",
      "chest_cm": 100.0,
      "shoulder_cm": 48.0,
      "waist_cm": 88.0,
      "sleeve_cm": 64.0,
      "length_cm": 72.0
    }
  ],
  "material": {
    "id": "770e8400-e29b-41d4-a716-446655440001",
    "material_group": "cotton_woven",
    "stretch_warp": 0.03,
    "stretch_weft": 0.04,
    "bending_stiffness": 0.02,
    "shear_coeff": 0.025,
    "areal_density": 180.0,
    "quality_grade": "B"
  }
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_MISSING` | 인증 토큰 없음 |
| 404 | `RESOURCE_NOT_FOUND` | 해당 ID의 의류 미존재 |

**사용 예시**:

```bash
curl -X GET "http://localhost:8000/api/v1/garments/550e8400-e29b-41d4-a716-446655440000" \
  -H "Authorization: Bearer {access_token}"
```

---

### 4.3 POST /api/v1/garments

**설명**: 새로운 의류를 등록한다. 사이즈 목록과 재질 정보를 동시에 생성한다.

**인증**: Bearer Token (admin, store_manager)

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `sku_code` | string | O | 3~64자, 고유 | SKU 코드 |
| `brand` | string | O | 1~64자 | 브랜드명 |
| `category` | string | O | `tshirt`, `shirt`, `jacket`, `pants` | 의류 카테고리 |
| `name` | string | O | 1~200자 | 의류명 |
| `description` | string | X | - | 의류 설명 |
| `texture_uri` | string | X | 최대 500자, URI 형식 | 텍스처 파일 경로 |
| `mesh_uri` | string | X | 최대 500자, URI 형식 | 메쉬 파일 경로 |
| `thumbnail_uri` | string | X | 최대 500자, URI 형식 | 썸네일 이미지 경로 |
| `sizes` | array | O | 최소 1개, 최대 6개 | 사이즈 목록 |
| `sizes[].size_label` | string | O | `XS`, `S`, `M`, `L`, `XL`, `XXL` | 사이즈 라벨 |
| `sizes[].chest_cm` | number | O | > 0, 최대 999.99 | 가슴 치수 (cm) |
| `sizes[].shoulder_cm` | number | O | > 0, 최대 999.99 | 어깨 치수 (cm) |
| `sizes[].waist_cm` | number | O | > 0, 최대 999.99 | 허리 치수 (cm) |
| `sizes[].sleeve_cm` | number | O | > 0, 최대 999.99 | 소매 치수 (cm) |
| `sizes[].length_cm` | number | O | > 0, 최대 999.99 | 총 길이 (cm) |
| `material` | object | X | - | 재질 정보 (미제공 시 null) |
| `material.material_group` | string | O | `knit`, `cotton_woven`, `stretch_blend`, `default` | 재질 그룹 |
| `material.stretch_warp` | number | O | 0 ~ 1 | 경사 신축률 |
| `material.stretch_weft` | number | O | 0 ~ 1 | 위사 신축률 |
| `material.bending_stiffness` | number | O | > 0 | 굽힘 강성 |
| `material.shear_coeff` | number | O | > 0 | 전단 계수 |
| `material.areal_density` | number | O | > 0 | 면밀도 (g/m^2) |
| `material.quality_grade` | string | X | `A`, `B`, `C` (기본: `C`) | 품질 등급 |

```json
{
  "sku_code": "TSHIRT-001",
  "brand": "UNIQLO",
  "category": "tshirt",
  "name": "에어리즘 크루넥 반팔 티셔츠",
  "description": "통기성이 우수한 에어리즘 소재",
  "texture_uri": "/data/textures/tshirt_001.png",
  "mesh_uri": "/data/garment_meshes/tshirt_lowpoly.obj",
  "thumbnail_uri": "/data/thumbnails/tshirt_001_thumb.jpg",
  "sizes": [
    {
      "size_label": "S",
      "chest_cm": 88.0,
      "shoulder_cm": 42.0,
      "waist_cm": 76.0,
      "sleeve_cm": 58.0,
      "length_cm": 66.0
    },
    {
      "size_label": "M",
      "chest_cm": 92.0,
      "shoulder_cm": 44.0,
      "waist_cm": 80.0,
      "sleeve_cm": 60.0,
      "length_cm": 68.0
    }
  ],
  "material": {
    "material_group": "cotton_woven",
    "stretch_warp": 0.03,
    "stretch_weft": 0.04,
    "bending_stiffness": 0.02,
    "shear_coeff": 0.025,
    "areal_density": 180.0,
    "quality_grade": "B"
  }
}
```

**Response 201**:

상세 조회(4.2)와 동일한 형식으로 생성된 의류 전체 정보를 반환한다.

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 401 | `AUTH_TOKEN_MISSING` | 인증 토큰 없음 |
| 403 | `AUTH_PERMISSION_DENIED` | viewer 역할이 생성 시도 |
| 409 | `RESOURCE_ALREADY_EXISTS` | `sku_code` 중복 |
| 422 | `VALIDATION_ERROR` | 필수 필드 누락, 타입 오류, 제약 위반 |

```json
{
  "detail": "해당 SKU 코드가 이미 존재합니다: TSHIRT-001",
  "error_code": "RESOURCE_ALREADY_EXISTS",
  "field": "sku_code"
}
```

**사용 예시**:

```bash
curl -X POST "http://localhost:8000/api/v1/garments" \
  -H "Authorization: Bearer {access_token}" \
  -H "Content-Type: application/json" \
  -d '{
    "sku_code": "TSHIRT-001",
    "brand": "UNIQLO",
    "category": "tshirt",
    "name": "에어리즘 크루넥 반팔 티셔츠",
    "sizes": [{"size_label": "M", "chest_cm": 92.0, "shoulder_cm": 44.0, "waist_cm": 80.0, "sleeve_cm": 60.0, "length_cm": 68.0}],
    "material": {"material_group": "cotton_woven", "stretch_warp": 0.03, "stretch_weft": 0.04, "bending_stiffness": 0.02, "shear_coeff": 0.025, "areal_density": 180.0}
  }'
```

**비즈니스 규칙**:
- `garments`, `garment_sizes`, `garment_materials` 세 테이블에 하나의 트랜잭션으로 삽입한다. 하나라도 실패하면 전체 롤백.
- `sizes` 배열 내 `size_label` 중복은 허용하지 않는다.
- `store_manager`는 자신의 소속 매장에 연결된 의류만 생성할 수 있다.
- 생성 후 Redis 캐시를 무효화한다.

---

### 4.4 PUT /api/v1/garments/{id}

**설명**: 기존 의류의 기본 정보를 수정한다. 사이즈와 재질은 별도 엔드포인트에서 수정한다.

**인증**: Bearer Token (admin, store_manager)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Request Body** (모든 필드 선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `brand` | string | X | 1~64자 | 브랜드명 |
| `category` | string | X | `tshirt`, `shirt`, `jacket`, `pants` | 카테고리 |
| `name` | string | X | 1~200자 | 의류명 |
| `description` | string | X | - | 의류 설명 |
| `texture_uri` | string | X | 최대 500자 | 텍스처 파일 경로 |
| `mesh_uri` | string | X | 최대 500자 | 메쉬 파일 경로 |
| `thumbnail_uri` | string | X | 최대 500자 | 썸네일 이미지 경로 |

```json
{
  "brand": "ZARA",
  "texture_uri": "/data/textures/tshirt_001_v2.png"
}
```

**Response 200**: 수정된 의류 상세 정보 (4.2 형식)

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | 권한 부족 |
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |
| 409 | `RESOURCE_ALREADY_EXISTS` | 변경하려는 `sku_code` 중복 |
| 422 | `VALIDATION_ERROR` | 유효성 실패 |

**비즈니스 규칙**:
- `updated_at` 필드를 현재 시각으로 자동 갱신한다.
- 수정 후 해당 의류의 Redis 캐시를 무효화한다.
- 부분 수정(Partial Update)을 지원한다. 전달된 필드만 갱신한다.

---

### 4.5 DELETE /api/v1/garments/{id}

**설명**: 의류를 삭제한다. 실제 삭제가 아닌 소프트 삭제(상태 변경)를 수행한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Response 200**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "inactive",
  "message": "의류가 비활성화 되었습니다."
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | admin 외 역할 |
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |
| 400 | `BUSINESS_RULE_VIOLATION` | 이미 `inactive` 상태 |

**비즈니스 규칙**:
- `status`를 `inactive`로 변경한다 (소프트 삭제). 실제 레코드는 삭제하지 않는다.
- 이미 `inactive` 상태인 의류에 대해서는 400 에러를 반환한다.
- 연관된 `fitting_events`가 존재하더라도 삭제 가능하다 (FK에 CASCADE 없음, 의류 자체만 비활성화).
- 삭제 후 Redis 캐시를 무효화한다.

---

### 4.6 PATCH /api/v1/garments/{id}/status

**설명**: 의류의 상태만 변경한다.

**인증**: Bearer Token (admin, store_manager)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `status` | string | O | `draft`, `active`, `inactive` | 변경할 상태 |

```json
{
  "status": "active"
}
```

**Response 200**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "active",
  "updated_at": "2026-02-22T10:30:00+09:00"
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 400 | `BUSINESS_RULE_VIOLATION` | 유효하지 않은 상태 전이 |
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |

**비즈니스 규칙**:
- 허용되는 상태 전이: `draft` -> `active`, `active` -> `inactive`, `inactive` -> `active`, `draft` -> `inactive`.
- `active`로 변경하려면 최소 1개의 사이즈와 재질 정보가 등록되어 있어야 한다.
- 상태 변경 후 Redis 캐시를 무효화한다.

---

## 5. 의류 사이즈 API (Garment Sizes)

### 5.1 GET /api/v1/garments/{id}/sizes

**설명**: 특정 의류의 사이즈 목록을 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Response 200**:

```json
[
  {
    "id": "660e8400-e29b-41d4-a716-446655440001",
    "size_label": "S",
    "chest_cm": 88.0,
    "shoulder_cm": 42.0,
    "waist_cm": 76.0,
    "sleeve_cm": 58.0,
    "length_cm": 66.0
  },
  {
    "id": "660e8400-e29b-41d4-a716-446655440002",
    "size_label": "M",
    "chest_cm": 92.0,
    "shoulder_cm": 44.0,
    "waist_cm": 80.0,
    "sleeve_cm": 60.0,
    "length_cm": 68.0
  }
]
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |

---

### 5.2 PUT /api/v1/garments/{id}/sizes

**설명**: 특정 의류의 사이즈 목록을 일괄 교체한다. 기존 사이즈를 모두 삭제하고 새로 등록한다.

**인증**: Bearer Token (admin, store_manager)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `sizes` | array | O | 최소 1개, 최대 6개 | 사이즈 목록 |
| `sizes[].size_label` | string | O | `XS`, `S`, `M`, `L`, `XL`, `XXL` | 사이즈 라벨 |
| `sizes[].chest_cm` | number | O | > 0 | 가슴 치수 (cm) |
| `sizes[].shoulder_cm` | number | O | > 0 | 어깨 치수 (cm) |
| `sizes[].waist_cm` | number | O | > 0 | 허리 치수 (cm) |
| `sizes[].sleeve_cm` | number | O | > 0 | 소매 치수 (cm) |
| `sizes[].length_cm` | number | O | > 0 | 총 길이 (cm) |

```json
{
  "sizes": [
    {"size_label": "S", "chest_cm": 88.0, "shoulder_cm": 42.0, "waist_cm": 76.0, "sleeve_cm": 58.0, "length_cm": 66.0},
    {"size_label": "M", "chest_cm": 92.0, "shoulder_cm": 44.0, "waist_cm": 80.0, "sleeve_cm": 60.0, "length_cm": 68.0},
    {"size_label": "L", "chest_cm": 96.0, "shoulder_cm": 46.0, "waist_cm": 84.0, "sleeve_cm": 62.0, "length_cm": 70.0},
    {"size_label": "XL", "chest_cm": 100.0, "shoulder_cm": 48.0, "waist_cm": 88.0, "sleeve_cm": 64.0, "length_cm": 72.0}
  ]
}
```

**Response 200**: 갱신된 사이즈 배열 (5.1 형식)

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |
| 422 | `VALIDATION_ERROR` | 사이즈 라벨 중복 또는 필드 유효성 실패 |

**비즈니스 규칙**:
- 기존 `garment_sizes` 레코드를 모두 삭제한 후 새로 삽입한다 (하나의 트랜잭션).
- 배열 내 `size_label` 중복은 허용하지 않는다.
- 의류가 `active` 상태일 때 사이즈를 모두 제거하는 것은 허용하지 않는다 (최소 1개 필요).
- 수정 후 Redis 캐시를 무효화한다.

---

## 6. 의류 재질 API (Garment Materials)

### 6.1 GET /api/v1/garments/{id}/materials

**설명**: 특정 의류의 재질 정보를 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Response 200**:

```json
{
  "id": "770e8400-e29b-41d4-a716-446655440001",
  "material_group": "cotton_woven",
  "stretch_warp": 0.03,
  "stretch_weft": 0.04,
  "bending_stiffness": 0.02,
  "shear_coeff": 0.025,
  "areal_density": 180.0,
  "quality_grade": "B"
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 또는 재질 정보 미등록 |

---

### 6.2 PUT /api/v1/garments/{id}/materials

**설명**: 특정 의류의 재질 정보를 수정한다. 미존재 시 생성한다 (upsert).

**인증**: Bearer Token (admin, store_manager)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 의류 ID |

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `material_group` | string | O | `knit`, `cotton_woven`, `stretch_blend`, `default` | 재질 그룹 |
| `stretch_warp` | number | O | 0 ~ 1 | 경사 신축률 |
| `stretch_weft` | number | O | 0 ~ 1 | 위사 신축률 |
| `bending_stiffness` | number | O | > 0 | 굽힘 강성 |
| `shear_coeff` | number | O | > 0 | 전단 계수 |
| `areal_density` | number | O | > 0 | 면밀도 (g/m^2) |
| `quality_grade` | string | X | `A`, `B`, `C` (기본: `C`) | 품질 등급 |

```json
{
  "material_group": "stretch_blend",
  "stretch_warp": 0.25,
  "stretch_weft": 0.28,
  "bending_stiffness": 0.008,
  "shear_coeff": 0.015,
  "areal_density": 160.0,
  "quality_grade": "B"
}
```

**Response 200**: 갱신된 재질 정보 (6.1 형식)

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 의류 미존재 |
| 422 | `VALIDATION_ERROR` | 필드 유효성 실패 |

**비즈니스 규칙**:
- `garment_materials` 테이블은 `garment_id`에 UNIQUE 제약이 있으므로 의류당 1개의 재질 정보만 존재한다.
- 기존 재질이 있으면 UPDATE, 없으면 INSERT를 수행한다 (upsert).
- 수정 후 Redis 캐시를 무효화한다.
- 재질 파라미터 변경 시 파이프라인의 물리 엔진에 영향을 미친다 (Redis 캐시 무효화 -> 파이프라인 재로드).

---

## 7. 피팅 세션 API (Fitting Sessions)

### 7.1 POST /api/v1/fitting/sessions

**설명**: 새로운 피팅 세션을 시작한다. 미러 디바이스가 고객 감지 시 자동 호출한다.

**인증**: Bearer Token (admin) 또는 X-Device-API-Key (device)

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `store_id` | UUID | O | 존재하는 매장 | 매장 ID |
| `device_id` | UUID | O | 존재하는 디바이스 | 디바이스 ID |

```json
{
  "store_id": "110e8400-e29b-41d4-a716-446655440000",
  "device_id": "220e8400-e29b-41d4-a716-446655440000"
}
```

**Response 201**:

```json
{
  "id": "880e8400-e29b-41d4-a716-446655440000",
  "store_id": "110e8400-e29b-41d4-a716-446655440000",
  "device_id": "220e8400-e29b-41d4-a716-446655440000",
  "started_at": "2026-02-22T14:30:00+09:00",
  "ended_at": null,
  "avg_fps": null,
  "p95_latency_ms": null,
  "error_count": 0
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 400 | `BUSINESS_RULE_VIOLATION` | 해당 디바이스에 이미 열린 세션이 존재 |
| 404 | `RESOURCE_NOT_FOUND` | 매장 또는 디바이스 미존재 |
| 400 | `BUSINESS_RULE_VIOLATION` | 디바이스가 해당 매장에 속하지 않음 |

```json
{
  "detail": "해당 디바이스에 이미 진행 중인 세션이 있습니다.",
  "error_code": "BUSINESS_RULE_VIOLATION",
  "field": "device_id"
}
```

**비즈니스 규칙**:
- 하나의 디바이스에 동시에 1개의 열린 세션(`ended_at IS NULL`)만 허용한다.
- `device_id`가 `store_id`에 소속된 디바이스인지 검증한다.
- 디바이스 상태가 `online`이어야 한다.
- `started_at`은 서버 시각으로 자동 설정된다.

---

### 7.2 GET /api/v1/fitting/sessions

**설명**: 피팅 세션 목록을 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `20` | 1 ~ 100 | 조회 레코드 수 |
| `sort_by` | string | `started_at` | `started_at`, `ended_at`, `avg_fps` | 정렬 기준 |
| `sort_order` | string | `desc` | `asc`, `desc` | 정렬 방향 |
| `store_id` | UUID | - | - | 매장 필터 |
| `device_id` | UUID | - | - | 디바이스 필터 |
| `date_from` | string | - | ISO 8601 날짜 | 시작일 (이상) |
| `date_to` | string | - | ISO 8601 날짜 | 종료일 (이하) |
| `is_active` | boolean | - | `true`, `false` | 활성 세션만 (`ended_at IS NULL`) |

**Response 200**:

```json
{
  "items": [
    {
      "id": "880e8400-e29b-41d4-a716-446655440000",
      "store_id": "110e8400-e29b-41d4-a716-446655440000",
      "store_name": "강남점",
      "device_id": "220e8400-e29b-41d4-a716-446655440000",
      "device_code": "MIRROR-GN-001",
      "started_at": "2026-02-22T14:30:00+09:00",
      "ended_at": "2026-02-22T14:45:00+09:00",
      "duration_seconds": 900,
      "avg_fps": 26.5,
      "p95_latency_ms": 95.2,
      "error_count": 0,
      "event_count": 12
    }
  ],
  "total": 150,
  "offset": 0,
  "limit": 20,
  "has_next": true
}
```

**비즈니스 규칙**:
- `store_manager`는 자신의 소속 매장 세션만 조회할 수 있다 (자동 필터 적용).
- `duration_seconds`는 `ended_at - started_at`을 초 단위로 계산한 파생 필드다.
- `event_count`는 해당 세션의 피팅 이벤트 수를 서브쿼리로 집계한 파생 필드다.

---

### 7.3 GET /api/v1/fitting/sessions/{id}

**설명**: 특정 피팅 세션의 상세 정보를 이벤트 목록과 함께 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 세션 ID |

**Response 200**:

```json
{
  "id": "880e8400-e29b-41d4-a716-446655440000",
  "store_id": "110e8400-e29b-41d4-a716-446655440000",
  "store_name": "강남점",
  "device_id": "220e8400-e29b-41d4-a716-446655440000",
  "device_code": "MIRROR-GN-001",
  "started_at": "2026-02-22T14:30:00+09:00",
  "ended_at": "2026-02-22T14:45:00+09:00",
  "duration_seconds": 900,
  "avg_fps": 26.5,
  "p95_latency_ms": 95.2,
  "error_count": 0,
  "events": [
    {
      "id": "990e8400-e29b-41d4-a716-446655440001",
      "garment_id": "550e8400-e29b-41d4-a716-446655440000",
      "garment_sku": "TSHIRT-001",
      "selected_size": "M",
      "fit_class": "regular",
      "fit_scores": {
        "chest": 0.52,
        "shoulder": 0.48,
        "waist": 0.55,
        "sleeve": 0.50
      },
      "confidence": 0.87,
      "timestamp": "2026-02-22T14:32:15+09:00"
    }
  ]
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 세션 미존재 |
| 403 | `AUTH_PERMISSION_DENIED` | store_manager가 타 매장 세션 조회 |

---

### 7.4 POST /api/v1/fitting/sessions/{id}/close

**설명**: 활성 피팅 세션을 종료한다. 성능 메트릭을 집계하여 저장한다.

**인증**: Bearer Token (admin) 또는 X-Device-API-Key (device)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 세션 ID |

**Request Body** (선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `avg_fps` | number | X | > 0 | 세션 평균 FPS |
| `p95_latency_ms` | number | X | > 0 | p95 지연 시간 (ms) |
| `error_count` | integer | X | >= 0 | 에러 발생 횟수 |

```json
{
  "avg_fps": 26.5,
  "p95_latency_ms": 95.2,
  "error_count": 0
}
```

**Response 200**:

```json
{
  "id": "880e8400-e29b-41d4-a716-446655440000",
  "started_at": "2026-02-22T14:30:00+09:00",
  "ended_at": "2026-02-22T14:45:00+09:00",
  "duration_seconds": 900,
  "avg_fps": 26.5,
  "p95_latency_ms": 95.2,
  "error_count": 0,
  "event_count": 12
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 400 | `BUSINESS_RULE_VIOLATION` | 이미 종료된 세션 |
| 404 | `RESOURCE_NOT_FOUND` | 세션 미존재 |

**비즈니스 규칙**:
- `ended_at`을 서버 현재 시각으로 설정한다.
- `ended_at`은 반드시 `started_at`보다 이후여야 한다 (DB CHECK 제약).
- 이미 `ended_at`이 설정된 세션은 재종료할 수 없다.
- 성능 메트릭(`avg_fps`, `p95_latency_ms`, `error_count`)은 파이프라인이 전달하거나, 서버에서 이벤트 기반으로 계산한다.

---

## 8. 피팅 이벤트 API (Fitting Events)

### 8.1 POST /api/v1/fitting/events

**설명**: 피팅 이벤트를 기록한다. 단건 또는 배치(최대 50건)로 전송할 수 있다.

**인증**: Bearer Token (admin) 또는 X-Device-API-Key (device)

**Request Body (단건)**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `session_id` | UUID | O | 열린 세션 | 피팅 세션 ID |
| `garment_id` | UUID | O | 존재하는 의류 | 의류 ID |
| `selected_size` | string | O | `XS`, `S`, `M`, `L`, `XL`, `XXL` | 선택된 사이즈 |
| `fit_class` | string | O | `tight`, `slim`, `regular`, `relaxed`, `oversized` | 핏 클래스 |
| `fit_scores` | object | O | 각 값 0 ~ 1 | 부위별 핏 점수 |
| `fit_scores.chest` | number | O | 0 ~ 1 | 가슴 핏 점수 |
| `fit_scores.shoulder` | number | O | 0 ~ 1 | 어깨 핏 점수 |
| `fit_scores.waist` | number | O | 0 ~ 1 | 허리 핏 점수 |
| `fit_scores.sleeve` | number | O | 0 ~ 1 | 소매 핏 점수 |
| `confidence` | number | O | 0 ~ 1 | 측정 신뢰도 |

```json
{
  "session_id": "880e8400-e29b-41d4-a716-446655440000",
  "garment_id": "550e8400-e29b-41d4-a716-446655440000",
  "selected_size": "M",
  "fit_class": "regular",
  "fit_scores": {
    "chest": 0.52,
    "shoulder": 0.48,
    "waist": 0.55,
    "sleeve": 0.50
  },
  "confidence": 0.87
}
```

**Request Body (배치)**:

```json
{
  "events": [
    {
      "session_id": "880e8400-e29b-41d4-a716-446655440000",
      "garment_id": "550e8400-e29b-41d4-a716-446655440000",
      "selected_size": "M",
      "fit_class": "regular",
      "fit_scores": {"chest": 0.52, "shoulder": 0.48, "waist": 0.55, "sleeve": 0.50},
      "confidence": 0.87
    },
    {
      "session_id": "880e8400-e29b-41d4-a716-446655440000",
      "garment_id": "550e8400-e29b-41d4-a716-446655440001",
      "selected_size": "L",
      "fit_class": "relaxed",
      "fit_scores": {"chest": 0.68, "shoulder": 0.62, "waist": 0.70, "sleeve": 0.65},
      "confidence": 0.82
    }
  ]
}
```

**Response 201 (단건)**:

```json
{
  "id": "990e8400-e29b-41d4-a716-446655440001",
  "session_id": "880e8400-e29b-41d4-a716-446655440000",
  "garment_id": "550e8400-e29b-41d4-a716-446655440000",
  "selected_size": "M",
  "fit_class": "regular",
  "fit_scores": {"chest": 0.52, "shoulder": 0.48, "waist": 0.55, "sleeve": 0.50},
  "confidence": 0.87,
  "timestamp": "2026-02-22T14:32:15+09:00"
}
```

**Response 201 (배치)**:

```json
{
  "created_count": 2,
  "failed_count": 0,
  "events": [
    {"id": "990e8400-e29b-41d4-a716-446655440001", "status": "created"},
    {"id": "990e8400-e29b-41d4-a716-446655440002", "status": "created"}
  ]
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 400 | `BUSINESS_RULE_VIOLATION` | 세션이 이미 종료됨 |
| 404 | `RESOURCE_NOT_FOUND` | 세션 또는 의류 미존재 |
| 422 | `VALIDATION_ERROR` | 유효성 실패, 배치 최대 50건 초과 |

**비즈니스 규칙**:
- 이벤트는 열린 세션(`ended_at IS NULL`)에만 기록할 수 있다.
- `timestamp`는 서버 시각으로 자동 설정된다.
- 배치 전송 시 최대 50건까지 허용한다.
- 배치에서 일부 이벤트가 실패해도 나머지는 저장한다 (부분 성공).
- `fit_scores`는 JSONB 컬럼에 저장된다.
- `selected_size`는 해당 의류에 등록된 사이즈 라벨과 일치해야 한다.

---

### 8.2 GET /api/v1/fitting/sessions/{id}/events

**설명**: 특정 세션의 피팅 이벤트 목록을 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 세션 ID |

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `50` | 1 ~ 200 | 조회 레코드 수 |
| `garment_id` | UUID | - | - | 특정 의류 이벤트만 필터 |

**Response 200**:

```json
{
  "items": [
    {
      "id": "990e8400-e29b-41d4-a716-446655440001",
      "garment_id": "550e8400-e29b-41d4-a716-446655440000",
      "garment_sku": "TSHIRT-001",
      "garment_brand": "UNIQLO",
      "selected_size": "M",
      "fit_class": "regular",
      "fit_scores": {
        "chest": 0.52,
        "shoulder": 0.48,
        "waist": 0.55,
        "sleeve": 0.50
      },
      "confidence": 0.87,
      "timestamp": "2026-02-22T14:32:15+09:00"
    }
  ],
  "total": 12,
  "offset": 0,
  "limit": 50,
  "has_next": false
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 세션 미존재 |

---

## 9. 매장 API (Stores)

### 9.1 GET /api/v1/stores

**설명**: 매장 목록을 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `20` | 1 ~ 100 | 조회 레코드 수 |
| `status` | string | - | `active`, `inactive`, `maintenance` | 상태 필터 |
| `search` | string | - | 최소 2자 | 매장명 또는 위치 검색 |

**Response 200**:

```json
{
  "items": [
    {
      "id": "110e8400-e29b-41d4-a716-446655440000",
      "name": "강남점",
      "location": "서울특별시 강남구 역삼동 123-45",
      "status": "active",
      "device_count": 2,
      "active_session_count": 1,
      "created_at": "2026-02-20T09:00:00+09:00",
      "updated_at": "2026-02-20T09:00:00+09:00"
    }
  ],
  "total": 5,
  "offset": 0,
  "limit": 20,
  "has_next": false
}
```

**비즈니스 규칙**:
- `store_manager`는 자신의 소속 매장만 조회할 수 있다.
- `device_count`는 해당 매장의 디바이스 수를 집계한 파생 필드다.
- `active_session_count`는 현재 진행 중인 세션 수 파생 필드다.

---

### 9.2 GET /api/v1/stores/{id}

**설명**: 특정 매장의 상세 정보를 디바이스 목록과 함께 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 매장 ID |

**Response 200**:

```json
{
  "id": "110e8400-e29b-41d4-a716-446655440000",
  "name": "강남점",
  "location": "서울특별시 강남구 역삼동 123-45",
  "status": "active",
  "created_at": "2026-02-20T09:00:00+09:00",
  "updated_at": "2026-02-20T09:00:00+09:00",
  "devices": [
    {
      "id": "220e8400-e29b-41d4-a716-446655440000",
      "device_code": "MIRROR-GN-001",
      "gpu_model": "RTX 4090",
      "status": "online",
      "last_heartbeat": "2026-02-22T14:29:00+09:00"
    }
  ],
  "stats": {
    "total_sessions": 1250,
    "total_events": 15600,
    "avg_fps_7d": 25.8,
    "active_sessions": 1
  }
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 매장 미존재 |
| 403 | `AUTH_PERMISSION_DENIED` | store_manager가 타 매장 조회 |

---

### 9.3 POST /api/v1/stores

**설명**: 새로운 매장을 등록한다.

**인증**: Bearer Token (admin)

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `name` | string | O | 최대 100자 | 매장명 |
| `location` | string | X | 최대 200자 | 매장 주소 (nullable) |
| `status` | string | X | `active`, `inactive`, `maintenance` (기본: `active`) | 초기 상태 |

```json
{
  "name": "강남점",
  "location": "서울특별시 강남구 역삼동 123-45"
}
```

**Response 201**:

```json
{
  "id": "110e8400-e29b-41d4-a716-446655440000",
  "name": "강남점",
  "location": "서울특별시 강남구 역삼동 123-45",
  "status": "active",
  "created_at": "2026-02-22T09:00:00+09:00",
  "updated_at": "2026-02-22T09:00:00+09:00"
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | admin 외 역할 |
| 422 | `VALIDATION_ERROR` | 필수 필드 누락 |

---

### 9.4 PUT /api/v1/stores/{id}

**설명**: 매장 정보를 수정한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 매장 ID |

**Request Body** (모든 필드 선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `name` | string | X | 최대 100자 | 매장명 |
| `location` | string | X | 최대 200자 | 매장 주소 |
| `status` | string | X | `active`, `inactive`, `maintenance` | 매장 상태 |

**Response 200**: 수정된 매장 정보

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | admin 외 역할 |
| 404 | `RESOURCE_NOT_FOUND` | 매장 미존재 |

---

### 9.5 DELETE /api/v1/stores/{id}

**설명**: 매장을 삭제한다. CASCADE로 소속 디바이스도 함께 삭제된다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 매장 ID |

**Response 204**: 본문 없음

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | admin 외 역할 |
| 404 | `RESOURCE_NOT_FOUND` | 매장 미존재 |
| 400 | `BUSINESS_RULE_VIOLATION` | 활성 세션이 진행 중인 매장 |

**비즈니스 규칙**:
- 활성 세션(`ended_at IS NULL`)이 존재하는 매장은 삭제할 수 없다.
- 매장 삭제 시 `ON DELETE CASCADE`에 의해 소속 `devices` 레코드도 삭제된다.
- `fitting_sessions`는 `store_id` FK에 CASCADE가 없으므로 과거 세션 데이터는 보존된다.
- 소속 사용자(`users.store_id`)의 `store_id`는 `NULL`로 설정된다.

---

## 10. 디바이스 API (Devices)

### 10.1 GET /api/v1/stores/{store_id}/devices

**설명**: 특정 매장의 디바이스 목록을 조회한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `store_id` | UUID | 매장 ID |

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `status` | string | - | `online`, `offline`, `error` | 상태 필터 |

**Response 200**:

```json
[
  {
    "id": "220e8400-e29b-41d4-a716-446655440000",
    "store_id": "110e8400-e29b-41d4-a716-446655440000",
    "device_code": "MIRROR-GN-001",
    "gpu_model": "RTX 4090",
    "status": "online",
    "last_heartbeat": "2026-02-22T14:29:00+09:00",
    "created_at": "2026-02-20T10:00:00+09:00",
    "has_active_session": true
  },
  {
    "id": "220e8400-e29b-41d4-a716-446655440001",
    "store_id": "110e8400-e29b-41d4-a716-446655440000",
    "device_code": "MIRROR-GN-002",
    "gpu_model": "RTX 4090",
    "status": "offline",
    "last_heartbeat": "2026-02-22T08:00:00+09:00",
    "created_at": "2026-02-20T10:00:00+09:00",
    "has_active_session": false
  }
]
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 매장 미존재 |

---

### 10.2 POST /api/v1/stores/{store_id}/devices

**설명**: 특정 매장에 새로운 디바이스를 등록한다. API 키를 발급한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `store_id` | UUID | 매장 ID |

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `device_code` | string | O | 최대 32자, 고유 | 디바이스 코드 |
| `gpu_model` | string | X | 최대 64자 | GPU 모델명 (nullable) |

```json
{
  "device_code": "MIRROR-GN-001",
  "gpu_model": "RTX 4090"
}
```

**Response 201**:

```json
{
  "id": "220e8400-e29b-41d4-a716-446655440000",
  "store_id": "110e8400-e29b-41d4-a716-446655440000",
  "device_code": "MIRROR-GN-001",
  "gpu_model": "RTX 4090",
  "status": "offline",
  "api_key": "afk_d220e8400e29b41d4a716446655440000_xK9mP2",
  "last_heartbeat": null,
  "created_at": "2026-02-22T10:00:00+09:00"
}
```

> **주의**: `api_key`는 생성 시 1회만 반환된다. 이후 조회 불가. 분실 시 재발급 필요.

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 403 | `AUTH_PERMISSION_DENIED` | admin 외 역할 |
| 404 | `RESOURCE_NOT_FOUND` | 매장 미존재 |
| 409 | `RESOURCE_ALREADY_EXISTS` | `device_code` 중복 |

**비즈니스 규칙**:
- API 키는 `afk_` 접두사 + UUID + 랜덤 6자로 생성한다.
- API 키는 bcrypt 해시로 DB에 저장한다 (원문은 반환 후 폐기).
- 초기 상태는 `offline`으로 설정된다.

---

### 10.3 PUT /api/v1/devices/{id}

**설명**: 디바이스 정보를 수정한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 디바이스 ID |

**Request Body** (모든 필드 선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `device_code` | string | X | 최대 32자, 고유 | 디바이스 코드 |
| `gpu_model` | string | X | 최대 64자 | GPU 모델명 |
| `status` | string | X | `online`, `offline`, `error` | 상태 |

**Response 200**: 수정된 디바이스 정보

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 디바이스 미존재 |
| 409 | `RESOURCE_ALREADY_EXISTS` | `device_code` 중복 |

---

### 10.4 POST /api/v1/devices/{id}/heartbeat

**설명**: 디바이스의 하트비트를 갱신한다. 파이프라인이 주기적으로 호출한다.

**인증**: X-Device-API-Key (device) 또는 Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 디바이스 ID |

**Request Body** (선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `gpu_temperature` | number | X | 0 ~ 150 | GPU 온도 (섭씨) |
| `gpu_utilization` | number | X | 0 ~ 100 | GPU 사용률 (%) |
| `vram_used_mb` | integer | X | >= 0 | VRAM 사용량 (MB) |
| `current_fps` | number | X | >= 0 | 현재 FPS |

```json
{
  "gpu_temperature": 72.5,
  "gpu_utilization": 85.0,
  "vram_used_mb": 2550,
  "current_fps": 26.5
}
```

**Response 200**:

```json
{
  "id": "220e8400-e29b-41d4-a716-446655440000",
  "status": "online",
  "last_heartbeat": "2026-02-22T14:30:00+09:00"
}
```

**비즈니스 규칙**:
- `last_heartbeat`를 현재 시각으로 갱신한다.
- `status`를 `online`으로 변경한다 (기존 `offline` 또는 `error` 상태에서).
- 하트비트 메트릭은 Prometheus로 노출하여 모니터링에 활용한다.
- 하트비트가 60초 이상 없으면 별도 스케줄러에서 `status`를 `offline`으로 변경한다.

---

### 10.5 DELETE /api/v1/devices/{id}

**설명**: 디바이스를 삭제한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 디바이스 ID |

**Response 204**: 본문 없음

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 디바이스 미존재 |
| 400 | `BUSINESS_RULE_VIOLATION` | 활성 세션이 존재하는 디바이스 |

---

## 11. 사용자 관리 API (Users)

### 11.1 GET /api/v1/users

**설명**: 사용자 목록을 조회한다. admin 전용.

**인증**: Bearer Token (admin)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `offset` | integer | `0` | >= 0 | 건너뛸 레코드 수 |
| `limit` | integer | `20` | 1 ~ 100 | 조회 레코드 수 |
| `role` | string | - | `admin`, `store_manager`, `viewer` | 역할 필터 |
| `store_id` | UUID | - | - | 소속 매장 필터 |
| `is_active` | boolean | - | - | 활성 상태 필터 |
| `search` | string | - | 최소 2자 | 이메일 또는 이름 검색 |

**Response 200**:

```json
{
  "items": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "email": "admin@autofit.com",
      "full_name": "시스템 관리자",
      "role": "admin",
      "store_id": null,
      "store_name": null,
      "is_active": true,
      "created_at": "2026-02-20T09:00:00+09:00"
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440001",
      "email": "manager@autofit.com",
      "full_name": "강남점 매니저",
      "role": "store_manager",
      "store_id": "110e8400-e29b-41d4-a716-446655440000",
      "store_name": "강남점",
      "is_active": true,
      "created_at": "2026-02-20T10:00:00+09:00"
    }
  ],
  "total": 10,
  "offset": 0,
  "limit": 20,
  "has_next": false
}
```

---

### 11.2 POST /api/v1/users

**설명**: 새로운 사용자를 생성한다.

**인증**: Bearer Token (admin)

**Request Body**:

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `email` | string | O | 이메일 형식, 최대 255자, 고유 | 사용자 이메일 |
| `password` | string | O | 최소 8자, 최대 128자 | 초기 비밀번호 |
| `full_name` | string | O | 최대 100자 | 사용자 이름 |
| `role` | string | O | `admin`, `store_manager`, `viewer` | 역할 |
| `store_id` | UUID | 조건부 | `store_manager` 역할 시 필수 | 소속 매장 |

```json
{
  "email": "manager@autofit.com",
  "password": "securepassword123",
  "full_name": "강남점 매니저",
  "role": "store_manager",
  "store_id": "110e8400-e29b-41d4-a716-446655440000"
}
```

**Response 201**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "email": "manager@autofit.com",
  "full_name": "강남점 매니저",
  "role": "store_manager",
  "store_id": "110e8400-e29b-41d4-a716-446655440000",
  "is_active": true,
  "created_at": "2026-02-22T09:00:00+09:00"
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 409 | `RESOURCE_ALREADY_EXISTS` | 이메일 중복 |
| 422 | `VALIDATION_ERROR` | 이메일 형식 오류, 비밀번호 정책 미충족 |
| 400 | `BUSINESS_RULE_VIOLATION` | `store_manager` 역할인데 `store_id` 미제공 |

**비즈니스 규칙**:
- 비밀번호는 bcrypt로 해시하여 저장한다.
- `store_manager` 역할은 반드시 `store_id`를 지정해야 한다.
- `admin` 역할은 `store_id`를 지정하지 않는다 (전체 매장 접근).
- 이메일 형식은 DB CHECK 제약(`~*` 정규식)과 Pydantic 검증으로 이중 검증한다.

---

### 11.3 PUT /api/v1/users/{id}

**설명**: 사용자 정보를 수정한다.

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 사용자 ID |

**Request Body** (모든 필드 선택):

| 필드 | 타입 | 필수 | 제약 | 설명 |
|------|------|:----:|------|------|
| `email` | string | X | 이메일 형식, 고유 | 이메일 |
| `password` | string | X | 최소 8자 | 비밀번호 (변경 시) |
| `full_name` | string | X | 최대 100자 | 이름 |
| `role` | string | X | `admin`, `store_manager`, `viewer` | 역할 |
| `store_id` | UUID | X | - | 소속 매장 |
| `is_active` | boolean | X | - | 활성 상태 |

**Response 200**: 수정된 사용자 정보 (비밀번호 제외)

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 사용자 미존재 |
| 409 | `RESOURCE_ALREADY_EXISTS` | 변경 이메일 중복 |
| 400 | `BUSINESS_RULE_VIOLATION` | 마지막 admin 계정의 역할 변경 시도 |

**비즈니스 규칙**:
- 마지막 `admin` 계정의 역할을 변경하거나 비활성화할 수 없다.
- `password` 필드가 포함된 경우에만 비밀번호를 변경한다.
- 자기 자신의 `role`은 변경할 수 없다 (다른 admin이 변경해야 함).

---

### 11.4 DELETE /api/v1/users/{id}

**설명**: 사용자를 삭제한다 (소프트 삭제: `is_active = false`).

**인증**: Bearer Token (admin)

**Path Parameters**:

| 파라미터 | 타입 | 설명 |
|---------|------|------|
| `id` | UUID | 사용자 ID |

**Response 200**:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "is_active": false,
  "message": "사용자가 비활성화 되었습니다."
}
```

**에러 응답**:

| 상태 | 에러 코드 | 조건 |
|:----:|-----------|------|
| 404 | `RESOURCE_NOT_FOUND` | 사용자 미존재 |
| 400 | `BUSINESS_RULE_VIOLATION` | 자기 자신 삭제 시도, 마지막 admin 삭제 시도 |

---

## 12. 대시보드 통계 API (Dashboard)

### 12.1 GET /api/v1/dashboard/overview

**설명**: 전체 요약 통계를 반환한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 설명 |
|---------|------|--------|------|
| `store_id` | UUID | - | 특정 매장만 필터 (store_manager는 자동 적용) |

**Response 200**:

```json
{
  "today": {
    "session_count": 45,
    "event_count": 580,
    "avg_fps": 25.8,
    "avg_confidence": 0.84,
    "unique_garments_tried": 12
  },
  "totals": {
    "store_count": 5,
    "device_count": 12,
    "garment_count": 48,
    "active_garment_count": 35
  },
  "active_now": {
    "online_devices": 8,
    "active_sessions": 3
  },
  "generated_at": "2026-02-22T14:30:00+09:00"
}
```

**비즈니스 규칙**:
- `store_manager`는 자동으로 소속 매장 기준으로 필터링된다.
- `today`는 서버 타임존 기준 00:00 ~ 현재 시각 범위다.
- 통계 데이터는 Redis에 60초 TTL로 캐시한다.

---

### 12.2 GET /api/v1/dashboard/sessions/stats

**설명**: 기간별 세션 통계를 반환한다. 차트 데이터용.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `date_from` | string | 7일 전 | ISO 8601 | 시작일 |
| `date_to` | string | 오늘 | ISO 8601 | 종료일 |
| `granularity` | string | `day` | `hour`, `day`, `week`, `month` | 집계 단위 |
| `store_id` | UUID | - | - | 매장 필터 |

**Response 200**:

```json
{
  "stats": [
    {
      "period": "2026-02-21",
      "session_count": 42,
      "event_count": 520,
      "avg_fps": 25.5,
      "avg_p95_latency_ms": 98.3,
      "avg_confidence": 0.83,
      "total_duration_seconds": 37800
    },
    {
      "period": "2026-02-22",
      "session_count": 45,
      "event_count": 580,
      "avg_fps": 25.8,
      "avg_p95_latency_ms": 95.2,
      "avg_confidence": 0.84,
      "total_duration_seconds": 40500
    }
  ],
  "summary": {
    "total_sessions": 87,
    "total_events": 1100,
    "avg_fps": 25.65,
    "avg_session_duration_seconds": 450
  }
}
```

**비즈니스 규칙**:
- `date_from`과 `date_to` 간격은 최대 90일로 제한한다.
- `granularity = hour`는 최대 7일 범위에서만 허용한다.
- Window Function을 활용하여 효율적으로 집계한다.

---

### 12.3 GET /api/v1/dashboard/garments/popular

**설명**: 인기 의류 순위를 반환한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `date_from` | string | 7일 전 | ISO 8601 | 시작일 |
| `date_to` | string | 오늘 | ISO 8601 | 종료일 |
| `limit` | integer | `10` | 1 ~ 50 | 순위 수 |
| `store_id` | UUID | - | - | 매장 필터 |

**Response 200**:

```json
{
  "rankings": [
    {
      "rank": 1,
      "garment_id": "550e8400-e29b-41d4-a716-446655440000",
      "sku_code": "TSHIRT-001",
      "brand": "UNIQLO",
      "category": "tshirt",
      "try_count": 156,
      "unique_sessions": 89,
      "most_selected_size": "M",
      "avg_fit_class": "regular",
      "avg_confidence": 0.85,
      "size_distribution": {
        "S": 23,
        "M": 78,
        "L": 42,
        "XL": 13
      }
    },
    {
      "rank": 2,
      "garment_id": "550e8400-e29b-41d4-a716-446655440001",
      "sku_code": "SHIRT-001",
      "brand": "ZARA",
      "category": "shirt",
      "try_count": 134,
      "unique_sessions": 76,
      "most_selected_size": "L",
      "avg_fit_class": "regular",
      "avg_confidence": 0.82,
      "size_distribution": {
        "S": 15,
        "M": 45,
        "L": 52,
        "XL": 22
      }
    }
  ]
}
```

**비즈니스 규칙**:
- `try_count`는 `fitting_events` 테이블에서 해당 의류의 이벤트 수를 집계한 값이다.
- `unique_sessions`는 해당 의류를 시도한 고유 세션 수다.
- `most_selected_size`는 가장 많이 선택된 사이즈다 (MODE).
- `avg_fit_class`는 가장 빈번한 핏 클래스다.

---

### 12.4 GET /api/v1/dashboard/performance

**설명**: 파이프라인 성능 지표를 반환한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Query Parameters**:

| 파라미터 | 타입 | 기본값 | 제약 | 설명 |
|---------|------|--------|------|------|
| `store_id` | UUID | - | - | 매장 필터 |
| `device_id` | UUID | - | - | 디바이스 필터 |
| `date_from` | string | 오늘 | ISO 8601 | 시작일 |
| `date_to` | string | 오늘 | ISO 8601 | 종료일 |

**Response 200**:

```json
{
  "performance": {
    "avg_fps": 25.8,
    "min_fps": 18.2,
    "max_fps": 30.0,
    "p50_fps": 26.0,
    "p95_latency_ms": 95.2,
    "p99_latency_ms": 142.8,
    "avg_confidence": 0.84,
    "avg_penetration_ratio": 0.012,
    "error_rate": 0.02,
    "total_errors": 15,
    "uptime_percentage": 99.2
  },
  "devices": [
    {
      "device_id": "220e8400-e29b-41d4-a716-446655440000",
      "device_code": "MIRROR-GN-001",
      "status": "online",
      "gpu_temperature": 72.5,
      "gpu_utilization": 85.0,
      "vram_used_mb": 2550,
      "current_fps": 26.5,
      "last_heartbeat": "2026-02-22T14:29:00+09:00"
    }
  ],
  "kpi_status": {
    "fps_target": 24,
    "fps_met": true,
    "latency_target_ms": 120,
    "latency_met": true,
    "uptime_target": 99.0,
    "uptime_met": true
  }
}
```

**비즈니스 규칙**:
- KPI 목표값은 `plan.md`의 Phase A 목표와 일치한다 (평균 24fps, p95 120ms, 가동률 99%).
- 디바이스 실시간 메트릭은 하트비트 데이터에서 가져온다.
- `penetration_ratio`는 피팅 이벤트의 평균 관통 비율이다 (목표: 1.5% 이하).

---

## 13. 시스템 API (System)

### 13.1 GET /api/v1/health

**설명**: 기본 헬스체크. 서버 동작 여부만 확인한다.

**인증**: 불필요

**Response 200**:

```json
{
  "status": "ok",
  "version": "0.1.0",
  "timestamp": "2026-02-22T14:30:00+09:00"
}
```

**사용 예시**:

```bash
curl http://localhost:8000/api/v1/health
```

**비즈니스 규칙**:
- 서버가 응답 가능한 상태이면 항상 200을 반환한다.
- 로드밸런서 및 Docker 헬스체크에 사용한다.

---

### 13.2 GET /api/v1/health/detailed

**설명**: 상세 헬스체크. DB, Redis 등 외부 의존성의 연결 상태를 확인한다.

**인증**: Bearer Token (admin, store_manager, viewer)

**Response 200**:

```json
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2026-02-22T14:30:00+09:00",
  "checks": {
    "database": {
      "status": "healthy",
      "latency_ms": 2.3,
      "details": "PostgreSQL 16.2 연결 정상"
    },
    "redis": {
      "status": "healthy",
      "latency_ms": 0.5,
      "details": "Redis 7.2.4 연결 정상"
    },
    "disk": {
      "status": "healthy",
      "used_percent": 45.2,
      "details": "디스크 사용량 정상"
    }
  },
  "uptime_seconds": 86400
}
```

**Response 503** (일부 서비스 장애):

```json
{
  "status": "degraded",
  "version": "0.1.0",
  "timestamp": "2026-02-22T14:30:00+09:00",
  "checks": {
    "database": {
      "status": "healthy",
      "latency_ms": 2.3,
      "details": "PostgreSQL 16.2 연결 정상"
    },
    "redis": {
      "status": "unhealthy",
      "latency_ms": null,
      "details": "Redis 연결 실패: Connection refused"
    },
    "disk": {
      "status": "warning",
      "used_percent": 87.5,
      "details": "디스크 사용량 경고 (85% 초과)"
    }
  },
  "uptime_seconds": 86400
}
```

**비즈니스 규칙**:
- 모든 체크가 `healthy`이면 전체 상태는 `healthy`, HTTP 200.
- 하나라도 `unhealthy`이면 전체 상태는 `degraded`, HTTP 503.
- `warning`은 `healthy`와 동일하게 200을 반환하지만 경고를 표시한다.
- 디스크 사용량 85% 이상이면 `warning`, 95% 이상이면 `unhealthy`.

---

## 14. Rate Limiting 정책

### 14.1 기본 정책

| 구분 | 제한 | 윈도우 | 대상 |
|------|------|--------|------|
| 인증 API | 10회 | 1분 | IP 단위 |
| 일반 API (읽기) | 100회 | 1분 | 사용자 단위 |
| 일반 API (쓰기) | 30회 | 1분 | 사용자 단위 |
| 디바이스 API (하트비트) | 60회 | 1분 | 디바이스 단위 |
| 디바이스 API (이벤트) | 300회 | 1분 | 디바이스 단위 |
| 대시보드 통계 | 30회 | 1분 | 사용자 단위 |

### 14.2 Rate Limit 응답 헤더

```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1740198260
```

### 14.3 Rate Limit 초과 시 응답

**Response 429**:

```json
{
  "detail": "요청 빈도 제한을 초과했습니다. 잠시 후 다시 시도해주세요.",
  "error_code": "RATE_LIMIT_EXCEEDED",
  "field": null
}
```

```
Retry-After: 35
```

### 14.4 구현

Redis의 Sliding Window Counter 알고리즘을 사용한다.

```
키: rate_limit:{user_id}:{endpoint_group}:{window_start}
TTL: 윈도우 크기 + 1초
```

---

## 15. API 버전 관리 전략

### 15.1 버전 체계

- URL 경로 기반: `/api/v1/`, `/api/v2/`
- 현재 버전: `v1`
- 메이저 버전 변경 시에만 URL 경로 변경

### 15.2 하위 호환성 정책

- 기존 필드 삭제 금지 (대신 deprecated 표시)
- 새 필드 추가는 하위 호환 유지 (클라이언트가 무시 가능)
- 필드 타입 변경 시 새 버전 발행

### 15.3 Deprecation 절차

1. 응답 헤더에 `Deprecation: true`, `Sunset: {date}` 추가
2. 최소 3개월 병행 운영
3. `Sunset` 날짜 이후 이전 버전 종료

---

## 16. WebSocket / SSE

### 16.1 SSE (Server-Sent Events) - 대시보드 실시간 갱신

**엔드포인트**: `GET /api/v1/dashboard/stream`

**인증**: Bearer Token (쿼리 파라미터: `?token={access_token}`)

**설명**: 대시보드의 실시간 데이터를 서버에서 클라이언트로 단방향 스트리밍한다.

**이벤트 유형**:

```
event: session_started
data: {"session_id": "...", "store_id": "...", "device_id": "...", "started_at": "..."}

event: session_closed
data: {"session_id": "...", "avg_fps": 26.5, "event_count": 12}

event: device_status_changed
data: {"device_id": "...", "status": "online", "last_heartbeat": "..."}

event: fitting_event
data: {"session_id": "...", "garment_sku": "TSHIRT-001", "fit_class": "regular"}

event: heartbeat
data: {"timestamp": "2026-02-22T14:30:00+09:00"}
```

**연결 예시**:

```javascript
const eventSource = new EventSource(
  '/api/v1/dashboard/stream?token={access_token}'
)

eventSource.addEventListener('session_started', (event) => {
  const data = JSON.parse(event.data)
  console.log('새 세션:', data.session_id)
})

eventSource.addEventListener('fitting_event', (event) => {
  const data = JSON.parse(event.data)
  console.log('피팅 이벤트:', data.garment_sku, data.fit_class)
})
```

**비즈니스 규칙**:
- SSE heartbeat는 30초마다 전송하여 연결 유지를 확인한다.
- `store_manager`는 소속 매장 이벤트만 수신한다.
- 연결 해제 시 자동 재연결을 클라이언트에서 처리한다 (EventSource 기본 동작).
- 최대 동시 SSE 연결: 사용자당 3개.

---

## 17. Redis Pub/Sub 이벤트 형식

### 17.1 개요

파이프라인과 API 서버 간 비동기 이벤트 전달에 Redis Pub/Sub를 사용한다.

```
파이프라인 프로세스 ──(PUBLISH)──→ Redis 채널 ──(SUBSCRIBE)──→ API 서버 (event_consumer)
```

### 17.2 채널 목록

| 채널 | 발행자 | 구독자 | 설명 |
|------|--------|--------|------|
| `fitting:events` | 파이프라인 | API 서버 | 피팅 이벤트 (주요) |
| `fitting:sessions` | 파이프라인 | API 서버 | 세션 시작/종료 |
| `device:metrics` | 파이프라인 | API 서버 | 디바이스 메트릭 |
| `device:heartbeat` | 파이프라인 | API 서버 | 하트비트 |

### 17.3 메시지 형식 (msgpack 직렬화)

#### fitting:events

```json
{
  "type": "fitting_event",
  "version": "1.0",
  "timestamp": "2026-02-22T14:32:15+09:00",
  "payload": {
    "session_id": "880e8400-e29b-41d4-a716-446655440000",
    "garment_id": "550e8400-e29b-41d4-a716-446655440000",
    "selected_size": "M",
    "fit_class": "regular",
    "fit_scores": {
      "chest": 0.52,
      "shoulder": 0.48,
      "waist": 0.55,
      "sleeve": 0.50
    },
    "confidence": 0.87,
    "penetration_ratio": 0.012,
    "current_fps": 26.5
  }
}
```

#### fitting:sessions

```json
{
  "type": "session_started",
  "version": "1.0",
  "timestamp": "2026-02-22T14:30:00+09:00",
  "payload": {
    "session_id": "880e8400-e29b-41d4-a716-446655440000",
    "store_id": "110e8400-e29b-41d4-a716-446655440000",
    "device_id": "220e8400-e29b-41d4-a716-446655440000"
  }
}
```

```json
{
  "type": "session_closed",
  "version": "1.0",
  "timestamp": "2026-02-22T14:45:00+09:00",
  "payload": {
    "session_id": "880e8400-e29b-41d4-a716-446655440000",
    "avg_fps": 26.5,
    "p95_latency_ms": 95.2,
    "error_count": 0,
    "event_count": 12
  }
}
```

#### device:metrics

```json
{
  "type": "device_metrics",
  "version": "1.0",
  "timestamp": "2026-02-22T14:30:00+09:00",
  "payload": {
    "device_id": "220e8400-e29b-41d4-a716-446655440000",
    "gpu_temperature": 72.5,
    "gpu_utilization": 85.0,
    "vram_used_mb": 2550,
    "current_fps": 26.5,
    "qos_level": 0,
    "pipeline_latencies": {
      "capture_ms": 4.2,
      "vision_ms": 9.8,
      "body_ms": 3.5,
      "physics_ms": 5.8,
      "render_ms": 7.2
    }
  }
}
```

### 17.4 이벤트 소비자 처리 규칙

1. **배치 저장**: 이벤트를 버퍼에 모아 10건 또는 1초 간격으로 배치 INSERT한다.
2. **스키마 검증**: msgpack 역직렬화 후 Pydantic 모델로 검증한다. 실패 시 로그 기록 후 폐기.
3. **재연결**: Redis 연결 해제 시 지수 백오프(1초, 2초, 4초, ... 최대 30초)로 재연결한다.
4. **Dead Letter**: 3회 연속 저장 실패한 이벤트는 `fitting:events:dead_letter` 채널에 발행한다.
5. **Prometheus 메트릭**: 처리량, 지연, 실패 수를 메트릭으로 노출한다.

---

> **문서 끝**
>
> 본 명세서는 `docs/TECH_STACK_AND_ARCHITECTURE.md` v2.0, `plan.md` v1.0, `TASKS.md`의 DB 스키마 및 비즈니스 요구사항에 기반하여 작성되었다.
> API 구현 진행에 따라 갱신한다.

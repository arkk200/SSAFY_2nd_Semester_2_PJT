# AutoFit DTO 명세서 (Part 1)

> **문서 버전**: v1.1 | **작성일**: 2026-02-22 | **갱신일**: 2026-02-22
> **작성 기준**: `docs/API_SPECIFICATION.md` v1.0, `docs/ERD.md` v1.1
> **Backend**: FastAPI + Pydantic v2 (Python 3.11+) | **Frontend**: React 18 + TypeScript + Axios + Zod

---

## 목차

1. [공통 규격](#1-공통-규격)
2. [인증 DTO](#2-인증-dto)
3. [의류 DTO](#3-의류-dto)
4. [피팅 세션 DTO](#4-피팅-세션-dto)
5. [피팅 이벤트 DTO](#5-피팅-이벤트-dto)
6. [매장/디바이스 DTO](#6-매장디바이스-dto)
7. [사용자 관리 DTO](#7-사용자-관리-dto)
8. [대시보드 DTO](#8-대시보드-dto)
9. [Redis Pub/Sub 이벤트 DTO](#9-redis-pubsub-이벤트-dto)
10. [시스템 DTO](#10-시스템-dto)
11. [DTO 관계 다이어그램](#11-dto-관계-다이어그램)
12. [프론트엔드 API 클라이언트 구조](#12-프론트엔드-api-클라이언트-구조)
13. [Zod 스키마 예시](#13-zod-스키마-예시)

---

## 1. 공통 규격

### 1.1 공통 타입 정의

| 타입 | Python | TypeScript | 전송 형식 |
|------|--------|------------|----------|
| UUID | `uuid.UUID` | `string` | `"550e8400-e29b-41d4-a716-446655440000"` |
| DateTime | `datetime` | `string` | ISO 8601 UTC `"2026-02-22T09:00:00Z"` |
| Decimal | `Decimal` | `number` | 숫자 전송 `42.50` (Pydantic `mode="json"` 시 float 직렬화) |

> **참고**: 내부 Python 연산에서는 `Decimal` 타입을 사용하여 정밀도를 보장하지만, JSON 직렬화 시 `float`(number)로 전송한다. 프론트엔드에서 금액 등 높은 정밀도가 필요한 경우 문자열로 전환할 수 있으나, 현 프로젝트의 치수/물성값은 number 전송이 충분하다.

### 1.2 페이징 규격

> API 명세서의 offset/limit 방식과 일치한다.

```python
class PaginatedResponse(BaseModel, Generic[T]):
    """페이지네이션 응답 공통 래퍼"""
    items: list[T]
    total: int = Field(ge=0)
    offset: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    has_next: bool
```

```typescript
interface PaginatedResponse<T> {
  items: T[];
  total: number;
  offset: number;
  limit: number;
  has_next: boolean;
}
```

### 1.3 에러 응답

```python
class ErrorResponse(BaseModel):
    """공통 에러 응답"""
    detail: str
    error_code: str | None = None
    field: str | None = None
```

```typescript
interface ErrorResponse {
  detail: string;
  error_code?: string;
  field?: string;
}
```

### 1.4 에러 코드 Enum

| 코드 | HTTP | 설명 |
|------|:----:|------|
| `AUTH_TOKEN_MISSING` | 401 | Authorization 헤더 없음 |
| `AUTH_TOKEN_EXPIRED` | 401 | 토큰 만료 |
| `AUTH_TOKEN_INVALID` | 401 | 토큰 디코딩/검증 실패 |
| `AUTH_CREDENTIALS_INVALID` | 401 | 이메일/비밀번호 불일치 |
| `AUTH_ACCOUNT_INACTIVE` | 403 | 비활성 계정 |
| `AUTH_PERMISSION_DENIED` | 403 | 역할 권한 부족 |
| `RESOURCE_NOT_FOUND` | 404 | 리소스 미존재 |
| `RESOURCE_ALREADY_EXISTS` | 409 | 고유 필드 중복 |
| `VALIDATION_ERROR` | 422 | 입력 데이터 유효성 실패 |
| `BUSINESS_RULE_VIOLATION` | 400 | 비즈니스 규칙 위반 |
| `RATE_LIMIT_EXCEEDED` | 429 | 요청 빈도 초과 |
| `INTERNAL_SERVER_ERROR` | 500 | 내부 서버 오류 |

### 1.5 공통 Pydantic BaseModel 설정

```python
class AutoFitBaseModel(BaseModel):
    """프로젝트 전체 Pydantic 기본 모델"""
    model_config = ConfigDict(
        from_attributes=True,       # ORM → Pydantic 변환 허용
        populate_by_name=True,      # alias와 필드명 모두 허용
        str_strip_whitespace=True,  # 문자열 양쪽 공백 자동 제거
        use_enum_values=True,       # Enum 값을 원시 타입으로 직렬화
    )
```

---

## 2. 인증 DTO

### 2.1 LoginRequest

```python
class LoginRequest(AutoFitBaseModel):
    """로그인 요청"""
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)
```

```typescript
interface LoginRequest { email: string; password: string; }
```

| 필드 | Python | TS | 필수 | 제약조건 |
|------|--------|-----|:----:|---------|
| `email` | `EmailStr` | `string` | O | 이메일 형식, max 255자 |
| `password` | `str` | `string` | O | 8~128자 |

### 2.2 LoginResponse

```python
class LoginResponse(AutoFitBaseModel):
    """로그인 응답 - JWT 토큰 쌍"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # 초 단위
```

```typescript
interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in: number;
}
```

**응답 예시**: `{"access_token":"eyJ...","refresh_token":"eyJ...","token_type":"bearer","expires_in":1800}`

### 2.3 TokenRefreshRequest / TokenRefreshResponse

```python
class TokenRefreshRequest(AutoFitBaseModel):
    refresh_token: str

class TokenRefreshResponse(AutoFitBaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
```

```typescript
interface TokenRefreshRequest { refresh_token: string; }
interface TokenRefreshResponse {
  access_token: string; refresh_token: string;
  token_type: "bearer"; expires_in: number;
}
```

### 2.4 LogoutResponse

```python
class LogoutResponse(AutoFitBaseModel):
    """로그아웃 응답"""
    message: str
```

```typescript
interface LogoutResponse { message: string; }
```

**응답 예시**: `{"message":"로그아웃 되었습니다."}`

### 2.5 UserProfile

```python
class UserProfile(AutoFitBaseModel):
    """인증된 사용자 프로필 (GET /auth/me)"""
    id: UUID
    email: str
    full_name: str
    role: Literal["admin", "store_manager", "viewer"]
    store_id: UUID | None = None
    is_active: bool
    created_at: datetime
```

```typescript
type UserRole = "admin" | "store_manager" | "viewer";

interface UserProfile {
  id: string; email: string; full_name: string;
  role: UserRole; store_id: string | null;
  is_active: boolean; created_at: string;
}
```

---

## 3. 의류 DTO

### 3.1 Enum / Literal 정의

```python
GarmentCategory = Literal["tshirt", "shirt", "jacket", "pants"]
GarmentStatus = Literal["draft", "active", "inactive"]
SizeLabel = Literal["XS", "S", "M", "L", "XL", "XXL"]
MaterialGroup = Literal["knit", "cotton_woven", "stretch_blend", "default"]
QualityGrade = Literal["A", "B", "C"]
```

```typescript
type GarmentCategory = "tshirt" | "shirt" | "jacket" | "pants";
type GarmentStatus = "draft" | "active" | "inactive";
type SizeLabel = "XS" | "S" | "M" | "L" | "XL" | "XXL";
type MaterialGroup = "knit" | "cotton_woven" | "stretch_blend" | "default";
type QualityGrade = "A" | "B" | "C";
```

### 3.2 GarmentSizeDTO / GarmentSizeInput

```python
class GarmentSizeDTO(AutoFitBaseModel):
    """의류 사이즈 치수 응답"""
    id: UUID
    size_label: SizeLabel
    chest_cm: Decimal
    shoulder_cm: Decimal
    waist_cm: Decimal
    sleeve_cm: Decimal
    length_cm: Decimal

class GarmentSizeInput(AutoFitBaseModel):
    """의류 사이즈 치수 입력 (id 없음, 모든 치수 >0)"""
    size_label: SizeLabel
    chest_cm: Decimal = Field(gt=0)
    shoulder_cm: Decimal = Field(gt=0)
    waist_cm: Decimal = Field(gt=0)
    sleeve_cm: Decimal = Field(gt=0)
    length_cm: Decimal = Field(gt=0)
```

```typescript
interface GarmentSizeDTO {
  id: string; size_label: SizeLabel;
  chest_cm: number; shoulder_cm: number; waist_cm: number;
  sleeve_cm: number; length_cm: number;
}
interface GarmentSizeInput {
  size_label: SizeLabel;
  chest_cm: number; shoulder_cm: number; waist_cm: number;
  sleeve_cm: number; length_cm: number;
}
```

### 3.3 GarmentMaterialDTO / GarmentMaterialInput

```python
class GarmentMaterialDTO(AutoFitBaseModel):
    """의류 재질 물성 응답"""
    id: UUID
    material_group: MaterialGroup
    stretch_warp: Decimal = Field(ge=0, le=1)   # 경사 신축률
    stretch_weft: Decimal = Field(ge=0, le=1)   # 위사 신축률
    bending_stiffness: Decimal = Field(gt=0)    # 굽힘 강성
    shear_coeff: Decimal = Field(gt=0)          # 전단 계수
    areal_density: Decimal = Field(gt=0)        # 면적 밀도 (g/m2)
    quality_grade: QualityGrade

class GarmentMaterialInput(AutoFitBaseModel):
    """의류 재질 물성 입력 (id 제외, 동일 필드/제약)"""
    material_group: MaterialGroup
    stretch_warp: Decimal = Field(ge=0, le=1)
    stretch_weft: Decimal = Field(ge=0, le=1)
    bending_stiffness: Decimal = Field(gt=0)
    shear_coeff: Decimal = Field(gt=0)
    areal_density: Decimal = Field(gt=0)
    quality_grade: QualityGrade
```

```typescript
interface GarmentMaterialDTO {
  id: string; material_group: MaterialGroup;
  stretch_warp: number; stretch_weft: number;
  bending_stiffness: number; shear_coeff: number;
  areal_density: number; quality_grade: QualityGrade;
}
// GarmentMaterialInput: id 제외, 나머지 동일
type GarmentMaterialInput = Omit<GarmentMaterialDTO, "id">;
```

### 3.4 GarmentSummary

```python
class GarmentSummary(AutoFitBaseModel):
    """의류 목록 조회 요약 항목"""
    id: UUID
    sku_code: str
    brand: str
    category: GarmentCategory
    name: str
    thumbnail_uri: str | None = None
    status: GarmentStatus
    size_count: int = Field(ge=0)         # 등록된 사이즈 수 (파생 필드)
    material_group: str | None = None     # 재질 그룹 (JOIN 파생 필드)
    created_at: datetime
```

```typescript
interface GarmentSummary {
  id: string; sku_code: string; brand: string;
  category: GarmentCategory; name: string;
  thumbnail_uri: string | null; status: GarmentStatus;
  size_count: number; material_group: string | null;
  created_at: string;
}
```

**GarmentListResponse** = `PaginatedResponse[GarmentSummary]`

### 3.5 GarmentDetailResponse

```python
class GarmentDetailResponse(AutoFitBaseModel):
    """의류 상세 응답"""
    id: UUID
    sku_code: str
    brand: str
    category: GarmentCategory
    name: str
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None
    status: GarmentStatus
    sizes: list[GarmentSizeDTO]
    material: GarmentMaterialDTO | None = None
    created_at: datetime
    updated_at: datetime
```

```typescript
interface GarmentDetailResponse {
  id: string; sku_code: string; brand: string;
  category: GarmentCategory; name: string;
  description: string | null; texture_uri: string | null;
  mesh_uri: string | null; thumbnail_uri: string | null;
  status: GarmentStatus;
  sizes: GarmentSizeDTO[]; material: GarmentMaterialDTO | null;
  created_at: string; updated_at: string;
}
```

**응답 예시**:

```json
{
  "id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "sku_code": "NK-TS-001",
  "brand": "Nike",
  "category": "tshirt",
  "name": "드라이핏 반팔 티셔츠",
  "description": "통기성이 우수한 드라이핏 소재",
  "texture_uri": "/data/textures/nk-ts-001.png",
  "mesh_uri": "/data/meshes/nk-ts-001.obj",
  "thumbnail_uri": "/data/thumbnails/nk-ts-001.jpg",
  "status": "active",
  "sizes": [{
    "id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
    "size_label": "M",
    "chest_cm": 96.0, "shoulder_cm": 44.0,
    "waist_cm": 88.0, "sleeve_cm": 20.0, "length_cm": 70.0
  }],
  "material": {
    "id": "c3d4e5f6-a7b8-9012-cdef-123456789012",
    "material_group": "stretch_blend",
    "stretch_warp": 0.15, "stretch_weft": 0.20,
    "bending_stiffness": 0.05, "shear_coeff": 0.03,
    "areal_density": 180.0, "quality_grade": "A"
  },
  "created_at": "2026-02-20T09:00:00Z",
  "updated_at": "2026-02-21T14:30:00Z"
}
```

### 3.6 GarmentCreateRequest

```python
class GarmentCreateRequest(AutoFitBaseModel):
    """의류 생성 요청"""
    sku_code: str = Field(min_length=3, max_length=64)    # UNIQUE
    brand: str = Field(min_length=1, max_length=64)
    category: GarmentCategory
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None
    sizes: list[GarmentSizeInput] = Field(min_length=1)   # 최소 1개
    material: GarmentMaterialInput | None = None
```

```typescript
interface GarmentCreateRequest {
  sku_code: string; brand: string;
  category: GarmentCategory; name: string;
  description?: string; texture_uri?: string;
  mesh_uri?: string; thumbnail_uri?: string;
  sizes: GarmentSizeInput[];  // min 1
  material?: GarmentMaterialInput;
}
```

| 필드 | 필수 | 제약조건 | 설명 |
|------|:----:|---------|------|
| `sku_code` | O | 3~64자, UNIQUE | SKU 코드 |
| `brand` | O | 1~64자 | 브랜드명 |
| `category` | O | enum | 카테고리 |
| `name` | O | 1~200자 | 의류명 |
| `sizes` | O | 최소 1개 배열 | 사이즈 목록 |
| `material` | X | - | 재질 물성 |

### 3.7 GarmentUpdateRequest / GarmentStatusUpdateRequest

```python
class GarmentUpdateRequest(AutoFitBaseModel):
    """의류 수정 (부분 업데이트, 모든 필드 선택)"""
    brand: str | None = Field(default=None, min_length=1, max_length=64)
    category: GarmentCategory | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    texture_uri: str | None = None
    mesh_uri: str | None = None
    thumbnail_uri: str | None = None

class GarmentStatusUpdateRequest(AutoFitBaseModel):
    """의류 상태 변경"""
    status: GarmentStatus
```

```typescript
interface GarmentUpdateRequest {
  brand?: string; category?: GarmentCategory; name?: string;
  description?: string; texture_uri?: string;
  mesh_uri?: string; thumbnail_uri?: string;
}
interface GarmentStatusUpdateRequest { status: GarmentStatus; }
```

### 3.8 GarmentDeleteResponse

```python
class GarmentDeleteResponse(AutoFitBaseModel):
    """의류 삭제(비활성화) 응답"""
    id: UUID
    status: GarmentStatus
    message: str
```

```typescript
interface GarmentDeleteResponse { id: string; status: GarmentStatus; message: string; }
```

### 3.9 GarmentStatusUpdateResponse

```python
class GarmentStatusUpdateResponse(AutoFitBaseModel):
    """의류 상태 변경 응답"""
    id: UUID
    status: GarmentStatus
    updated_at: datetime
```

```typescript
interface GarmentStatusUpdateResponse { id: string; status: GarmentStatus; updated_at: string; }
```

### 3.10 GarmentSizesUpdateRequest

```python
class GarmentSizesUpdateRequest(AutoFitBaseModel):
    """의류 사이즈 일괄 교체 요청"""
    sizes: list[GarmentSizeInput] = Field(min_length=1, max_length=6)
```

```typescript
interface GarmentSizesUpdateRequest { sizes: GarmentSizeInput[]; }
```

---

## 4. 피팅 세션 DTO

### 4.1 SessionStartRequest / SessionStartResponse

```python
class SessionStartRequest(AutoFitBaseModel):
    """피팅 세션 시작 요청 (디바이스 인증)"""
    store_id: UUID
    device_id: UUID

class SessionStartResponse(AutoFitBaseModel):
    """피팅 세션 시작 응답"""
    id: UUID
    store_id: UUID
    device_id: UUID
    started_at: datetime
    ended_at: datetime | None = None
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
```

```typescript
interface SessionStartRequest { store_id: string; device_id: string; }
interface SessionStartResponse {
  id: string; store_id: string; device_id: string; started_at: string;
  ended_at: string | null; avg_fps: number | null; p95_latency_ms: number | null;
  error_count: number;
}
```

### 4.2 SessionCloseRequest / SessionCloseResponse

```python
class SessionCloseRequest(AutoFitBaseModel):
    """피팅 세션 종료 요청 (성능 메트릭 포함)"""
    avg_fps: Decimal | None = Field(default=None, ge=0)
    p95_latency_ms: Decimal | None = Field(default=None, ge=0)
    error_count: int | None = Field(default=None, ge=0)

class SessionCloseResponse(AutoFitBaseModel):
    id: UUID
    started_at: datetime
    ended_at: datetime
    duration_seconds: int            # 파생: ended_at - started_at (초)
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    event_count: int = Field(ge=0)   # 파생: 해당 세션의 이벤트 수
```

```typescript
interface SessionCloseRequest {
  avg_fps?: number; p95_latency_ms?: number; error_count?: number;
}
interface SessionCloseResponse {
  id: string; started_at: string; ended_at: string;
  duration_seconds: number;
  avg_fps: number | null; p95_latency_ms: number | null;
  error_count: number; event_count: number;
}
```

### 4.3 SessionSummary

```python
class SessionSummary(AutoFitBaseModel):
    """세션 목록 조회 요약"""
    id: UUID
    store_id: UUID
    store_name: str               # JOIN 파생 필드
    device_id: UUID
    device_code: str              # JOIN 파생 필드
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int | None = None  # 파생: ended_at - started_at (초)
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    event_count: int = Field(ge=0)
```

```typescript
interface SessionSummary {
  id: string; store_id: string; store_name: string;
  device_id: string; device_code: string;
  started_at: string; ended_at: string | null;
  duration_seconds: number | null;
  avg_fps: number | null; p95_latency_ms: number | null;
  error_count: number; event_count: number;
}
```

**SessionListResponse** = `PaginatedResponse[SessionSummary]`

### 4.4 SessionDetailResponse

```python
class SessionDetailResponse(AutoFitBaseModel):
    """세션 상세 응답 (JOIN 필드 포함)"""
    id: UUID
    store_id: UUID
    store_name: str             # JOIN
    device_id: UUID
    device_code: str            # JOIN
    started_at: datetime
    ended_at: datetime | None = None
    duration_seconds: int | None = None  # 파생: ended_at - started_at (초)
    avg_fps: Decimal | None = None
    p95_latency_ms: Decimal | None = None
    error_count: int = 0
    events: list["FittingEventDTO"] = Field(default_factory=list)
```

```typescript
interface SessionDetailResponse {
  id: string; store_id: string; store_name: string;
  device_id: string; device_code: string;
  started_at: string; ended_at: string | null;
  duration_seconds: number | null;
  avg_fps: number | null; p95_latency_ms: number | null;
  error_count: number; events: FittingEventDTO[];
}
```

---

## 5. 피팅 이벤트 DTO

### 5.1 FitScoresDTO / BodyMeasurementsDTO

```python
class FitScoresDTO(AutoFitBaseModel):
    """부위별 핏 점수 (JSONB)"""
    chest: float = Field(ge=0, le=1)
    shoulder: float = Field(ge=0, le=1)
    waist: float = Field(ge=0, le=1)
    sleeve: float = Field(ge=0, le=1)

class BodyMeasurementsDTO(AutoFitBaseModel):
    """신체 측정값 (JSONB)"""
    height_cm: float = Field(gt=0)
    shoulder_cm: float = Field(gt=0)
    chest_cm: float = Field(gt=0)
    waist_cm: float = Field(gt=0)
    hip_cm: float = Field(gt=0)
    sleeve_cm: float = Field(gt=0)
    inseam_cm: float | None = Field(default=None, gt=0)
    torso_cm: float | None = Field(default=None, gt=0)
```

```typescript
interface FitScoresDTO {
  chest: number; shoulder: number; waist: number; sleeve: number; // 각 0~1
}
interface BodyMeasurementsDTO {
  height_cm: number; shoulder_cm: number; chest_cm: number;
  waist_cm: number; hip_cm: number; sleeve_cm: number;
  inseam_cm?: number; torso_cm?: number;
}
```

### 5.2 FittingEventCreateRequest

```python
FitClass = Literal["tight", "slim", "regular", "relaxed", "oversized"]

class FittingEventCreateRequest(AutoFitBaseModel):
    """피팅 이벤트 생성 요청"""
    session_id: UUID
    garment_id: UUID
    selected_size: SizeLabel
    fit_class: FitClass
    fit_scores: FitScoresDTO
    body_measurements: BodyMeasurementsDTO | None = None
    confidence: float = Field(ge=0, le=1)
    recommendation: SizeLabel | None = None
```

```typescript
type FitClass = "tight" | "slim" | "regular" | "relaxed" | "oversized";

interface FittingEventCreateRequest {
  session_id: string; garment_id: string;
  selected_size: SizeLabel; fit_class: FitClass;
  fit_scores: FitScoresDTO;
  body_measurements?: BodyMeasurementsDTO;
  confidence: number; recommendation?: SizeLabel;
}
```

| 필드 | 필수 | 제약조건 | 설명 |
|------|:----:|---------|------|
| `session_id` | O | FK | 세션 ID |
| `garment_id` | O | FK | 의류 ID |
| `selected_size` | O | enum | 선택된 사이즈 |
| `fit_class` | O | enum | 핏 클래스 |
| `fit_scores` | O | 각 0~1 | 부위별 핏 점수 |
| `body_measurements` | X | 각 >0 | 신체 측정값 |
| `confidence` | O | 0~1 | 추정 신뢰도 |
| `recommendation` | X | enum | 추천 사이즈 |

**요청 예시**:

```json
{
  "session_id": "f6a7b8c9-d0e1-2345-f012-3456789abcde",
  "garment_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "selected_size": "M",
  "fit_class": "regular",
  "fit_scores": { "chest": 0.92, "shoulder": 0.88, "waist": 0.85, "sleeve": 0.90 },
  "body_measurements": {
    "height_cm": 175.0, "shoulder_cm": 44.5, "chest_cm": 95.0,
    "waist_cm": 82.0, "hip_cm": 96.0, "sleeve_cm": 62.0
  },
  "confidence": 0.91,
  "recommendation": "M"
}
```

### 5.3 FittingEventBatchRequest

```python
class FittingEventBatchRequest(AutoFitBaseModel):
    """피팅 이벤트 일괄 생성 (최대 50개)"""
    events: list[FittingEventCreateRequest] = Field(min_length=1, max_length=50)
```

```typescript
interface FittingEventBatchRequest {
  events: FittingEventCreateRequest[];  // 1~50개
}
```

### 5.4 FittingEventDTO

```python
class FittingEventDTO(AutoFitBaseModel):
    """피팅 이벤트 응답"""
    id: UUID
    session_id: UUID
    garment_id: UUID
    garment_name: str | None = None   # JOIN
    garment_sku: str | None = None    # JOIN (의류 SKU 코드)
    garment_brand: str | None = None  # JOIN (의류 브랜드명)
    selected_size: SizeLabel
    fit_class: FitClass
    fit_scores: FitScoresDTO
    body_measurements: BodyMeasurementsDTO | None = None
    confidence: float
    recommendation: SizeLabel | None = None
    timestamp: datetime
```

```typescript
interface FittingEventDTO {
  id: string; session_id: string; garment_id: string;
  garment_name: string | null; garment_sku: string | null;
  garment_brand: string | null; selected_size: SizeLabel;
  fit_class: FitClass; fit_scores: FitScoresDTO;
  body_measurements: BodyMeasurementsDTO | null;
  confidence: number; recommendation: SizeLabel | null;
  timestamp: string;
}
```

### 5.5 FittingEventBatchResponse

```python
class FittingEventBatchResultItem(AutoFitBaseModel):
    """배치 이벤트 개별 결과"""
    id: UUID
    status: Literal["created", "failed"]

class FittingEventBatchResponse(AutoFitBaseModel):
    """피팅 이벤트 배치 생성 응답"""
    created_count: int = Field(ge=0)
    failed_count: int = Field(ge=0)
    events: list[FittingEventBatchResultItem]
```

```typescript
interface FittingEventBatchResultItem { id: string; status: "created" | "failed"; }
interface FittingEventBatchResponse {
  created_count: number; failed_count: number;
  events: FittingEventBatchResultItem[];
}
```

**응답 예시**:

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

---

## 6. 매장/디바이스 DTO

### 6.1 StoreDTO / StoreCreateRequest / StoreUpdateRequest

```python
StoreStatus = Literal["active", "inactive", "maintenance"]

class StoreDTO(AutoFitBaseModel):
    """매장 목록 항목"""
    id: UUID
    name: str
    location: str | None = None
    status: StoreStatus
    device_count: int = Field(ge=0)
    active_session_count: int = Field(ge=0)  # 파생: 현재 진행 중인 세션 수
    created_at: datetime
    updated_at: datetime

class StoreCreateRequest(AutoFitBaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    status: StoreStatus | None = None  # 기본값: 'active'

class StoreUpdateRequest(AutoFitBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = None
    status: StoreStatus | None = None
```

```typescript
type StoreStatus = "active" | "inactive" | "maintenance";

interface StoreDTO {
  id: string; name: string; location: string | null;
  status: StoreStatus; device_count: number;
  active_session_count: number;
  created_at: string; updated_at: string;
}
interface StoreCreateRequest { name: string; location?: string; status?: StoreStatus; }
interface StoreUpdateRequest { name?: string; location?: string; status?: StoreStatus; }
```

### 6.2 StoreDetailResponse

```python
class StoreStatsDTO(AutoFitBaseModel):
    """매장 통계 요약"""
    total_sessions: int = Field(ge=0)
    total_events: int = Field(ge=0)
    avg_fps_7d: float | None = None
    active_sessions: int = Field(ge=0)

class StoreDetailResponse(AutoFitBaseModel):
    """매장 상세 (디바이스 목록 + 통계 포함)"""
    id: UUID
    name: str
    location: str | None = None
    status: StoreStatus
    devices: list["DeviceDTO"] = Field(default_factory=list)
    stats: StoreStatsDTO | None = None
    created_at: datetime
    updated_at: datetime
```

```typescript
interface StoreStatsDTO {
  total_sessions: number; total_events: number;
  avg_fps_7d: number | null; active_sessions: number;
}
interface StoreDetailResponse {
  id: string; name: string; location: string | null;
  status: StoreStatus; devices: DeviceDTO[];
  stats: StoreStatsDTO | null;
  created_at: string; updated_at: string;
}
```

### 6.3 DeviceDTO / DeviceCreateRequest / DeviceUpdateRequest

```python
DeviceStatus = Literal["online", "offline", "error"]

class DeviceDTO(AutoFitBaseModel):
    id: UUID
    store_id: UUID
    device_code: str
    gpu_model: str | None = None
    status: DeviceStatus
    last_heartbeat: datetime | None = None
    created_at: datetime
    has_active_session: bool = False  # 파생: 활성 세션 존재 여부

class DeviceCreateRequest(AutoFitBaseModel):
    device_code: str = Field(min_length=1, max_length=32)  # UNIQUE
    gpu_model: str | None = Field(default=None, max_length=64)

class DeviceUpdateRequest(AutoFitBaseModel):
    device_code: str | None = Field(default=None, min_length=1, max_length=32)
    gpu_model: str | None = None
    status: DeviceStatus | None = None
```

```typescript
type DeviceStatus = "online" | "offline" | "error";

interface DeviceDTO {
  id: string; store_id: string; device_code: string;
  gpu_model: string | null; status: DeviceStatus;
  last_heartbeat: string | null; created_at: string;
  has_active_session: boolean;
}
interface DeviceCreateRequest { device_code: string; gpu_model?: string; }
interface DeviceUpdateRequest { device_code?: string; gpu_model?: string; status?: DeviceStatus; }
```

### 6.4 DeviceCreateResponse

```python
class DeviceCreateResponse(AutoFitBaseModel):
    """디바이스 생성 응답 (API 키 포함, 1회만 반환)"""
    id: UUID
    store_id: UUID
    device_code: str
    gpu_model: str | None = None
    status: DeviceStatus
    api_key: str              # 생성 시 1회만 반환, 이후 조회 불가
    last_heartbeat: datetime | None = None
    created_at: datetime
```

```typescript
interface DeviceCreateResponse {
  id: string; store_id: string; device_code: string;
  gpu_model: string | null; status: DeviceStatus;
  api_key: string;
  last_heartbeat: string | null; created_at: string;
}
```

### 6.5 DeviceHeartbeatRequest

```python
class DeviceHeartbeatRequest(AutoFitBaseModel):
    """디바이스 하트비트 요청 (API 10.4 명세와 일치)"""
    gpu_temperature: float | None = Field(default=None, ge=0, le=150)  # GPU 온도 (섭씨)
    gpu_utilization: float | None = Field(default=None, ge=0, le=100)  # GPU 사용률 (%)
    vram_used_mb: int | None = Field(default=None, ge=0)               # VRAM 사용량 (MB)
    current_fps: float | None = Field(default=None, ge=0)              # 현재 FPS

class DeviceHeartbeatResponse(AutoFitBaseModel):
    """디바이스 하트비트 응답"""
    id: UUID
    status: DeviceStatus
    last_heartbeat: datetime
```

```typescript
interface DeviceHeartbeatRequest {
  gpu_temperature?: number; gpu_utilization?: number;
  vram_used_mb?: number; current_fps?: number;
}
interface DeviceHeartbeatResponse {
  id: string; status: DeviceStatus; last_heartbeat: string;
}
```

**요청 예시**:

```json
{
  "gpu_temperature": 72.5,
  "gpu_utilization": 85.0,
  "vram_used_mb": 2550,
  "current_fps": 26.5
}
```

---

## 7. 사용자 관리 DTO

### 7.1 UserDTO

```python
class UserDTO(AutoFitBaseModel):
    id: UUID
    email: str
    full_name: str
    role: Literal["admin", "store_manager", "viewer"]
    store_id: UUID | None = None
    store_name: str | None = None   # JOIN
    is_active: bool
    created_at: datetime
```

```typescript
interface UserDTO {
  id: string; email: string; full_name: string;
  role: UserRole; store_id: string | null;
  store_name: string | null; is_active: boolean; created_at: string;
}
```

### 7.2 UserCreateRequest / UserUpdateRequest

```python
class UserCreateRequest(AutoFitBaseModel):
    email: EmailStr = Field(max_length=255)       # UNIQUE
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=100)
    role: Literal["admin", "store_manager", "viewer"]
    store_id: UUID | None = None

class UserUpdateRequest(AutoFitBaseModel):
    email: EmailStr | None = Field(default=None, max_length=255)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    role: Literal["admin", "store_manager", "viewer"] | None = None
    store_id: UUID | None = None
    is_active: bool | None = None
```

```typescript
interface UserCreateRequest {
  email: string; password: string; full_name: string;
  role: UserRole; store_id?: string;
}
interface UserUpdateRequest {
  email?: string; password?: string;
  full_name?: string; role?: UserRole;
  store_id?: string; is_active?: boolean;
}
```

| 필드 | 필수(생성) | 제약조건 | 설명 |
|------|:---------:|---------|------|
| `email` | O | 이메일, UNIQUE, max 255자 | 이메일 |
| `password` | O | 8~128자 | 비밀번호 (해시 저장) |
| `full_name` | O | 1~100자 | 이름 |
| `role` | O | enum | 역할 |
| `store_id` | X | FK → stores | 소속 매장 ID |

### 7.3 UserDeleteResponse

```python
class UserDeleteResponse(AutoFitBaseModel):
    """사용자 삭제(비활성화) 응답"""
    id: UUID
    is_active: bool
    message: str
```

```typescript
interface UserDeleteResponse { id: string; is_active: boolean; message: string; }
```

---

## 8. 대시보드 DTO

### 8.1 DashboardOverview

```python
class DashboardTodayDTO(AutoFitBaseModel):
    """오늘 실적 통계"""
    session_count: int = Field(ge=0)
    event_count: int = Field(ge=0)
    avg_fps: float | None = None
    avg_confidence: float | None = None
    unique_garments_tried: int = Field(ge=0)

class DashboardTotalsDTO(AutoFitBaseModel):
    """전체 집계"""
    store_count: int = Field(ge=0)
    device_count: int = Field(ge=0)
    garment_count: int = Field(ge=0)
    active_garment_count: int = Field(ge=0)

class DashboardActiveNowDTO(AutoFitBaseModel):
    """현재 실시간 활성 상태"""
    online_devices: int = Field(ge=0)
    active_sessions: int = Field(ge=0)

class DashboardOverview(AutoFitBaseModel):
    """대시보드 메인 개요"""
    today: DashboardTodayDTO
    totals: DashboardTotalsDTO
    active_now: DashboardActiveNowDTO
    generated_at: datetime
```

```typescript
interface DashboardTodayDTO {
  session_count: number; event_count: number;
  avg_fps: number | null; avg_confidence: number | null;
  unique_garments_tried: number;
}
interface DashboardTotalsDTO {
  store_count: number; device_count: number;
  garment_count: number; active_garment_count: number;
}
interface DashboardActiveNowDTO {
  online_devices: number; active_sessions: number;
}
interface DashboardOverview {
  today: DashboardTodayDTO;
  totals: DashboardTotalsDTO;
  active_now: DashboardActiveNowDTO;
  generated_at: string;
}
```

**응답 예시**:

```json
{
  "today": {
    "session_count": 45, "event_count": 580,
    "avg_fps": 25.8, "avg_confidence": 0.84, "unique_garments_tried": 12
  },
  "totals": {
    "store_count": 5, "device_count": 12, "garment_count": 48, "active_garment_count": 35
  },
  "active_now": { "online_devices": 8, "active_sessions": 3 },
  "generated_at": "2026-02-22T14:30:00+09:00"
}
```

### 8.2 SessionStatsResponse

```python
class SessionStatsPeriodItem(AutoFitBaseModel):
    """기간별 세션 통계 항목"""
    period: str                         # 기간 라벨 (예: "2026-02-21")
    session_count: int = Field(ge=0)
    event_count: int = Field(ge=0)
    avg_fps: float | None = None
    avg_p95_latency_ms: float | None = None
    avg_confidence: float | None = None
    total_duration_seconds: int = Field(ge=0)

class SessionStatsSummary(AutoFitBaseModel):
    """세션 통계 요약"""
    total_sessions: int = Field(ge=0)
    total_events: int = Field(ge=0)
    avg_fps: float | None = None
    avg_session_duration_seconds: float | None = None

class SessionStatsResponse(AutoFitBaseModel):
    """세션 통계 응답 (API 12.2와 일치)"""
    stats: list[SessionStatsPeriodItem]
    summary: SessionStatsSummary
```

```typescript
interface SessionStatsPeriodItem {
  period: string; session_count: number;
  event_count: number; avg_fps: number | null;
  avg_p95_latency_ms: number | null; avg_confidence: number | null;
  total_duration_seconds: number;
}
interface SessionStatsSummary {
  total_sessions: number; total_events: number;
  avg_fps: number | null; avg_session_duration_seconds: number | null;
}
interface SessionStatsResponse {
  stats: SessionStatsPeriodItem[];
  summary: SessionStatsSummary;
}
```

### 8.3 PopularGarmentResponse

```python
class PopularGarmentItem(AutoFitBaseModel):
    """인기 의류 순위 항목"""
    rank: int = Field(ge=1)
    garment_id: UUID
    sku_code: str
    brand: str
    category: GarmentCategory
    try_count: int = Field(ge=0)
    unique_sessions: int = Field(ge=0)
    most_selected_size: SizeLabel | None = None
    avg_fit_class: str | None = None
    avg_confidence: float | None = Field(default=None, ge=0, le=1)
    size_distribution: dict[str, int] | None = None

class PopularGarmentResponse(AutoFitBaseModel):
    """인기 의류 순위 응답 (API 12.3과 일치)"""
    rankings: list[PopularGarmentItem]
```

```typescript
interface PopularGarmentItem {
  rank: number; garment_id: string; sku_code: string;
  brand: string; category: GarmentCategory;
  try_count: number; unique_sessions: number;
  most_selected_size: SizeLabel | null;
  avg_fit_class: string | null; avg_confidence: number | null;
  size_distribution: Record<string, number> | null;
}
interface PopularGarmentResponse {
  rankings: PopularGarmentItem[];
}
```

### 8.4 PerformanceResponse

```python
class PerformanceSummaryDTO(AutoFitBaseModel):
    """성능 요약 지표"""
    avg_fps: float | None = None
    min_fps: float | None = None
    max_fps: float | None = None
    p50_fps: float | None = None
    p95_latency_ms: float | None = None
    p99_latency_ms: float | None = None
    avg_confidence: float | None = None
    avg_penetration_ratio: float | None = None
    error_rate: float | None = Field(default=None, ge=0, le=100)
    total_errors: int = Field(ge=0)
    uptime_percentage: float | None = Field(default=None, ge=0, le=100)

class PerformanceDeviceDTO(AutoFitBaseModel):
    """개별 디바이스 성능 메트릭"""
    device_id: UUID
    device_code: str
    status: str
    gpu_temperature: float | None = None
    gpu_utilization: float | None = None
    vram_used_mb: int | None = None
    current_fps: float | None = None
    last_heartbeat: datetime | None = None

class PerformanceKpiStatusDTO(AutoFitBaseModel):
    """KPI 달성 상태"""
    fps_target: int
    fps_met: bool
    latency_target_ms: int
    latency_met: bool
    uptime_target: float
    uptime_met: bool

class PerformanceResponse(AutoFitBaseModel):
    """파이프라인 성능 응답 (API 12.4와 일치)"""
    performance: PerformanceSummaryDTO
    devices: list[PerformanceDeviceDTO]
    kpi_status: PerformanceKpiStatusDTO
```

```typescript
interface PerformanceSummaryDTO {
  avg_fps: number | null; min_fps: number | null;
  max_fps: number | null; p50_fps: number | null;
  p95_latency_ms: number | null; p99_latency_ms: number | null;
  avg_confidence: number | null; avg_penetration_ratio: number | null;
  error_rate: number | null; total_errors: number;
  uptime_percentage: number | null;
}
interface PerformanceDeviceDTO {
  device_id: string; device_code: string; status: string;
  gpu_temperature: number | null; gpu_utilization: number | null;
  vram_used_mb: number | null; current_fps: number | null;
  last_heartbeat: string | null;
}
interface PerformanceKpiStatusDTO {
  fps_target: number; fps_met: boolean;
  latency_target_ms: number; latency_met: boolean;
  uptime_target: number; uptime_met: boolean;
}
interface PerformanceResponse {
  performance: PerformanceSummaryDTO;
  devices: PerformanceDeviceDTO[];
  kpi_status: PerformanceKpiStatusDTO;
}
```

---

## 9. Redis Pub/Sub 이벤트 DTO

> 파이프라인 -> API 서버 간 Redis Pub/Sub 채널 이벤트 형식.

### 9.1 FittingEventMessage

```python
class FittingEventPayload(AutoFitBaseModel):
    session_id: str
    garment_id: str
    selected_size: str
    fit_class: str
    fit_scores: dict[str, float]
    confidence: float
    penetration_ratio: float | None = None  # 관통 비율
    current_fps: float | None = None        # 현재 FPS

class FittingEventMessage(AutoFitBaseModel):
    type: Literal["fitting_event"] = "fitting_event"
    version: str = "1.0"
    timestamp: str  # ISO 8601
    payload: FittingEventPayload
```

```typescript
interface FittingEventMessage {
  type: "fitting_event";
  version: string;
  timestamp: string;
  payload: {
    session_id: string; garment_id: string;
    selected_size: string; fit_class: string;
    fit_scores: Record<string, number>; confidence: number;
    penetration_ratio?: number; current_fps?: number;
  };
}
```

### 9.2 SessionEventMessage

```python
class SessionStartPayload(AutoFitBaseModel):
    session_id: str
    store_id: str
    device_id: str

class SessionClosedPayload(AutoFitBaseModel):
    session_id: str
    avg_fps: float | None = None
    p95_latency_ms: float | None = None
    error_count: int = 0
    event_count: int = 0

class SessionEventMessage(AutoFitBaseModel):
    type: Literal["session_started", "session_closed"]
    version: str = "1.0"
    timestamp: str
    payload: SessionStartPayload | SessionClosedPayload
```

```typescript
interface SessionEventMessage {
  type: "session_started" | "session_closed";
  version: string;
  timestamp: string;
  payload: { session_id: string; store_id: string; device_id: string; }
    | { session_id: string; avg_fps?: number; p95_latency_ms?: number; error_count: number; event_count: number; };
}
```

**메시지 예시**:

```json
{
  "type": "fitting_event",
  "version": "1.0",
  "timestamp": "2026-02-22T14:30:00+09:00",
  "payload": {
    "session_id": "f6a7b8c9-d0e1-2345-f012-3456789abcde",
    "garment_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "selected_size": "M", "fit_class": "regular",
    "fit_scores": { "chest": 0.92, "shoulder": 0.88, "waist": 0.85, "sleeve": 0.90 },
    "confidence": 0.91,
    "penetration_ratio": 0.012,
    "current_fps": 26.5
  }
}
```

---

## 10. 시스템 DTO

```python
HealthStatus = Literal["ok", "degraded", "error"]
DetailedHealthStatus = Literal["healthy", "degraded"]
ServiceHealthStatus = Literal["healthy", "unhealthy", "warning"]

class ServiceStatus(AutoFitBaseModel):
    status: ServiceHealthStatus
    latency_ms: float | None = Field(default=None, ge=0)
    details: str | None = None
    used_percent: float | None = None

class HealthResponse(AutoFitBaseModel):
    """GET /health"""
    status: HealthStatus
    version: str
    timestamp: datetime

class DetailedHealthResponse(AutoFitBaseModel):
    """GET /health/detailed"""
    status: DetailedHealthStatus
    version: str
    timestamp: datetime
    checks: dict[str, ServiceStatus]  # "database", "redis", "disk" 등
    uptime_seconds: float = Field(ge=0)
```

```typescript
type HealthStatus = "ok" | "degraded" | "error";
type DetailedHealthStatus = "healthy" | "degraded";
type ServiceHealthStatus = "healthy" | "unhealthy" | "warning";
interface ServiceStatus { status: ServiceHealthStatus; latency_ms: number | null; details?: string; used_percent?: number; }
interface HealthResponse { status: HealthStatus; version: string; timestamp: string; }
interface DetailedHealthResponse {
  status: DetailedHealthStatus; version: string; timestamp: string;
  checks: Record<string, ServiceStatus>; uptime_seconds: number;
}
```

**응답 예시**:

```json
{
  "status": "healthy", "version": "0.1.0", "timestamp": "2026-02-22T14:30:00+09:00",
  "checks": {
    "database": { "status": "healthy", "latency_ms": 2.3, "details": "PostgreSQL 16.2 연결 정상" },
    "redis": { "status": "healthy", "latency_ms": 0.5, "details": "Redis 7.2.4 연결 정상" },
    "disk": { "status": "healthy", "used_percent": 45.2, "details": "디스크 사용량 정상" }
  },
  "uptime_seconds": 86400.5
}
```

---

## 11. DTO 관계 다이어그램

```mermaid
classDiagram
    direction TB

    class PaginatedResponse~T~ {
        +items: T[]
        +total: int
        +offset: int
        +limit: int
        +has_next: bool
    }

    class ErrorResponse {
        +detail: str
        +error_code: str?
        +field: str?
    }

    class LoginRequest { +email +password }
    class LoginResponse { +access_token +refresh_token +token_type +expires_in }
    class UserProfile { +id +email +role +store_id }

    class GarmentSummary { +id +sku_code +brand +category +name +status }
    class GarmentDetailResponse { +id +sizes +material }
    class GarmentCreateRequest { +sku_code +brand +sizes +material }
    class GarmentSizeDTO { +id +size_label +chest_cm }
    class GarmentSizeInput { +size_label +chest_cm }
    class GarmentMaterialDTO { +id +material_group }
    class GarmentMaterialInput { +material_group }

    GarmentDetailResponse *-- GarmentSizeDTO : sizes
    GarmentDetailResponse *-- GarmentMaterialDTO : material
    GarmentCreateRequest *-- GarmentSizeInput : sizes
    GarmentCreateRequest *-- GarmentMaterialInput : material
    PaginatedResponse~GarmentSummary~ *-- GarmentSummary : items

    class SessionDetailResponse { +id +store_name +device_code +events }
    class SessionSummary { +id +event_count }
    class FitScoresDTO { +chest +shoulder +waist +sleeve }
    class BodyMeasurementsDTO { +height_cm +chest_cm }
    class FittingEventCreateRequest { +session_id +garment_id +fit_scores }
    class FittingEventDTO { +id +fit_scores +timestamp }
    class FittingEventBatchRequest { +events }

    SessionDetailResponse *-- FittingEventDTO : events
    PaginatedResponse~SessionSummary~ *-- SessionSummary : items
    FittingEventCreateRequest *-- FitScoresDTO : fit_scores
    FittingEventCreateRequest *-- BodyMeasurementsDTO : body_measurements
    FittingEventDTO *-- FitScoresDTO : fit_scores
    FittingEventBatchRequest *-- FittingEventCreateRequest : events

    class StoreDetailResponse { +id +name +devices }
    class DeviceDTO { +id +device_code +status }
    class DeviceHeartbeatRequest { +gpu_temperature +gpu_utilization +current_fps }
    class DeviceCreateResponse { +id +api_key +device_code }

    StoreDetailResponse *-- DeviceDTO : devices
```

---

## 12. 프론트엔드 API 클라이언트 구조

### 12.1 Axios 인스턴스 + 인터셉터

```typescript
// src/api/client.ts
import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1",
  timeout: 10_000,
  headers: { "Content-Type": "application/json" },
});

// 요청 인터셉터: 액세스 토큰 자동 주입
apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = localStorage.getItem("access_token");
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// 응답 인터셉터: 401 시 토큰 자동 갱신
apiClient.interceptors.response.use(
  (res) => res,
  async (error: AxiosError<ErrorResponse>) => {
    const req = error.config;
    if (!req || !error.response) return Promise.reject(error);

    if (error.response.status === 401 && !req._retry) {
      req._retry = true;
      try {
        const rt = localStorage.getItem("refresh_token");
        const { data } = await axios.post<TokenRefreshResponse>(
          `${apiClient.defaults.baseURL}/auth/refresh`,
          { refresh_token: rt },
        );
        localStorage.setItem("access_token", data.access_token);
        localStorage.setItem("refresh_token", data.refresh_token);
        req.headers.Authorization = `Bearer ${data.access_token}`;
        return apiClient(req);
      } catch {
        localStorage.removeItem("access_token");
        localStorage.removeItem("refresh_token");
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  },
);

export default apiClient;
```

### 12.2 API 모듈 예시

```typescript
// src/api/garments.ts
import apiClient from "./client";

export const garmentApi = {
  list: (params?: { offset?: number; limit?: number; category?: string; search?: string }) =>
    apiClient.get<PaginatedResponse<GarmentSummary>>("/garments", { params }),

  detail: (id: string) =>
    apiClient.get<GarmentDetailResponse>(`/garments/${id}`),

  create: (data: GarmentCreateRequest) =>
    apiClient.post<GarmentDetailResponse>("/garments", data),

  update: (id: string, data: GarmentUpdateRequest) =>
    apiClient.put<GarmentDetailResponse>(`/garments/${id}`, data),

  updateStatus: (id: string, data: GarmentStatusUpdateRequest) =>
    apiClient.patch<GarmentDetailResponse>(`/garments/${id}/status`, data),

  delete: (id: string) => apiClient.delete<void>(`/garments/${id}`),
};
```

---

## 13. Zod 스키마 예시

### 13.1 LoginRequest

```typescript
import { z } from "zod";

export const LoginRequestSchema = z.object({
  email: z.string().email("올바른 이메일 형식을 입력하세요"),
  password: z.string().min(8, "비밀번호는 8자 이상이어야 합니다").max(128),
});
export type LoginRequestForm = z.infer<typeof LoginRequestSchema>;
```

### 13.2 GarmentCreateRequest

```typescript
const SizeLabelSchema = z.enum(["XS", "S", "M", "L", "XL", "XXL"]);

const GarmentSizeInputSchema = z.object({
  size_label: SizeLabelSchema,
  chest_cm: z.number().positive("0보다 커야 합니다"),
  shoulder_cm: z.number().positive("0보다 커야 합니다"),
  waist_cm: z.number().positive("0보다 커야 합니다"),
  sleeve_cm: z.number().positive("0보다 커야 합니다"),
  length_cm: z.number().positive("0보다 커야 합니다"),
});

export const GarmentCreateRequestSchema = z.object({
  sku_code: z.string().min(3).max(64),
  brand: z.string().min(1).max(64),
  category: z.enum(["tshirt", "shirt", "jacket", "pants"]),
  name: z.string().min(1).max(200),
  description: z.string().optional(),
  sizes: z.array(GarmentSizeInputSchema).min(1, "사이즈를 최소 1개 입력하세요"),
  material: z.object({
    material_group: z.enum(["knit", "cotton_woven", "stretch_blend", "default"]),
    stretch_warp: z.number().min(0).max(1), stretch_weft: z.number().min(0).max(1),
    bending_stiffness: z.number().positive(), shear_coeff: z.number().positive(),
    areal_density: z.number().positive(), quality_grade: z.enum(["A", "B", "C"]),
  }).optional(),
});
```

### 13.3 FittingEventCreateRequest

```typescript
const FitScoresSchema = z.object({
  chest: z.number().min(0).max(1),
  shoulder: z.number().min(0).max(1),
  waist: z.number().min(0).max(1),
  sleeve: z.number().min(0).max(1),
});

export const FittingEventCreateRequestSchema = z.object({
  session_id: z.string().uuid(),
  garment_id: z.string().uuid(),
  selected_size: SizeLabelSchema,
  fit_class: z.enum(["tight", "slim", "regular", "relaxed", "oversized"]),
  fit_scores: FitScoresSchema,
  body_measurements: z.object({
    height_cm: z.number().positive(), shoulder_cm: z.number().positive(),
    chest_cm: z.number().positive(), waist_cm: z.number().positive(),
    hip_cm: z.number().positive(), sleeve_cm: z.number().positive(),
    inseam_cm: z.number().positive().optional(),
    torso_cm: z.number().positive().optional(),
  }).optional(),
  confidence: z.number().min(0).max(1),
  recommendation: SizeLabelSchema.optional(),
});
```

### 13.4 ErrorResponse

```typescript
export const ErrorResponseSchema = z.object({
  detail: z.string(),
  error_code: z.string().optional(),
  field: z.string().nullable().optional(),
});
export type ParsedErrorResponse = z.infer<typeof ErrorResponseSchema>;
```

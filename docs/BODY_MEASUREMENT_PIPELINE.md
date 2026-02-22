# AutoFit 신체 측정 파이프라인 설계서

> **문서 버전**: v2.0 (전면 재설계)
> **작성일**: 2026-02-22
> **보완 대상**: `TECH_STACK_AND_ARCHITECTURE.md` §8.2 Body State Estimator, `plan.md` ADR-005
> **핵심 원칙**: 매장 고정 설치 + 완전 자동 측정 + 사용자 입력 제로

---

## 0. 문제 정의

### 0.1 현재 설계의 빈 구멍

`BodyState.measurements`가 `height_cm`, `shoulder_cm`, `chest_cm`, `waist_cm`, `hip_cm`, `sleeve_cm`, `inseam_cm`, `torso_cm`을 출력한다고 명시하지만, **이 cm 값을 어떻게 도출하는지** 알고리즘이 없다.

Fit Engine의 핵심 공식 `ease_r = garment_measure_r(size) - body_measure_r`에서 `body_measure_r`는 실세계 cm 단위여야 한다. 절대 스케일 변환 없이는 Fit Engine이 작동하지 않는다.

### 0.2 제품 맥락에서의 설계 제약

AutoFit은 **매장 고정 설치 스마트 미러**다. 피팅룸에 들어가기 귀찮은 사용자가 거울 앞에 서서 바로 가상피팅을 보는 제품이다.

이 맥락에서 "키를 입력해주세요"는 **제품 가치를 훼손**한다:
- 매장 공용 디스플레이에 자기 키를 타이핑하는 민망함
- 자기 키를 정확히 모르는 사람이 많음
- "walk up and go" 마법이 깨짐
- T-pose 2초가 유일한 사용자 행동이어야 함

**따라서 키 추정은 완전 자동이어야 한다.**

### 0.3 고정 설치가 만드는 기술적 이점

| 조건 | 일반 환경 (어려움) | AutoFit 매장 미러 (쉬움) |
|------|-------------------|----------------------|
| 카메라 위치 | 모름 | **고정. 높이/각도 known** |
| 바닥면 | 매번 검출 필요 | **설치 시 1회 캘리브레이션. 고정값** |
| 사용자 자세 | 앉기/눕기/걷기 | **거울 앞 직립 (T-pose)** |
| 사용자 거리 | 가변 | **~2m 고정 (바닥 마커)** |
| 조명 | 통제 불가 | **매장 실내, 간접 조명 통제 가능** |

**바닥면을 런타임에 RANSAC으로 검출할 필요가 없다.** 설치 시 1회 캘리브레이션으로 바닥면 방정식을 저장하면 된다. 이것이 설계 전체를 단순화한다.

---

## 1. 기술 타당성 근거

### 1.1 D435i 실측 깊이 정확도

| 거리 (mm) | 3D 오차 (mm) | 깊이 오차 (mm) | 비고 |
|-----------|-------------|---------------|------|
| 621 | 1.06 | 0.96 | 실측 |
| 745 | 1.59 | 1.54 | 실측 |
| 848 | 4.01 | 3.90 | 실측 |
| 995 | 10.50 | 10.23 | 실측 |
| 1,151 | 12.42 | 12.05 | 실측 |

> 출처: [RealSense D435i Indoor Accuracy](https://wildboar-dev.github.io/RealSense-Accuracy/) — 640×480, 30fps. 1.15m 이후 데이터는 실측 없음.

**깊이 오차 공식** (Intel 공식):
```
Depth_RMS_Error(mm) = Distance(mm)² × Subpixel_RMS / (Focal_Length × Baseline)
```

2m 거리의 깊이 오차는 공식상 ~20-30mm이나, **실측 데이터가 1.15m까지만 있으므로 2m에서의 정확한 수치는 W2 PoC에서 직접 측정해야 한다.**

### 1.2 키 추정에서 깊이 오차가 미치는 영향

키 추정은 **수직(Y) 좌표** 정확도에 의존한다. Depth 오차는 주로 **Z축(카메라-사용자 거리)**에 발생하므로 Y축에는 간접적으로만 영향을 미친다.

Y축 오차 = Depth 오차 × (v - cy) / fy ≈ Depth 오차 × tan(화각/2)

2m 거리, D435i 수직 FOV 58°에서:
- 프레임 상단/하단 끝: Y 오차 ≈ 30mm × tan(29°) ≈ **17mm**
- 프레임 중앙 근처: Y 오차 ≈ **3-5mm**

T-pose 2초(60프레임) 평균 시 랜덤 노이즈 감소 (단, 상관 노이즈는 2-3배만 감소):
- **실효 Y 오차: ±5-10mm (보수적 추정)**

### 1.3 카메라 배치

D435i 수직 FOV = 58° → 수직 커버리지 = 2 × distance × tan(29°)

| 카메라 거리 | 수직 커버리지 | 키 190cm 전신 촬영 |
|-----------|-------------|-----------------|
| 1.5m | 1.66m | 불가 |
| **2.0m** | **2.22m** | **가능 (여유 32cm)** |
| 2.5m | 2.77m | 충분 |

**권장**: 카메라 2.0m 거리, 높이 0.9-1.0m (허리 높이) 배치.

### 1.4 관련 연구 (AutoFit 조건에 직접 적용 가능한 것만)

| 출처 | 방법 | 정확도 | AutoFit 적용성 |
|------|------|--------|---------------|
| MDPI Applied Sciences (2020) | Mask R-CNN 머리/발 검출 + Depth 3D 변환 | 0.7% 오차 (직립) | **높음** — RGB+Depth, 직립, 고정 카메라 |
| PMC/Sensors 서베이 (2024) | 전체 방법론 리뷰 | Depth 이미지: 1.40cm MAE | **높음** — 통제 환경 기준 |
| SMPL-Anthropometry (GitHub 275★) | SMPL 메쉬 → 16개 인체측정값 | 기하학적 정확 (메쉬 품질 의존) | **높음** — 둘레 치수의 유일한 경로 |
| SHAPY, CVPR 2022 (GitHub 362★) | RGB → SMPL-X + 인체측정 속성 | HBW 벤치마크 SoTA | **중간** — HMR 2.0 대안/보완 가능 |

> 주의: Kinect 기반 논문(Depth2Height CVPR 2020, Azure Kinect 연구 등)은 D435i 스테레오와 센서 특성이 다르므로 정확도 수치를 직접 이식할 수 없다. 참고만.

---

## 2. 설계

### 2.1 전체 구조

```
[설치 시 1회]
  카메라 높이/각도 기록 → 바닥면 방정식 저장 → intrinsics 저장
       └── floor_config.json

[런타임 — 매 사용자]
  RealSense D435i
  ├── RGB Frame ─→ RTMPose (TensorRT) ─→ 2D 키포인트 [K, 3]
  │                                            │
  ├── Depth Frame (aligned to color) ──────────┤
  │                                            ▼
  │                                  Depth Deprojection
  │                              rs2_deproject_pixel_to_point()
  │                                            │
  │                                  3D 키포인트 [K, 3] (미터)
  │                                            │
  │                               ┌────────────┤
  │                               ▼            ▼
  │                          키 추정        선형 치수 산출
  │                     (정수리→바닥면     (어깨/소매/몸통/인심)
  │                      수직 거리)
  │                               │            │
  │                            EMA 안정화       │
  │                               │            │
  │                               ▼            ▼
  │                    ┌──────────────────────────┐
  │                    │ T-pose 캘리브레이션 (2초) │
  │                    │ HMR 2.0 → SMPL β 추출    │
  │                    │ → SMPL-Anthropometry     │
  │                    │ → 둘레 치수 (가슴/허리)   │
  │                    │ → 키 스케일 보정          │
  │                    └──────────────────────────┘
  │                                    │
  │                                    ▼
  │                          BodyState.measurements
  │                    {height_cm, shoulder_cm, chest_cm,
  │                     waist_cm, hip_cm, sleeve_cm,
  │                     inseam_cm, torso_cm, confidence}
```

### 2.2 설계 원칙

1. **완전 자동**: 사용자 입력 제로. T-pose 2초가 유일한 행동
2. **고정 설치 활용**: 바닥면/카메라 파라미터는 설치 시 1회 캘리브레이션
3. **Depth 센서 = 절대 스케일의 유일한 소스**: RGB만으로는 스케일 앰비규이티 해소 불가
4. **보수적 정확도 목표**: 키 ±2-3cm, 사이즈 분류 80%+

---

## 3. 설치 캘리브레이션 (1회)

매장에 미러를 설치할 때 1회 수행. `make calibrate` 명령으로 실행.

```python
import pyrealsense2 as rs
import numpy as np
import json

def run_installation_calibration(
    depth_frames: list,  # 빈 방에서 촬영한 10개 깊이 프레임
    color_intrinsics: rs.intrinsics,
    camera_height_m: float,  # 설치자가 줄자로 측정한 카메라 높이
) -> dict:
    """
    설치 시 1회 실행. 바닥면 방정식과 카메라 파라미터를 저장.

    Returns:
        캘리브레이션 결과 (floor_config.json에 저장)
    """
    # 10프레임 깊이 평균으로 노이즈 감소 (미터 단위 변환)
    avg_depth = np.mean(
        [np.asanyarray(f.get_data()).astype(np.float32) * f.get_units()
         for f in depth_frames],
        axis=0,
    )

    # 프레임 하단 20% 영역에서 바닥 포인트 샘플링
    h, w = avg_depth.shape
    floor_points = []
    for v in range(int(h * 0.8), h):
        for u in range(0, w, 10):  # 10px 간격 샘플링
            d = avg_depth[v, u]
            if 0.5 < d < 4.0:
                point = rs.rs2_deproject_pixel_to_point(
                    color_intrinsics, [u, v], d
                )
                floor_points.append(point)

    floor_points = np.array(floor_points)

    # SVD로 바닥 평면 피팅 (빈 방이므로 아웃라이어 없음)
    centroid = floor_points.mean(axis=0)
    centered = floor_points - centroid
    _, _, vh = np.linalg.svd(centered)
    normal = vh[-1]  # 최소 분산 방향 = 평면 법선

    # 법선이 위를 향하도록 (카메라 좌표계에서 Y가 아래)
    if normal[1] > 0:
        normal = -normal

    d = -np.dot(normal, centroid)

    return {
        "floor_normal": normal.tolist(),
        "floor_d": float(d),
        "camera_height_m": camera_height_m,
        "intrinsics": {
            "fx": color_intrinsics.fx,
            "fy": color_intrinsics.fy,
            "cx": color_intrinsics.ppx,
            "cy": color_intrinsics.ppy,
            "width": color_intrinsics.width,
            "height": color_intrinsics.height,
        },
    }
```

결과: `data/floor_config.json` — 파이프라인 시작 시 로드.

---

## 4. Depth Deprojection (2D → 3D 변환)

RTMPose 2D 키포인트를 RealSense 깊이값과 결합하여 실세계 3D 좌표(미터)를 산출.

```python
import pyrealsense2 as rs
import numpy as np

def deproject_keypoints(
    keypoints_2d: np.ndarray,    # [K, 3] (u, v, confidence)
    depth_frame: rs.depth_frame,
    color_intrinsics: rs.intrinsics,
    confidence_threshold: float = 0.5,
    depth_search_radius: int = 3,
) -> np.ndarray:
    """
    2D 키포인트를 3D 실세계 좌표(미터)로 역투영.

    Returns:
        [K, 4] (X, Y, Z, valid) — valid=1이면 유효
    """
    keypoints_3d = np.zeros((len(keypoints_2d), 4), dtype=np.float32)

    for i, (u, v, conf) in enumerate(keypoints_2d):
        if conf < confidence_threshold:
            continue

        u_int, v_int = int(round(u)), int(round(v))

        # 깊이값 조회 (0이면 주변 탐색)
        depth = depth_frame.get_distance(u_int, v_int)
        if depth <= 0:
            depth = _search_valid_depth(depth_frame, u_int, v_int, depth_search_radius)

        if depth <= 0 or depth > 4.0:
            continue

        point_3d = rs.rs2_deproject_pixel_to_point(
            color_intrinsics, [u, v], depth
        )
        keypoints_3d[i, :3] = point_3d
        keypoints_3d[i, 3] = 1  # 유효

    return keypoints_3d


def _search_valid_depth(
    depth_frame: rs.depth_frame, u: int, v: int, radius: int
) -> float:
    """키포인트 깊이가 0일 때 주변에서 유효 깊이를 중앙값으로 추정."""
    depths = []
    w, h = depth_frame.get_width(), depth_frame.get_height()
    for du in range(-radius, radius + 1):
        for dv in range(-radius, radius + 1):
            nu, nv = u + du, v + dv
            if 0 <= nu < w and 0 <= nv < h:
                d = depth_frame.get_distance(nu, nv)
                if 0 < d < 4.0:
                    depths.append(d)
    return float(np.median(depths)) if depths else 0.0
```

**핵심 주의사항**: `align_to_color()` 후 반드시 **Color Intrinsics**를 사용. Depth Intrinsics를 사용하면 XY 값이 수 cm 어긋남.

> 출처: [Intel RealSense Projection SDK](https://dev.intelrealsense.com/docs/projection-in-intel-realsense-sdk-20)

---

## 5. 키(신장) 추정

### 5.1 알고리즘

고정 설치된 바닥면 방정식을 사용하여, **인물 Depth 실루엣의 최상단 3D 점 → 바닥면 수직 거리 = 키**.

```python
import pyrealsense2 as rs
import numpy as np
from typing import Optional

# COCO 17 키포인트 인덱스
NOSE = 0
LEFT_EYE = 1; RIGHT_EYE = 2

def estimate_height(
    keypoints_3d: np.ndarray,       # [K, 4] Deprojection 출력
    depth_frame_aligned: np.ndarray, # [H, W] 정렬된 깊이맵 (미터)
    color_intrinsics: rs.intrinsics,
    bbox: np.ndarray,               # [4] RTMDet 인물 바운딩 박스 (x1,y1,x2,y2)
    floor_normal: np.ndarray,       # 설치 캘리브레이션에서 로드
    floor_d: float,                 # 설치 캘리브레이션에서 로드
) -> Optional[float]:
    """
    인물 Depth 실루엣의 최상단 점에서 바닥면까지 수직 거리로 키 추정.

    고정 상수 오프셋(12cm) 대신 Depth 실루엣 최상단을 사용하여
    헤어스타일/머리 크기 변동에 강건.

    Args:
        depth_frame_aligned: [H, W] 미터 단위 깊이맵 (align_to_color 후 numpy 변환)

    Returns:
        키 (미터) 또는 None (추정 불가)
    """
    # 인물 바운딩 박스 내에서 유효 깊이가 있는 최상단 행 탐색
    x1, y1, x2, y2 = [int(v) for v in bbox]
    h, w = depth_frame_aligned.shape

    # 바운딩 박스 상단부터 아래로 스캔하며 유효 깊이 행 탐색
    head_top_3d = None
    person_depth_range = _get_person_depth_range(keypoints_3d)
    if person_depth_range is None:
        return None

    depth_min, depth_max = person_depth_range

    for v in range(max(0, y1), min(h, y2)):
        row_depths = []
        for u in range(max(0, x1), min(w, x2)):
            d = depth_frame_aligned[v, u]
            # 사람 깊이 범위 내의 유효 픽셀만 (배경 제외)
            if depth_min - 0.2 < d < depth_max + 0.2:
                row_depths.append((u, v, d))

        if len(row_depths) >= 3:  # 최소 3픽셀 있어야 신뢰
            # 이 행의 중앙 픽셀을 정수리 후보로 사용
            mid_idx = len(row_depths) // 2
            u, v_px, d = row_depths[mid_idx]
            head_top_3d = np.array(
                rs.rs2_deproject_pixel_to_point(color_intrinsics, [u, v_px], d)
            )
            break

    if head_top_3d is None:
        return None

    # 바닥면까지 수직 거리
    signed_distance = np.dot(floor_normal, head_top_3d) + floor_d
    height = abs(signed_distance)

    # 물리적 범위 검증
    if height < 1.20 or height > 2.20:
        return None

    return height


def _get_person_depth_range(keypoints_3d: np.ndarray) -> Optional[tuple]:
    """유효한 키포인트들의 Z값 범위를 반환 (배경 필터링용)."""
    valid_depths = [kp[2] for kp in keypoints_3d if kp[3] >= 1 and kp[2] > 0]
    if len(valid_depths) < 3:
        return None
    return (min(valid_depths), max(valid_depths))
```

### 5.2 왜 고정 상수 오프셋(12cm)을 쓰지 않는가

이전 v1.0에서는 코/눈 키포인트에서 위쪽으로 12cm 고정 오프셋을 더해 정수리를 추정했다. 이건 **systematic error**다:
- 머리 크기 개인차: ±2-3cm
- 헤어스타일 (볼륨 높은 머리): +3-5cm
- EMA 시간 평균으로 절대 해소 안 됨

Depth 실루엣 최상단 방식은 **실제 머리 꼭대기(모발 포함)**를 직접 감지하므로 이 오차를 제거한다.

### 5.3 시간 안정화 (EMA)

```python
class HeightStabilizer:
    """
    EMA + 이상치 제거로 키 측정값 안정화.
    T-pose 2초(60프레임) 동안 축적, 30프레임 이상이면 수렴 판정.
    실질적으로 ~1초 내 수렴하나, 2초 전체를 사용해 정밀도 향상.
    """

    def __init__(self, alpha: float = 0.1, outlier_threshold_m: float = 0.05):
        self.alpha = alpha
        self.outlier_threshold = outlier_threshold_m
        self.ema: Optional[float] = None
        self.frame_count: int = 0

    def update(self, height_m: Optional[float]) -> Optional[float]:
        if height_m is None or height_m < 1.20 or height_m > 2.20:
            return self.ema

        if self.ema is None:
            self.ema = height_m
            self.frame_count = 1
            return self.ema

        # 이상치 무시
        if abs(height_m - self.ema) > self.outlier_threshold:
            return self.ema

        self.ema = self.alpha * height_m + (1 - self.alpha) * self.ema
        self.frame_count += 1
        return self.ema

    @property
    def is_converged(self) -> bool:
        return self.frame_count >= 30
```

### 5.4 예상 정확도 (보수적)

| 오차 소스 | 크기 | 비고 |
|----------|------|------|
| 바닥면 오차 | **~0** | 설치 시 정밀 캘리브레이션 (고정값) |
| Depth 실루엣 최상단 Y 오차 | ±10-15mm | 단일 프레임, 2m 거리 |
| 시간 평균 (60프레임) 후 | ±5-10mm | 상관 노이즈 포함 보수적 추정 |
| Depth 실루엣 경계 오차 | ±5-10mm | 스테레오 매칭 경계 노이즈 |
| **총 키 추정 오차** | **±2-3cm** | 보수적 합산 |

S/M 가슴둘레 차이 4-6cm, 어깨 차이 2-3cm 기준으로 **사이즈 분류에 충분한 정확도.**

> 이 수치는 W2 PoC에서 실측으로 검증해야 한다. 실측 결과가 ±5cm 이상이면 사용자 키 입력 보조를 도입.

---

## 6. 선형 치수 산출

3D 키포인트 간 유클리드 거리로 직접 산출. 키 추정과 독립적으로 동작.

```python
# COCO 17 키포인트 인덱스
LEFT_SHOULDER = 5; RIGHT_SHOULDER = 6
LEFT_ELBOW = 7; RIGHT_ELBOW = 8
LEFT_WRIST = 9; RIGHT_WRIST = 10
LEFT_HIP = 11; RIGHT_HIP = 12
LEFT_KNEE = 13; RIGHT_KNEE = 14
LEFT_ANKLE = 15; RIGHT_ANKLE = 16

def compute_linear_measurements(keypoints_3d: np.ndarray) -> dict:
    """
    3D 키포인트 간 유클리드 거리로 선형 치수(cm) 산출.
    """
    m = {}

    # 어깨너비
    ls, rs_ = keypoints_3d[LEFT_SHOULDER], keypoints_3d[RIGHT_SHOULDER]
    if ls[3] >= 1 and rs_[3] >= 1:
        m["shoulder_cm"] = np.linalg.norm(ls[:3] - rs_[:3]) * 100

    # 소매길이: 어깨→팔꿈치→손목 (양쪽 평균)
    sleeves = []
    for s, e, w in [(LEFT_SHOULDER, LEFT_ELBOW, LEFT_WRIST),
                     (RIGHT_SHOULDER, RIGHT_ELBOW, RIGHT_WRIST)]:
        pts = [keypoints_3d[i] for i in [s, e, w]]
        if all(p[3] >= 1 for p in pts):
            sleeve = (np.linalg.norm(pts[1][:3] - pts[0][:3])
                      + np.linalg.norm(pts[2][:3] - pts[1][:3]))
            sleeves.append(sleeve)
    if sleeves:
        m["sleeve_cm"] = np.mean(sleeves) * 100

    # 몸통길이: 어깨 중점 → 엉덩이 중점
    lh, rh = keypoints_3d[LEFT_HIP], keypoints_3d[RIGHT_HIP]
    if all(kp[3] >= 1 for kp in [ls, rs_, lh, rh]):
        shoulder_mid = (ls[:3] + rs_[:3]) / 2
        hip_mid = (lh[:3] + rh[:3]) / 2
        m["torso_cm"] = np.linalg.norm(hip_mid - shoulder_mid) * 100

    # 인심: 엉덩이→무릎→발목 (양쪽 평균)
    inseams = []
    for h, k, a in [(LEFT_HIP, LEFT_KNEE, LEFT_ANKLE),
                     (RIGHT_HIP, RIGHT_KNEE, RIGHT_ANKLE)]:
        pts = [keypoints_3d[i] for i in [h, k, a]]
        if all(p[3] >= 1 for p in pts):
            inseam = (np.linalg.norm(pts[1][:3] - pts[0][:3])
                      + np.linalg.norm(pts[2][:3] - pts[1][:3]))
            inseams.append(inseam)
    if inseams:
        m["inseam_cm"] = np.mean(inseams) * 100

    return m
```

---

## 7. 둘레 치수 — SMPL 메쉬 기반

어깨너비·소매 등 **선형 치수**는 관절 거리로 산출 가능하지만, **가슴둘레·허리둘레·엉덩이둘레**는 단안 카메라로 직접 측정 불가능하다.

### 7.1 경로

```
HMR 2.0 (T-pose 캘리브레이션) → SMPL shape β [10]
                                      │
                            SMPL Forward Kinematics
                                      │
                            6,890 vertices 메쉬
                                      │
                    ┌─────────────────────────────────┐
                    │ SMPL-Anthropometry (GitHub 275★) │
                    │ 수평 평면 절단 → 둘레 기하 계산    │
                    └─────────────────────────────────┘
                                      │
                    chest_cm, waist_cm, hip_cm 등
```

> [SMPL-Anthropometry](https://github.com/DavidBoja/SMPL-Anthropometry): SMPL 메쉬의 특정 높이에서 수평 절단, 둘레 기하학적 산출. 16개 표준 인체측정값. Python, MIT 라이선스.

### 7.2 키 스케일 보정

SMPL β는 체형 비율을 인코딩하지만 절대 스케일이 아닐 수 있다. Depth 기반으로 측정한 키로 보정:

```python
# SMPL 메쉬의 키 (Y 좌표 최대-최소)
smpl_height = smpl_mesh_vertices[:, 1].max() - smpl_mesh_vertices[:, 1].min()

# 측정된 키
measured_height = height_stabilizer.ema

# 스케일 보정 — 단, 선형 스케일링은 근사치
# SMPL β 자체는 비선형이므로 둘레에는 √scale 적용이 더 정확
height_scale = measured_height / smpl_height
circumference_scale = np.sqrt(height_scale)  # 둘레는 √ 비례 근사

adjusted = {
    "chest_cm": raw_chest * circumference_scale * 100,
    "waist_cm": raw_waist * circumference_scale * 100,
    "hip_cm": raw_hip * circumference_scale * 100,
}
```

> 주의: 이 스케일 보정은 근사치다. "키가 10% 크면 가슴둘레도 10% 크다"는 가정은 틀리다. √ 비례 근사가 약간 더 현실적이나, 정확한 보정은 SMPL β 파라미터를 키 제약 조건으로 재최적화하는 것이다. 이는 Phase B 개선 항목.

---

## 8. 캘리브레이션 시퀀스

```
[사용자 캘리브레이션 — T-pose 2초]

1. 사용자 입장 → 카메라 시야 내 감지 (RTMDet)
2. UI: "양팔을 벌려주세요" 가이드 표시 (CalibrationGuide.qml)
3. T-pose 감지 (양팔 수평, confidence > 0.8)
4. 2초간 동시 실행:
   a) 매 프레임: Depth Deprojection → 키 추정 → EMA 업데이트
   b) 매 프레임: 3D 키포인트 → 선형 치수 산출 (EMA)
   c) 마지막 프레임: HMR 2.0 → SMPL β 추출 (1회)
5. 키 수렴 확인 (HeightStabilizer.is_converged)
6. SMPL-Anthropometry → 둘레 치수 → 키 스케일 보정
7. BodyState.measurements 확정 → Fit Engine에 공급
8. UI: "측정 완료" (측정값은 디버그 모드에서만 표시)
```

**UX 설계 포인트**:
- 측정 수치(키: 175cm)는 일반 사용자에게 **표시하지 않는다**. 수치가 보이면 정확도에 대한 불필요한 의구심 유발.
- 대신 Fit 결과("이 옷은 당신에게 약간 타이트합니다")만 표시.
- 디버그/매장 직원 모드에서만 수치 확인 가능.

---

## 9. BodyState 데이터 구조 개선

```python
@dataclass
class BodyMeasurements:
    """인체 측정값 (cm 단위, 실세계 절대값)."""
    height_cm: float         # Depth 실루엣 → 바닥면 수직 거리
    shoulder_cm: float       # 양쪽 어깨 3D 거리
    chest_cm: float          # SMPL plane-cut 둘레
    waist_cm: float          # SMPL plane-cut 둘레
    hip_cm: float            # SMPL plane-cut 둘레
    sleeve_cm: float         # 어깨→팔꿈치→손목 합산
    inseam_cm: float         # 엉덩이→무릎→발목 합산
    torso_cm: float          # 어깨중점→엉덩이중점
    confidence: float        # 측정 수렴 신뢰도 0-1

@dataclass
class BodyState:
    smpl_pose: torch.Tensor        # [72]
    smpl_shape: torch.Tensor       # [10]
    joint_positions_3d: torch.Tensor  # [K, 3] 실세계 3D (미터)
    joint_velocities: torch.Tensor # [24, 3]
    measurements: BodyMeasurements # cm 단위 절대값
    body_sdf: torch.Tensor         # [D, H, W]
    motion_amplitude: float        # 0-1
    proxy_mesh_vertices: torch.Tensor  # [6890, 3]
```

`floor_plane`은 BodyState에 넣지 않는다. 파이프라인 설정(`floor_config.json`)에서 로드하는 static config이므로.

---

## 10. 예상 정확도 — 사이즈 분류 영향

| 측정 | 오차 (보수적) | 방법 | 사이즈 경계 오분류 |
|------|:-----------:|------|:----------------:|
| 키 | ±2-3cm | Depth 실루엣 + 바닥면 | — (직접 분류 안 함) |
| 어깨 | ±1-2cm | 3D 관절 거리 | ~15-20% |
| 소매 | ±2-3cm | 3D 관절 거리 | ~25-30% |
| 가슴둘레 | ±3-5cm | SMPL 피팅 | ~25-30% |
| 허리둘레 | ±3-5cm | SMPL 피팅 | ~25-30% |

가중 평균 사이즈 분류 정확도: **~75-80%** (보수적)

기존 KPI 85% 대비 부족할 수 있다. W2 PoC 실측 후 판단하되, 개선 옵션:
1. HMR 2.0 대신 SHAPY 사용 시 둘레 MAE ~1cm 개선
2. SMPL β 키 제약 재최적화로 둘레 스케일 보정 개선
3. 최후 수단: 관리 대시보드에서 매장 직원이 사용자 키 보정 (사용자 본인 입력 아님)

---

## 11. 참고 문헌

### 센서 사양 및 정확도
1. Intel RealSense D435i Specifications. [Intel](https://www.intel.com/content/www/us/en/products/sku/190004/intel-realsense-depth-camera-d435i/specifications.html)
2. RealSense D435i Indoor Accuracy (실측). [Report](https://wildboar-dev.github.io/RealSense-Accuracy/)
3. Intel RealSense Projection SDK 2.0. [Docs](https://dev.intelrealsense.com/docs/projection-in-intel-realsense-sdk-20)
4. RealSense Depth Accuracy Formula. [GitHub #7806](https://github.com/IntelRealSense/librealsense/issues/7806)

### 학술 논문 (AutoFit 조건에 직접 관련)
5. "Human Height Estimation by Color Deep Learning and Depth 3D Conversion." MDPI Applied Sciences (2020). [Link](https://www.mdpi.com/2076-3417/10/16/5531)
6. "Inferring Body Measurements from 2D Images: A Comprehensive Review." PMC/Sensors (2024). [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12193998/)
7. Choutas et al. "SHAPY: Accurate 3D Body Shape Regression." CVPR 2022. [Project](https://shapy.is.tue.mpg.de/)

### 오픈소스
8. SMPL-Anthropometry. [GitHub](https://github.com/DavidBoja/SMPL-Anthropometry) (275★, MIT)
9. SHAPY. [GitHub](https://github.com/muelea/shapy) (362★)
10. Skeleton-Tracking-RealSense. [GitHub](https://github.com/Razg93/Skeleton-Tracking-using-RealSense-depth-camera)

### 참고 (센서 특성이 달라 수치 직접 이식 불가)
11. Yin & Zhou. "Depth2Height." CVPR 2020. [PDF](https://openaccess.thecvf.com/content_CVPR_2020/papers/Yin_Accurate_Estimation_of_Body_Height_From_a_Single_Depth_Image_CVPR_2020_paper.pdf) — Kinect 사용, 참고만
12. "Azure Kinect Body Segment Estimation." Nature Scientific Reports (2024). [Link](https://www.nature.com/articles/s41598-024-66798-0) — Azure Kinect SDK 전용, 참고만

---

## 부록 A: RealSense D435i 깊이 필터 설정

```python
import pyrealsense2 as rs

def configure_depth_filters():
    """AutoFit용 깊이 필터 파이프라인."""
    decimation = rs.decimation_filter()
    decimation.set_option(rs.option.filter_magnitude, 2)

    spatial = rs.spatial_filter()
    spatial.set_option(rs.option.filter_magnitude, 2)
    spatial.set_option(rs.option.filter_smooth_alpha, 0.5)
    spatial.set_option(rs.option.filter_smooth_delta, 20)
    spatial.set_option(rs.option.holes_fill, 1)

    temporal = rs.temporal_filter()
    temporal.set_option(rs.option.filter_smooth_alpha, 0.4)
    temporal.set_option(rs.option.filter_smooth_delta, 20)

    hole_filling = rs.hole_filling_filter()
    hole_filling.set_option(rs.option.holes_fill, 1)

    return [decimation, spatial, temporal, hole_filling]
```

## 부록 B: 카메라 배치 사양

```
[매장 피팅 존 배치도]

      ┌───────────────────────────────┐
      │                               │
      │       거울 / 55" 디스플레이     │
      │                               │
      │    [RealSense D435i]           │ ← 높이: 0.9-1.0m (허리)
      │    카메라 위치 (고정)            │
      │                               │
      ├───────────────────────────────┤
      │                               │
      │          ↕ 2.0m                │
      │                               │
      │      ╔═══════════════╗         │
      │      ║  바닥 마커     ║         │ ← 사용자 서는 위치
      │      ╚═══════════════╝         │
      │                               │
      └───────────────────────────────┘

Depth: 848×480 @ 30fps
Color: 1280×720 @ 30fps (동기)
레이저: 240 mW
조명: 간접 조명 (IR 간섭 최소화)
```

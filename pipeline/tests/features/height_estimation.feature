Feature: 설치 캘리브레이션 + 키 추정 (DATA-019-B)
  매장 설치 시 바닥면 캘리브레이션을 수행하고,
  실시간 Depth 맵과 인물 바운딩 박스를 기반으로 키를 추정한다.
  SVD 평면 피팅, 점-평면 거리, EMA 안정화를 핵심 알고리즘으로 사용한다.

  # ---------- FloorCalibration ----------

  Scenario: 바닥면 캘리브레이션 — SVD 평면 피팅
    Given 10개의 유효한 depth 프레임이 주어졌다
    And 카메라 내부 파라미터(CameraIntrinsics)가 설정되어 있다
    When calibrate()를 호출하면
    Then 반환 딕셔너리에 "normal", "d", "camera_height" 키가 있어야 한다
    And 법선 벡터의 크기가 1.0이어야 한다
    And camera_height가 양수이어야 한다

  Scenario: 바닥면 캘리브레이션 — 평평한 바닥 검증
    Given 균일한 깊이(2.0m)의 depth 프레임이 주어졌다
    When calibrate()를 호출하면
    Then 바닥 법선이 대략 (0, 0, 1) 방향이어야 한다
    And camera_height가 약 2.0m이어야 한다

  Scenario: 캘리브레이션 결과 저장/로드
    Given 유효한 캘리브레이션 결과가 있다
    When save()로 floor_config.json에 저장하면
    Then load()로 동일한 결과를 다시 불러올 수 있어야 한다

  Scenario: 존재하지 않는 config 파일 로드
    Given 존재하지 않는 파일 경로가 주어졌다
    When load()를 호출하면
    Then FileNotFoundError가 발생해야 한다

  Scenario: 점-평면 거리 계산
    Given 평면 법선 (0, 0, 1)과 d=-2.0이 주어졌다
    And 3D 점 (0, 0, 0)이 주어졌다
    When point_to_plane_distance()를 호출하면
    Then 거리가 -2.0이어야 한다

  # ---------- HeightEstimator ----------

  Scenario: 키 추정 — 기본 동작
    Given 바닥면 캘리브레이션 결과가 설정되어 있다
    And 유효한 depth 맵과 인물 bbox가 주어졌다
    When estimate()를 호출하면
    Then 반환값은 양수 float(미터)이어야 한다
    And 추정 키가 합리적 범위(0.5~2.5m)이어야 한다

  Scenario: 키 추정 — 170cm 인물 정확도
    Given 170cm(1.7m) 인물의 시뮬레이션 depth 맵이 주어졌다
    And 해당 인물의 bbox가 주어졌다
    When estimate()를 호출하면
    Then 추정 키가 170cm ± 3cm 이내이어야 한다

  Scenario: 키 추정 — 유효 depth 없음
    Given depth 맵에서 bbox 내 모든 depth가 0이다
    When estimate()를 호출하면
    Then None이 반환되어야 한다

  Scenario: 키 추정 — bbox가 이미지 밖
    Given bbox가 이미지 경계를 벗어났다
    When estimate()를 호출하면
    Then None이 반환되어야 한다

  # ---------- HeightStabilizer ----------

  Scenario: EMA 안정화 — 기본 업데이트
    Given alpha=0.1 HeightStabilizer가 초기화되어 있다
    When 170.0cm 값으로 update()를 호출하면
    Then 안정화된 키 값이 반환되어야 한다

  Scenario: EMA 안정화 — 이상치 필터링
    Given EMA 값이 170.0cm으로 수렴된 상태이다
    When 200.0cm(이상치) 값으로 update()를 호출하면
    Then EMA 값이 크게 변하지 않아야 한다

  Scenario: EMA 수렴 판정
    Given 30프레임 이상의 동일한 키 값이 입력되었다
    When is_converged를 확인하면
    Then True이어야 한다

  Scenario: EMA 리셋
    Given EMA 값이 누적된 상태이다
    When reset()를 호출하면
    Then 내부 상태가 초기화되어야 한다
    And is_converged가 False이어야 한다

  Scenario: stable_height_cm 속성
    Given HeightEstimator에 여러 프레임의 추정값이 누적되었다
    When stable_height_cm를 조회하면
    Then EMA 안정화된 키(cm 단위)가 반환되어야 한다

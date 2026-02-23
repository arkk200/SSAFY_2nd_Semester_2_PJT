Feature: 관절 거리 기반 신체 치수 산출 (DATA-019-C)
  3D 관절 위치(COCO 17 키포인트)에서 어깨너비, 소매길이, 몸통길이, 인심을
  유클리드 거리로 산출한다. 양쪽 비교 로직과 키 대비 비율 검증을 포함한다.
  DATA-019-B(캘리브레이션 + 키 추정)에 의존한다.

  # ---------- BodyMeasurements 데이터 ----------

  Scenario: BodyMeasurements 데이터클래스 기본 생성
    Given BodyMeasurements 필드값이 주어졌다
    When 데이터클래스를 생성하면
    Then shoulder_cm, sleeve_cm, torso_cm, inseam_cm, height_cm, valid 필드가 있어야 한다

  # ---------- joint_distance ----------

  Scenario: 3D 유클리드 거리 계산
    Given 두 3D 점 (0,0,0)과 (3,4,0)이 주어졌다
    When joint_distance()를 호출하면
    Then 거리가 5.0이어야 한다

  Scenario: 동일 점 거리 0
    Given 동일한 두 3D 점이 주어졌다
    When joint_distance()를 호출하면
    Then 거리가 0.0이어야 한다

  # ---------- calculate — 기본 동작 ----------

  Scenario: 모든 관절이 유효한 경우 4종 치수 산출
    Given 170cm 인물의 유효한 3D 관절 위치 [17, 4]가 주어졌다
    And height_cm=170.0으로 BodyMeasurementCalculator가 초기화되어 있다
    When calculate()를 호출하면
    Then shoulder_cm, sleeve_cm, torso_cm, inseam_cm이 모두 양수이어야 한다
    And valid가 True이어야 한다

  Scenario: 키 정보 없이도 치수 산출 가능
    Given 유효한 3D 관절 위치가 주어졌다
    And height_cm=None으로 BodyMeasurementCalculator가 초기화되어 있다
    When calculate()를 호출하면
    Then 4종 치수가 모두 양수이어야 한다
    And valid가 True이어야 한다

  # ---------- calculate — 양쪽 비교 로직 ----------

  Scenario: 양쪽 소매 모두 유효하면 평균 사용
    Given 양쪽 팔 관절이 모두 유효한 3D 위치가 주어졌다
    When calculate()를 호출하면
    Then sleeve_cm은 좌우 평균이어야 한다

  Scenario: 왼쪽만 유효하면 왼쪽 값 사용
    Given 왼쪽 팔만 유효하고 오른쪽 팔은 무효인 3D 위치가 주어졌다
    When calculate()를 호출하면
    Then sleeve_cm은 왼쪽 소매 길이이어야 한다

  Scenario: 오른쪽만 유효하면 오른쪽 값 사용
    Given 오른쪽 팔만 유효하고 왼쪽 팔은 무효인 3D 위치가 주어졌다
    When calculate()를 호출하면
    Then sleeve_cm은 오른쪽 소매 길이이어야 한다

  Scenario: 양쪽 인심 모두 유효하면 평균 사용
    Given 양쪽 다리 관절이 모두 유효한 3D 위치가 주어졌다
    When calculate()를 호출하면
    Then inseam_cm은 좌우 평균이어야 한다

  # ---------- calculate — 유효성 검증 ----------

  Scenario: 어깨 관절이 무효이면 valid=False
    Given 양쪽 어깨가 모두 무효인 3D 관절 위치가 주어졌다
    When calculate()를 호출하면
    Then valid가 False이어야 한다

  Scenario: 모든 관절이 무효이면 치수가 0.0
    Given 모든 관절의 valid 플래그가 0인 [17, 4] 배열이 주어졌다
    When calculate()를 호출하면
    Then 모든 치수가 0.0이어야 한다
    And valid가 False이어야 한다

  # ---------- calculate — 비율 검증 ----------

  Scenario: 키 대비 어깨 비율 범위 검증
    Given 170cm 인물의 해부학적으로 정확한 3D 관절 위치가 주어졌다
    And height_cm=170.0으로 BodyMeasurementCalculator가 초기화되어 있다
    When calculate()를 호출하면
    Then 어깨/키 비율이 0.20~0.30 범위이어야 한다

  Scenario: 키 대비 소매 비율 범위 검증
    Given 170cm 인물의 해부학적으로 정확한 3D 관절 위치가 주어졌다
    And height_cm=170.0으로 BodyMeasurementCalculator가 초기화되어 있다
    When calculate()를 호출하면
    Then 소매/키 비율이 0.30~0.40 범위이어야 한다

  # ---------- calculate — 입력 형태 검증 ----------

  Scenario: 잘못된 입력 형태 [17, 3] 처리
    Given [17, 3] 형태의 배열이 주어졌다
    When calculate()를 호출하면
    Then ValueError가 발생해야 한다

  Scenario: 키포인트 수가 17이 아닌 경우
    Given [15, 4] 형태의 배열이 주어졌다
    When calculate()를 호출하면
    Then ValueError가 발생해야 한다

  # ---------- 미터 → cm 변환 ----------

  Scenario: 관절 좌표가 미터 단위일 때 cm로 정확히 변환
    Given 3D 관절 좌표가 미터 단위로 주어졌다
    When calculate()를 호출하면
    Then 결과 치수는 cm 단위이어야 한다

Feature: SMPL 메쉬 기반 둘레 치수 추출 (DATA-019-D)
  SMPL 메쉬(6890 정점)에서 가슴둘레, 허리둘레, 엉덩이둘레를 추출한다.
  특정 y 높이의 수평 단면을 슬라이싱하고, 2D 볼록 껍질 둘레를 계산한다.
  키 스케일 보정(sqrt(height_scale))을 적용한다.
  DATA-019(HMR 2.0)과 DATA-019-B(키 추정)에 의존한다.

  # ---------- CircumferenceMeasurements 데이터클래스 ----------

  Scenario: CircumferenceMeasurements 데이터클래스 기본 생성
    Given CircumferenceMeasurements 필드값이 주어졌다
    When 데이터클래스를 생성하면
    Then chest_cm, waist_cm, hip_cm, valid 필드가 있어야 한다

  Scenario: CircumferenceMeasurements frozen 불변성
    Given CircumferenceMeasurements 인스턴스가 존재한다
    When 필드를 수정하려 하면
    Then AttributeError가 발생해야 한다

  # ---------- SMPLMeasurer 초기화 ----------

  Scenario: SMPLMeasurer 기본 초기화
    Given SMPLMeasurer를 생성한다
    Then measure_circumferences 메서드가 존재해야 한다

  # ---------- 메쉬 슬라이싱 ----------

  Scenario: 특정 y 비율에서 수평 단면 추출
    Given 6890개 정점의 SMPL 메쉬가 주어졌다
    When y_ratio=0.58에서 슬라이스를 추출하면
    Then 해당 높이 ±thickness 범위의 정점이 반환되어야 한다

  Scenario: 빈 슬라이스 처리
    Given 특정 y 높이에 정점이 없는 메쉬가 주어졌다
    When 슬라이스를 추출하면
    Then 빈 배열이 반환되어야 한다

  # ---------- 볼록 껍질 둘레 계산 ----------

  Scenario: 정사각형 점의 볼록 껍질 둘레
    Given 한 변 1.0의 정사각형 꼭짓점 4개가 주어졌다
    When 볼록 껍질 둘레를 계산하면
    Then 둘레가 4.0이어야 한다

  Scenario: 원 근사 점의 볼록 껍질 둘레
    Given 반지름 1.0의 원 위 100개 점이 주어졌다
    When 볼록 껍질 둘레를 계산하면
    Then 둘레가 2*pi에 가까워야 한다

  Scenario: 점 부족 시 둘레 0
    Given 점이 2개 이하로 주어졌다
    When 볼록 껍질 둘레를 계산하면
    Then 둘레가 0.0이어야 한다

  # ---------- measure_circumferences 기본 동작 ----------

  Scenario: 유효한 SMPL 메쉬에서 3종 둘레 추출
    Given 인체 형태의 SMPL 메쉬(6890, 3)가 주어졌다
    When measure_circumferences()를 호출하면
    Then chest_cm, waist_cm, hip_cm이 모두 양수이어야 한다
    And valid가 True이어야 한다

  Scenario: 인체 측정학적 합리성 검증
    Given 인체 형태의 SMPL 메쉬(6890, 3)가 주어졌다
    When measure_circumferences()를 호출하면
    Then chest_cm이 80~120cm 범위이어야 한다
    And waist_cm이 60~100cm 범위이어야 한다
    And hip_cm이 85~120cm 범위이어야 한다

  # ---------- 키 스케일 보정 ----------

  Scenario: height_scale 보정 적용
    Given 인체 형태의 SMPL 메쉬가 주어졌다
    And height_scale=1.5가 주어졌다
    When measure_circumferences(height_scale=1.5)를 호출하면
    Then 둘레 값이 sqrt(1.5) 비율로 스케일되어야 한다

  Scenario: height_scale=1.0이면 보정 없음
    Given 인체 형태의 SMPL 메쉬가 주어졌다
    When height_scale=1.0으로 measure_circumferences()를 호출하면
    Then 보정 전후 값이 동일해야 한다

  # ---------- 입력 검증 ----------

  Scenario: 정점 수가 6890이 아닌 경우
    Given (1000, 3) 형태의 배열이 주어졌다
    When measure_circumferences()를 호출하면
    Then ValueError가 발생해야 한다

  Scenario: 정점 차원이 3이 아닌 경우
    Given (6890, 2) 형태의 배열이 주어졌다
    When measure_circumferences()를 호출하면
    Then ValueError가 발생해야 한다

  # ---------- 가슴 > 엉덩이 > 허리 순서 검증 ----------

  Scenario: 일반적 인체에서 가슴 >= 허리 <= 엉덩이
    Given 인체 형태의 SMPL 메쉬(6890, 3)가 주어졌다
    When measure_circumferences()를 호출하면
    Then waist_cm이 chest_cm 이하이어야 한다
    And waist_cm이 hip_cm 이하이어야 한다

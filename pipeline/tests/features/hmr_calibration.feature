Feature: HMR 2.0 캘리브레이션 모듈 (DATA-019)
  T-pose 감지 및 HMR 2.0 SMPL shape/pose 추출을 수행한다.
  T-pose 감지는 양팔 수평 + 높은 confidence 기반이며,
  캘리브레이션 결과는 세션 동안 캐싱된다.

  # ---------------------------------------------------------------
  # T-pose 감지
  # ---------------------------------------------------------------

  Scenario: T-pose 자세 감지 성공
    Given TPoseDetector가 기본 파라미터로 생성되어 있다
    And 양팔이 수평인 T-pose 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 True이어야 한다

  Scenario: T-pose가 아닌 자세 감지
    Given TPoseDetector가 기본 파라미터로 생성되어 있다
    And 양팔이 아래로 내려간 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 False이어야 한다

  Scenario: 한쪽 팔만 수평인 자세
    Given TPoseDetector가 기본 파라미터로 생성되어 있다
    And 왼팔만 수평이고 오른팔은 내려간 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 False이어야 한다

  Scenario: 낮은 confidence 키포인트
    Given TPoseDetector가 confidence_threshold=0.8로 생성되어 있다
    And T-pose 키포인트이지만 confidence가 0.3인 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 False이어야 한다

  Scenario: 커스텀 angle_tolerance 사용
    Given TPoseDetector가 angle_tolerance=10.0으로 생성되어 있다
    And 양팔이 15도 기울어진 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 False이어야 한다

  Scenario: angle_tolerance 범위 내 감지
    Given TPoseDetector가 angle_tolerance=30.0으로 생성되어 있다
    And 양팔이 20도 기울어진 키포인트가 주어졌다
    When is_tpose()를 호출하면
    Then 결과는 True이어야 한다

  # ---------------------------------------------------------------
  # HMR 캘리브레이션
  # ---------------------------------------------------------------

  Scenario: HMR 미설치 시 기본 파라미터로 캘리브레이션
    Given HMR 2.0이 설치되지 않은 환경이다
    And HMRCalibrator가 생성되어 있다
    And T-pose 이미지와 키포인트가 주어졌다
    When calibrate()를 호출하면
    Then CalibrationResult가 반환되어야 한다
    And shape_params는 (10,) 형태이어야 한다
    And pose_params는 (72,) 형태이어야 한다

  Scenario: 캘리브레이션 결과 캐싱
    Given HMRCalibrator가 생성되어 있다
    And 첫 번째 calibrate()가 성공했다
    When cached_result를 조회하면
    Then 이전 캘리브레이션 결과가 반환되어야 한다
    And is_calibrated는 True이어야 한다

  Scenario: 캘리브레이션 전 상태
    Given HMRCalibrator가 생성되어 있다
    When is_calibrated를 조회하면
    Then 결과는 False이어야 한다
    And cached_result는 None이어야 한다

  Scenario: T-pose가 아닌 자세로 캘리브레이션 시도
    Given HMRCalibrator가 생성되어 있다
    And T-pose가 아닌 키포인트가 주어졌다
    When calibrate()를 호출하면
    Then 결과는 None이어야 한다
    And is_calibrated는 False이어야 한다

  Scenario: 중복 캘리브레이션 방지 (캐싱)
    Given HMRCalibrator가 생성되어 있다
    And 첫 번째 calibrate()가 성공했다
    When 동일한 T-pose로 다시 calibrate()를 호출하면
    Then 캐싱된 결과가 반환되어야 한다

  Scenario: reset() 호출 시 캐시 초기화
    Given HMRCalibrator가 생성되어 있다
    And 첫 번째 calibrate()가 성공했다
    When reset()을 호출하면
    Then is_calibrated는 False이어야 한다
    And cached_result는 None이어야 한다

  # ---------------------------------------------------------------
  # CalibrationResult 데이터 구조
  # ---------------------------------------------------------------

  Scenario: CalibrationResult 필드 검증
    Given 유효한 CalibrationResult가 주어졌다
    Then shape_params는 numpy 배열이어야 한다
    And pose_params는 numpy 배열이어야 한다
    And timestamp는 양수이어야 한다

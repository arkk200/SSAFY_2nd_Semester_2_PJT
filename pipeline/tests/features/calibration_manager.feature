Feature: T-pose 캘리브레이션 통합 + 재캘리브레이션 트리거 (DATA-019-E)
  CalibrationManager가 T-pose 2초(60프레임) 캘리브레이션 시퀀스를 통합 관리한다.
  HeightEstimator, HMRCalibrator, BodyMeasurementCalculator를 DI로 조합하여
  키 추정(EMA) + 선형 치수 수집 + HMR 2.0 SMPL β → 둘레 치수를 단일 인터페이스로 제공한다.
  RecalibrationTrigger가 키 드리프트 및 Depth 유효율 저하를 감지하여 재캘리브레이션을 트리거한다.

  # ---------------------------------------------------------------
  # CalibrationStatus 데이터 구조
  # ---------------------------------------------------------------

  Scenario: CalibrationStatus 기본 생성
    Given CalibrationStatus 필드값이 주어졌다
    When 데이터클래스를 생성하면
    Then state, progress, message 필드가 있어야 한다

  Scenario: CalibrationStatus 상태값 검증
    Given state="idle", progress=0.0, message="대기 중" 으로 생성된 CalibrationStatus가 있다
    Then state는 "idle"이어야 한다
    And progress는 0.0이어야 한다
    And message는 "대기 중"이어야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — 초기 상태
  # ---------------------------------------------------------------

  Scenario: CalibrationManager 초기 상태
    Given CalibrationManager가 기본 파라미터로 생성되어 있다
    When is_calibrated를 조회하면
    Then 결과는 False이어야 한다
    And calibration_progress는 0.0이어야 한다

  Scenario: CalibrationManager 의존성 주입
    Given HeightEstimator, HMRCalibrator, BodyMeasurementCalculator mock이 준비되어 있다
    When CalibrationManager에 주입하면
    Then 내부에서 해당 mock 인스턴스를 사용해야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — T-pose 캘리브레이션 시퀀스
  # ---------------------------------------------------------------

  Scenario: T-pose 미감지 시 idle 상태 유지
    Given CalibrationManager가 초기화되어 있다
    And T-pose가 아닌 키포인트가 주어졌다
    When process_frame()을 호출하면
    Then 반환된 CalibrationStatus의 state는 "idle"이어야 한다
    And progress는 0.0이어야 한다

  Scenario: T-pose 감지 시 collecting 상태 진입
    Given CalibrationManager가 초기화되어 있다
    And T-pose 키포인트가 주어졌다
    When process_frame()을 처음 호출하면
    Then 반환된 CalibrationStatus의 state는 "collecting"이어야 한다
    And progress가 0보다 커야 한다

  Scenario: T-pose 중단 시 idle로 복귀
    Given CalibrationManager가 collecting 상태이다
    And T-pose가 아닌 키포인트가 주어졌다
    When process_frame()을 호출하면
    Then 반환된 CalibrationStatus의 state는 "idle"이어야 한다
    And progress는 0.0이어야 한다
    And 수집된 프레임 카운트가 리셋되어야 한다

  Scenario: 60프레임 수집 완료 시 complete 상태
    Given CalibrationManager가 초기화되어 있다
    And T-pose 키포인트가 주어졌다
    When process_frame()을 60회 호출하면
    Then 반환된 CalibrationStatus의 state는 "complete"이어야 한다
    And progress는 1.0이어야 한다
    And is_calibrated가 True이어야 한다

  Scenario: 캘리브레이션 진행률이 선형으로 증가
    Given CalibrationManager가 초기화되어 있다
    And T-pose 키포인트가 주어졌다
    When process_frame()을 30회 호출하면
    Then calibration_progress가 약 0.5이어야 한다

  Scenario: 캘리브레이션 완료 후 추가 프레임 무시
    Given CalibrationManager가 complete 상태이다
    When 추가 T-pose 프레임으로 process_frame()을 호출하면
    Then 상태가 "complete"를 유지해야 한다
    And is_calibrated가 True를 유지해야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — 키 추정 EMA 통합
  # ---------------------------------------------------------------

  Scenario: 매 프레임 키 추정 EMA 업데이트
    Given HeightEstimator mock이 170.0cm을 반환하도록 설정되어 있다
    And CalibrationManager가 초기화되어 있다
    When T-pose 프레임으로 process_frame()을 여러 번 호출하면
    Then HeightEstimator의 estimate()가 매 프레임 호출되어야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — HMR 2.0 추론 (마지막 프레임)
  # ---------------------------------------------------------------

  Scenario: 60프레임 완료 시 HMR 2.0 추론 수행
    Given HMRCalibrator mock이 CalibrationResult를 반환하도록 설정되어 있다
    And CalibrationManager가 초기화되어 있다
    When T-pose 프레임으로 process_frame()을 60회 호출하면
    Then HMRCalibrator의 calibrate()가 1번 호출되어야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — 선형 치수 수집
  # ---------------------------------------------------------------

  Scenario: 매 프레임 선형 치수 수집
    Given BodyMeasurementCalculator mock이 유효한 BodyMeasurements를 반환하도록 설정되어 있다
    And CalibrationManager가 초기화되어 있다
    When T-pose 프레임으로 process_frame()을 여러 번 호출하면
    Then BodyMeasurementCalculator의 calculate()가 매 프레임 호출되어야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — reset()
  # ---------------------------------------------------------------

  Scenario: reset() 호출 시 전체 상태 초기화
    Given CalibrationManager가 complete 상태이다
    When reset()을 호출하면
    Then is_calibrated가 False이어야 한다
    And calibration_progress가 0.0이어야 한다
    And 내부 프레임 카운트가 0이어야 한다

  Scenario: reset() 후 재캘리브레이션 가능
    Given CalibrationManager가 complete 상태이다
    When reset() 후 T-pose 프레임으로 process_frame()을 60회 호출하면
    Then is_calibrated가 True이어야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — 안내 메시지
  # ---------------------------------------------------------------

  Scenario: idle 상태 메시지
    Given CalibrationManager가 idle 상태이다
    When process_frame()을 호출하면
    Then 메시지에 "T-pose" 안내가 포함되어야 한다

  Scenario: collecting 상태 메시지
    Given CalibrationManager가 collecting 상태이다
    When 현재 상태 메시지를 확인하면
    Then 메시지에 "유지" 안내가 포함되어야 한다

  Scenario: complete 상태 메시지
    Given CalibrationManager가 complete 상태이다
    When 현재 상태 메시지를 확인하면
    Then 메시지에 "완료" 안내가 포함되어야 한다

  # ---------------------------------------------------------------
  # RecalibrationTrigger — 초기 상태
  # ---------------------------------------------------------------

  Scenario: RecalibrationTrigger 기본 생성
    Given RecalibrationTrigger가 기본 파라미터로 생성되어 있다
    When update()를 정상 값으로 호출하면
    Then 재캘리브레이션이 필요하지 않아야 한다

  # ---------------------------------------------------------------
  # RecalibrationTrigger — 키 드리프트 감지
  # ---------------------------------------------------------------

  Scenario: 키 드리프트 5cm 이상이 5초 연속이면 재캘리브레이션 트리거
    Given RecalibrationTrigger가 height_drift_cm=5.0, height_drift_seconds=5.0으로 생성되어 있다
    And 참조 키가 170.0cm이다
    When 현재 키 180.0cm(드리프트 10cm)로 5초 동안 update()를 호출하면
    Then 재캘리브레이션이 필요해야 한다

  Scenario: 키 드리프트가 5cm 미만이면 트리거 안됨
    Given RecalibrationTrigger가 height_drift_cm=5.0으로 생성되어 있다
    And 참조 키가 170.0cm이다
    When 현재 키 173.0cm(드리프트 3cm)로 5초 동안 update()를 호출하면
    Then 재캘리브레이션이 필요하지 않아야 한다

  Scenario: 키 드리프트가 5초 미만이면 트리거 안됨
    Given RecalibrationTrigger가 height_drift_seconds=5.0으로 생성되어 있다
    And 참조 키가 170.0cm이다
    When 현재 키 180.0cm(드리프트 10cm)로 3초만 update()를 호출하면
    Then 재캘리브레이션이 필요하지 않아야 한다

  Scenario: 키 드리프트 중간에 정상으로 복귀하면 타이머 리셋
    Given RecalibrationTrigger가 생성되어 있다
    And 4초 동안 키 드리프트가 지속되었다
    When 정상 키로 한 프레임 업데이트 후 다시 드리프트가 시작되면
    Then 타이머가 리셋되어 5초를 다시 카운트해야 한다

  # ---------------------------------------------------------------
  # RecalibrationTrigger — Depth 유효율 저하 감지
  # ---------------------------------------------------------------

  Scenario: Depth 유효율 80% 미만이 3초 연속이면 재캘리브레이션 트리거
    Given RecalibrationTrigger가 depth_valid_threshold=0.8, depth_invalid_seconds=3.0으로 생성되어 있다
    When depth_valid_ratio=0.5로 3초 동안 update()를 호출하면
    Then 재캘리브레이션이 필요해야 한다

  Scenario: Depth 유효율이 80% 이상이면 트리거 안됨
    Given RecalibrationTrigger가 depth_valid_threshold=0.8로 생성되어 있다
    When depth_valid_ratio=0.9로 3초 동안 update()를 호출하면
    Then 재캘리브레이션이 필요하지 않아야 한다

  Scenario: Depth 유효율 저하가 3초 미만이면 트리거 안됨
    Given RecalibrationTrigger가 depth_invalid_seconds=3.0으로 생성되어 있다
    When depth_valid_ratio=0.5로 2초만 update()를 호출하면
    Then 재캘리브레이션이 필요하지 않아야 한다

  # ---------------------------------------------------------------
  # RecalibrationTrigger — reset()
  # ---------------------------------------------------------------

  Scenario: RecalibrationTrigger reset() 호출 시 타이머 초기화
    Given RecalibrationTrigger에 드리프트 타이머가 누적된 상태이다
    When reset()을 호출하면
    Then 모든 내부 타이머가 초기화되어야 한다
    And 다음 update()에서 재캘리브레이션이 필요하지 않아야 한다

  # ---------------------------------------------------------------
  # CalibrationManager — check_recalibration_needed 통합
  # ---------------------------------------------------------------

  Scenario: CalibrationManager에서 재캘리브레이션 필요 여부 확인
    Given CalibrationManager가 complete 상태이다
    And RecalibrationTrigger가 내부에 설정되어 있다
    When check_recalibration_needed()를 키 드리프트 조건으로 호출하면
    Then 재캘리브레이션 필요 여부를 올바르게 반환해야 한다

  # ---------------------------------------------------------------
  # 통합 시나리오
  # ---------------------------------------------------------------

  Scenario: 전체 캘리브레이션 워크플로우
    Given CalibrationManager가 모든 의존성과 함께 초기화되어 있다
    When idle → collecting → complete 전체 시퀀스를 실행하면
    Then 최종 is_calibrated가 True이어야 한다
    And 키 추정, 선형 치수, HMR 추론이 모두 수행되어야 한다

  Scenario: 캘리브레이션 → 재캘리브레이션 트리거 → 리셋 → 재캘리브레이션
    Given CalibrationManager가 complete 상태이다
    When 키 드리프트로 재캘리브레이션이 트리거되면
    Then reset()이 호출되어 재캘리브레이션을 시작할 수 있어야 한다

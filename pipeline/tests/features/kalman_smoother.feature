Feature: 칼만 필터 키포인트 안정화 (KeypointSmoother)
  키포인트별 1D 칼만 필터를 적용하여 RTMPose 출력의 떨림을 안정화하고,
  추적 실패를 감지하여 파이프라인 안정성을 보장한다.

  Background:
    Given KeypointSmoother가 기본 설정으로 초기화된 상태

  Scenario: 노이즈 있는 키포인트 안정화
    Given 고정된 참값 주위에 노이즈가 추가된 키포인트 시퀀스가 주어졌을 때
    When smooth()를 연속 호출하면
    Then 출력의 분산이 입력의 분산보다 작아야 한다

  Scenario: 키포인트 형태 유지
    Given [K, 3] 형태의 키포인트가 주어졌을 때
    When smooth()를 호출하면
    Then 반환값의 형태도 [K, 3]이어야 한다
    And dtype은 float32이어야 한다

  Scenario: confidence 유지
    Given 키포인트의 confidence 값이 주어졌을 때
    When smooth()를 호출하면
    Then 원본 confidence 값이 그대로 유지되어야 한다

  Scenario: 저 confidence 키포인트 예측만 수행
    Given 특정 키포인트의 confidence가 min_confidence 미만일 때
    When smooth()를 호출하면
    Then 해당 키포인트는 관측 업데이트 없이 예측만 수행되어야 한다
    And 이전 예측값에 가까운 값이 반환되어야 한다

  Scenario: 추적 실패 감지
    Given 3프레임 연속 평균 confidence가 min_confidence 미만일 때
    When is_tracking_lost를 확인하면
    Then True를 반환해야 한다

  Scenario: 추적 복구
    Given 추적이 실패한 상태에서
    When 평균 confidence가 min_confidence 이상인 프레임이 입력되면
    Then is_tracking_lost는 False로 복구되어야 한다

  Scenario: 필터 리셋
    Given 필터에 여러 프레임이 입력된 상태에서
    When reset()을 호출하면
    Then 필터 상태가 초기화되어야 한다
    And is_tracking_lost는 False이어야 한다

  Scenario: 급격한 위치 변화에 대한 적응
    Given 키포인트가 갑자기 큰 폭으로 이동했을 때
    When smooth()를 연속 호출하면
    Then 필터가 새로운 위치에 수렴해야 한다

  Scenario: 첫 프레임 초기화
    Given 필터가 초기화된 직후
    When 첫 번째 프레임으로 smooth()를 호출하면
    Then 입력값을 그대로 반환해야 한다

  Scenario: VisionTracker 통합 — smooth 옵션 활성화
    Given VisionTracker가 smooth=True로 초기화된 상태
    When infer()를 호출하면
    Then 반환된 VisionOutput의 keypoints_2d가 스무딩 처리되어야 한다

  Scenario: VisionTracker 통합 — smooth 옵션 비활성화
    Given VisionTracker가 smooth=False로 초기화된 상태
    When infer()를 호출하면
    Then 반환된 VisionOutput의 keypoints_2d가 원본 그대로여야 한다

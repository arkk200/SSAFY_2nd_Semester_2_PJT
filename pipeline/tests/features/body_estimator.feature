Feature: Body State Estimator (DATA-014)
  2D RTMPose 키포인트와 깊이 정보를 결합하여 3D 신체 상태(BodyState)를 추정한다.
  관절 위치, 속도, 동작 크기(motion_amplitude)를 산출한다.

  Background:
    Given BodyStateEstimator가 생성되어 있다

  Scenario: 첫 프레임에서 3D 관절 위치 추정 (Depth 있음)
    Given 유효한 VisionOutput(17개 키포인트)이 주어졌다
    And 유효한 Depth 맵이 주어졌다
    When update()를 호출하면
    Then BodyState.joint_positions_3d는 [17, 3] 형태이어야 한다
    And BodyState.person_detected는 True이어야 한다

  Scenario: 첫 프레임에서 속도는 0
    Given 유효한 VisionOutput이 주어졌다
    And 유효한 Depth 맵이 주어졌다
    When 첫 번째 update()를 호출하면
    Then BodyState.joint_velocities는 모두 0이어야 한다
    And motion_amplitude는 0.0이어야 한다

  Scenario: 두 번째 프레임에서 속도 계산
    Given 첫 번째 프레임의 관절 위치가 처리되었다
    And 두 번째 프레임에서 관절 위치가 변경되었다
    When 두 번째 update()를 호출하면
    Then joint_velocities는 (현재_위치 - 이전_위치) / dt이어야 한다
    And motion_amplitude는 0보다 커야 한다

  Scenario: motion_amplitude 범위 검증
    Given 여러 프레임이 처리되었다
    When motion_amplitude를 확인하면
    Then 값은 0.0 이상 1.0 이하이어야 한다

  Scenario: 큰 동작 시 motion_amplitude가 높음
    Given 첫 번째 프레임의 관절 위치가 처리되었다
    And 두 번째 프레임에서 관절 위치가 크게 변경되었다
    When 두 번째 update()를 호출하면
    Then motion_amplitude는 작은 동작보다 커야 한다

  Scenario: Depth 없이 2D 키포인트만으로 BodyState 생성
    Given 유효한 VisionOutput이 주어졌다
    And depth_map이 None이다
    When update()를 호출하면
    Then BodyState.joint_positions_3d는 [17, 3] 형태이어야 한다
    And Z 좌표는 모두 0.0이어야 한다
    And BodyState.person_detected는 True이어야 한다

  Scenario: 빈 VisionOutput 처리 (인물 미검출)
    Given confidence가 0.0인 빈 VisionOutput이 주어졌다
    When update()를 호출하면
    Then BodyState.person_detected는 False이어야 한다
    And joint_positions_3d는 모두 0이어야 한다

  Scenario: reset() 호출 시 상태 초기화
    Given 여러 프레임이 처리된 상태이다
    When reset()를 호출하면
    Then is_initialized는 False이어야 한다
    And 다음 update()에서 속도는 0이어야 한다

  Scenario: is_initialized 속성
    Given 아직 update()를 호출하지 않았다
    Then is_initialized는 False이어야 한다
    When update()를 한 번 호출하면
    Then is_initialized는 True이어야 한다

  Scenario: DepthDeprojector 연동
    Given DepthDeprojector가 설정된 BodyStateEstimator가 있다
    And 유효한 VisionOutput과 Depth 맵이 주어졌다
    When update()를 호출하면
    Then DepthDeprojector를 통해 3D 좌표가 계산되어야 한다

  Scenario: 타임스탬프 기록
    Given 유효한 VisionOutput이 주어졌다
    When update()를 호출하면
    Then BodyState.timestamp는 0.0보다 커야 한다

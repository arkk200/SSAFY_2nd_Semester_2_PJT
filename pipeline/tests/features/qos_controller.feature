Feature: QoS 컨트롤러 (FPS 기반 5단계 품질 자동 조절)
  FPS를 모니터링하여 파이프라인 품질 레벨을 자동으로 강등/승격한다.
  히스테리시스를 적용하여 빠른 레벨 진동을 방지한다.

  Background:
    Given 기본 설정의 QoSController가 생성되어 있다
    And 목표 FPS는 30.0이다

  # --- 초기 상태 ---

  Scenario: 초기 상태는 ULTRA 레벨
    Then 현재 레벨은 ULTRA이다

  Scenario: 초기 FPS는 0.0
    Then 현재 FPS는 0.0이다

  # --- FPS 측정 ---

  Scenario: 프레임 기록 후 FPS 계산
    Given 30fps로 프레임 60개를 기록한다
    Then 현재 FPS는 약 30.0이다

  Scenario: 슬라이딩 윈도우 내 FPS만 반영
    Given 10fps로 프레임 30개를 기록한다
    And 이후 60fps로 프레임 60개를 기록한다
    Then 현재 FPS는 약 60.0이다

  # --- 강등 로직 ---

  Scenario: FPS가 ULTRA 기준 미달 시 HIGH로 강등
    Given 현재 레벨이 ULTRA이고 FPS가 25이다
    When adjust를 호출한다
    Then 현재 레벨은 HIGH이다

  Scenario: FPS가 HIGH 기준 미달 시 MEDIUM으로 강등
    Given 현재 레벨이 HIGH이고 FPS가 20이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 MEDIUM이다

  Scenario: FPS가 MEDIUM 기준 미달 시 LOW로 강등
    Given 현재 레벨이 MEDIUM이고 FPS가 15이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 LOW이다

  Scenario: FPS가 LOW 기준 미달 시 MINIMAL로 강등
    Given 현재 레벨이 LOW이고 FPS가 10이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 MINIMAL이다

  Scenario: MINIMAL 레벨에서는 더 이상 강등 불가
    Given 현재 레벨이 MINIMAL이고 FPS가 5이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 MINIMAL이다

  # --- 승격 로직 ---

  Scenario: FPS가 상위 레벨 기준 + 여유(2fps) 이상이면 승격
    Given 현재 레벨이 HIGH이고 FPS가 30이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 ULTRA이다

  Scenario: FPS가 상위 기준 미달이면 승격 불가
    Given 현재 레벨이 HIGH이고 FPS가 29이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 HIGH이다

  Scenario: ULTRA 레벨에서는 더 이상 승격 불가
    Given 현재 레벨이 ULTRA이고 FPS가 60이다
    When adjust를 호출한다
    Then 현재 레벨은 ULTRA이다

  # --- 점진적 변경 (한 번에 1단계) ---

  Scenario: 한 번에 1단계만 강등
    Given 현재 레벨이 ULTRA이고 FPS가 5이다
    When adjust를 호출한다
    Then 현재 레벨은 HIGH이다

  Scenario: 한 번에 1단계만 승격
    Given 현재 레벨이 LOW이고 FPS가 60이다
    And 히스테리시스 시간이 경과했다
    When adjust를 호출한다
    Then 현재 레벨은 MEDIUM이다

  # --- 히스테리시스 ---

  Scenario: 히스테리시스 시간 내 재변경 금지
    Given 현재 레벨이 ULTRA이고 FPS가 20이다
    When adjust를 호출하여 강등시킨다
    And FPS를 15로 변경한다
    And 히스테리시스 시간 내에 adjust를 호출한다
    Then 현재 레벨은 HIGH이다

  Scenario: 히스테리시스 경과 후 변경 가능
    Given 현재 레벨이 ULTRA이고 FPS가 20이다
    When adjust를 호출하여 강등시킨다
    And FPS를 15로 변경한다
    And 히스테리시스 시간이 경과한 후 adjust를 호출한다
    Then 현재 레벨은 MEDIUM이다

  # --- 리셋 ---

  Scenario: reset 호출 시 ULTRA로 복귀
    Given 현재 레벨이 MINIMAL이다
    When reset을 호출한다
    Then 현재 레벨은 ULTRA이다
    And 현재 FPS는 0.0이다

  # --- QoS 파라미터 매핑 ---

  Scenario: 각 레벨에 올바른 파이프라인 파라미터가 매핑됨
    Then ULTRA 레벨의 vision_skip은 1이다
    And ULTRA 레벨의 physics_substeps는 4이다
    And ULTRA 레벨의 render_scale은 1.0이다
    And MINIMAL 레벨의 vision_skip은 4이다
    And MINIMAL 레벨의 physics_substeps는 0이다
    And MINIMAL 레벨의 render_scale은 0.25이다

  # --- FPS 기준 충족 시 레벨 유지 ---

  Scenario: FPS가 현재 레벨 기준 충족 시 레벨 유지
    Given 현재 레벨이 ULTRA이고 FPS가 30이다
    When adjust를 호출한다
    Then 현재 레벨은 ULTRA이다

Feature: 물리 엔진 안정화
  XPBD compliance/damping 튜닝, 관통 모니터링, 메쉬 떨림 감소를 통해
  물리 시뮬레이션의 안정성을 자동으로 유지한다.

  Background:
    Given 물리 안정화기가 기본 설정으로 생성되어 있다

  # --------------------------------------------------------------------------
  # StabilityReport 시나리오
  # --------------------------------------------------------------------------

  Scenario: 안정 상태 메트릭 수집
    Given 정점 이동이 없는 안정 메쉬가 준비되어 있다
    When monitor_step으로 안정성을 측정한다
    Then StabilityReport의 is_stable이 True여야 한다
    And 발견된 문제 목록이 비어 있어야 한다

  Scenario: 관통률 초과 감지
    When 관통률 5%로 monitor_step을 호출한다
    Then StabilityReport의 is_stable이 False여야 한다
    And 문제 목록에 관통률 초과가 포함되어야 한다

  Scenario: 스텝 시간 초과 감지
    When 스텝 시간 12ms로 monitor_step을 호출한다
    Then StabilityReport의 is_stable이 False여야 한다
    And 문제 목록에 스텝 시간 초과가 포함되어야 한다

  Scenario: 메쉬 떨림 감지
    Given 정점이 매 프레임 큰 진동을 보이는 메쉬가 준비되어 있다
    When 떨림 윈도우만큼 monitor_step을 반복한다
    Then StabilityReport의 jitter_magnitude가 임계값을 초과해야 한다
    And 문제 목록에 떨림 초과가 포함되어야 한다

  Scenario: NaN/Inf 발산 감지
    When NaN이 포함된 정점으로 monitor_step을 호출한다
    Then StabilityReport의 is_stable이 False여야 한다
    And 문제 목록에 발산 감지가 포함되어야 한다

  Scenario: 최대 정점 이동량 초과 감지
    When 정점이 비정상적으로 큰 이동량을 보이는 경우 monitor_step을 호출한다
    Then StabilityReport의 max_vertex_displacement가 임계값을 초과해야 한다
    And 문제 목록에 최대 이동량 초과가 포함되어야 한다

  # --------------------------------------------------------------------------
  # PhysicsStabilizer 상태 관리 시나리오
  # --------------------------------------------------------------------------

  Scenario: is_stable 속성 — 안정 상태
    Given 안정적인 monitor_step이 여러 번 호출되었다
    Then is_stable 속성이 True여야 한다

  Scenario: is_stable 속성 — 불안정 상태
    When 관통률 5%로 monitor_step을 호출한다
    Then is_stable 속성이 False여야 한다

  Scenario: reset으로 모니터링 상태 초기화
    Given 불안정 상태가 기록되어 있다
    When reset을 호출한다
    Then is_stable 속성이 True여야 한다

  # --------------------------------------------------------------------------
  # DampingTuner 시나리오
  # --------------------------------------------------------------------------

  Scenario: 떨림 증가 시 damping 증가 제안
    Given DampingTuner가 초기 damping 0.01로 생성되어 있다
    When 떨림이 높고 관통이 낮을 때 suggest_damping을 호출한다
    Then 제안된 damping이 현재보다 높아야 한다
    And 제안값이 max_damping 이내여야 한다

  Scenario: 떨림 감소 시 damping 유지 또는 감소 제안
    Given DampingTuner가 초기 damping 0.05로 생성되어 있다
    When 떨림이 낮고 관통이 낮을 때 suggest_damping을 호출한다
    Then 제안된 damping이 현재 이하여야 한다
    And 제안값이 min_damping 이상이어야 한다

  Scenario: damping 범위 클램핑
    Given DampingTuner가 min_damping=0.001, max_damping=0.1로 생성되어 있다
    When 극단적 떨림으로 suggest_damping을 호출한다
    Then 제안값이 min_damping과 max_damping 범위 이내여야 한다

  # --------------------------------------------------------------------------
  # SubstepAdapter 시나리오
  # --------------------------------------------------------------------------

  Scenario: 관통 증가 시 substep 증가 제안
    Given SubstepAdapter가 기본 설정으로 생성되어 있다
    When 관통률이 높고 스텝 시간이 여유 있을 때 suggest_substeps를 호출한다
    Then 제안된 substep이 현재보다 높아야 한다
    And 제안값이 max_substeps 이내여야 한다

  Scenario: 스텝 시간 초과 시 substep 감소 제안
    Given SubstepAdapter가 기본 설정으로 생성되어 있다
    When 스텝 시간이 목표를 초과할 때 suggest_substeps를 호출한다
    Then 제안된 substep이 감소되어야 한다
    And 제안값이 min_substeps 이상이어야 한다

  Scenario: substep 범위 클램핑
    Given SubstepAdapter가 min_substeps=1, max_substeps=8로 생성되어 있다
    When 극단적 관통률로 suggest_substeps를 호출한다
    Then 제안값이 1과 8 사이여야 한다

  # --------------------------------------------------------------------------
  # auto_tune 통합 시나리오
  # --------------------------------------------------------------------------

  Scenario: 떨림 문제 시 damping 파라미터 자동 조정
    Given 떨림이 높은 StabilityReport가 준비되어 있다
    When auto_tune을 호출한다
    Then 반환된 파라미터에 damping이 포함되어야 한다
    And damping 값이 기본값보다 높아야 한다

  Scenario: 관통 문제 시 substep 파라미터 자동 조정
    Given 관통률이 높은 StabilityReport가 준비되어 있다
    When auto_tune을 호출한다
    Then 반환된 파라미터에 substeps가 포함되어야 한다
    And substeps 값이 기본값보다 높아야 한다

  Scenario: 안정 상태에서는 파라미터 변경 없음
    Given 안정적인 StabilityReport가 준비되어 있다
    When auto_tune을 호출한다
    Then 반환된 파라미터가 비어 있어야 한다

  # --------------------------------------------------------------------------
  # 연속 시뮬레이션 안정성 시나리오
  # --------------------------------------------------------------------------

  Scenario: 300프레임 연속 안정성 유지
    Given 약간의 노이즈가 있는 시뮬레이션 데이터가 준비되어 있다
    When 300프레임 동안 monitor_step을 반복한다
    Then 모든 프레임에서 is_stable이 True여야 한다

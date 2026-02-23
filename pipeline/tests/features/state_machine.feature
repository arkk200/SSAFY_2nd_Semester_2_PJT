Feature: 미러 UI 상태 전환
  미러 디스플레이의 상태(IDLE, CALIBRATING, FITTING, SIZE_CHANGING, GARMENT_CHANGING)를
  이벤트 기반으로 전환하고, 전환 시 콜백을 호출한다.

  # -----------------------------------------------------------------------
  # MirrorStateMachine 기본 전환
  # -----------------------------------------------------------------------

  Scenario: 초기 상태는 IDLE이다
    Given 상태 머신이 생성되면
    Then 현재 상태는 IDLE이어야 한다
    And 피팅 가능 상태가 아니어야 한다

  Scenario: 사람 감지 시 IDLE에서 CALIBRATING으로 전환
    Given 상태 머신이 IDLE 상태이다
    When 사람이 감지된다
    Then 현재 상태는 CALIBRATING이어야 한다

  Scenario: 캘리브레이션 완료 시 FITTING으로 전환
    Given 상태 머신이 CALIBRATING 상태이다
    When 캘리브레이션이 완료된다
    Then 현재 상태는 FITTING이어야 한다
    And 피팅 가능 상태여야 한다

  Scenario: 사이즈 변경 시 FITTING에서 SIZE_CHANGING으로 전환
    Given 상태 머신이 FITTING 상태이다
    When 사이즈를 "L"로 변경한다
    Then 현재 상태는 SIZE_CHANGING이어야 한다
    And 피팅 가능 상태가 아니어야 한다

  Scenario: 사이즈 변경 완료 시 FITTING으로 복귀
    Given 상태 머신이 SIZE_CHANGING 상태이다
    When 사이즈 변경이 완료된다
    Then 현재 상태는 FITTING이어야 한다

  Scenario: 의류 변경 시 FITTING에서 GARMENT_CHANGING으로 전환
    Given 상태 머신이 FITTING 상태이다
    When 의류를 "garment-001"로 변경한다
    Then 현재 상태는 GARMENT_CHANGING이어야 한다

  Scenario: 의류 변경 완료 시 FITTING으로 복귀
    Given 상태 머신이 GARMENT_CHANGING 상태이다
    When 의류 변경이 완료된다
    Then 현재 상태는 FITTING이어야 한다

  Scenario: FITTING에서 재캘리브레이션 전환
    Given 상태 머신이 FITTING 상태이다
    When 재캘리브레이션을 요청한다
    Then 현재 상태는 CALIBRATING이어야 한다

  Scenario: 사람 이탈 시 어떤 상태에서든 IDLE로 전환
    Given 상태 머신이 FITTING 상태이다
    When 사람이 사라진다
    Then 현재 상태는 IDLE이어야 한다

  Scenario: CALIBRATING 중 사람 이탈
    Given 상태 머신이 CALIBRATING 상태이다
    When 사람이 사라진다
    Then 현재 상태는 IDLE이어야 한다

  Scenario: SIZE_CHANGING 중 사람 이탈
    Given 상태 머신이 SIZE_CHANGING 상태이다
    When 사람이 사라진다
    Then 현재 상태는 IDLE이어야 한다

  # -----------------------------------------------------------------------
  # 유효하지 않은 전환 (무시)
  # -----------------------------------------------------------------------

  Scenario: IDLE 상태에서 캘리브레이션 완료는 무시된다
    Given 상태 머신이 IDLE 상태이다
    When 캘리브레이션이 완료된다
    Then 현재 상태는 IDLE이어야 한다

  Scenario: CALIBRATING 상태에서 사이즈 변경은 무시된다
    Given 상태 머신이 CALIBRATING 상태이다
    When 사이즈를 "L"로 변경한다
    Then 현재 상태는 CALIBRATING이어야 한다

  Scenario: IDLE 상태에서 의류 변경은 무시된다
    Given 상태 머신이 IDLE 상태이다
    When 의류를 "garment-001"로 변경한다
    Then 현재 상태는 IDLE이어야 한다

  # -----------------------------------------------------------------------
  # 콜백 (옵저버)
  # -----------------------------------------------------------------------

  Scenario: 상태 전환 시 콜백이 호출된다
    Given 상태 머신에 상태 변경 콜백이 등록되어 있다
    When 사람이 감지된다
    Then 콜백이 (IDLE, CALIBRATING) 인자로 호출되어야 한다

  Scenario: 유효하지 않은 전환 시 콜백이 호출되지 않는다
    Given 상태 머신이 IDLE 상태이고 콜백이 등록되어 있다
    When 캘리브레이션이 완료된다
    Then 콜백이 호출되지 않아야 한다

  # -----------------------------------------------------------------------
  # TransitionManager
  # -----------------------------------------------------------------------

  Scenario: TransitionManager 초기 상태
    Given TransitionManager가 생성되면
    Then 전환 중이 아니어야 한다
    And 전환 진행률은 0.0이어야 한다

  Scenario: 사이즈 전환 시작
    Given TransitionManager가 생성된 상태이다
    When 사이즈 전환을 "L"로 시작한다
    Then 전환 중이어야 한다
    And 전환 유형은 "size"이어야 한다
    And 전환 대상은 "L"이어야 한다

  Scenario: 의류 전환 시작
    Given TransitionManager가 생성된 상태이다
    When 의류 전환을 "garment-002"로 시작한다
    Then 전환 중이어야 한다
    And 전환 유형은 "garment"이어야 한다

  Scenario: 전환 진행률 업데이트
    Given TransitionManager에서 전환이 진행 중이다
    When 경과 시간이 fade_duration의 절반이면
    Then 전환 진행률은 약 0.5이어야 한다

  Scenario: 전환 완료
    Given TransitionManager에서 전환이 진행 중이다
    When 경과 시간이 fade_duration을 초과하면
    Then 전환 진행률은 1.0이어야 한다
    And 전환이 완료 상태여야 한다

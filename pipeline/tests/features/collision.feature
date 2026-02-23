Feature: Body SDF 충돌 처리
  SMPL/간이 타원체 기반 신체 SDF(Signed Distance Field)를 구축하고,
  XPBD 호환 위치 기반 투영으로 의류 메쉬-신체 충돌을 처리한다.

  Background:
    Given COCO 17 키포인트 형식의 관절 위치가 준비되어 있다

  # --------------------------------------------------------------------------
  # BodySDF 시나리오
  # --------------------------------------------------------------------------

  Scenario: 타원체 모델 초기화
    When BodySDF를 생성한다
    Then 10개의 신체 부위 타원체가 초기화되어야 한다

  Scenario: 관절 위치 기반 타원체 갱신
    Given BodySDF가 생성되어 있다
    When 관절 위치를 업데이트한다
    Then 각 타원체의 중심과 반지름이 관절 위치에 맞게 갱신되어야 한다

  Scenario: SDF 쿼리 — 신체 내부 점
    Given BodySDF에 관절 위치가 설정되어 있다
    When 신체 내부 점의 SDF를 쿼리한다
    Then SDF 값이 음수여야 한다

  Scenario: SDF 쿼리 — 신체 외부 점
    Given BodySDF에 관절 위치가 설정되어 있다
    When 신체 외부 점의 SDF를 쿼리한다
    Then SDF 값이 양수여야 한다

  Scenario: SDF 그래디언트 방향
    Given BodySDF에 관절 위치가 설정되어 있다
    When 표면 근처 점의 그래디언트를 계산한다
    Then 그래디언트는 표면 법선 방향(외향)이어야 한다

  Scenario: SDF 그래디언트 크기
    Given BodySDF에 관절 위치가 설정되어 있다
    When 임의 점의 그래디언트를 계산한다
    Then 그래디언트의 크기는 대략 1에 가까워야 한다

  # --------------------------------------------------------------------------
  # CollisionHandler 시나리오
  # --------------------------------------------------------------------------

  Scenario: 관통 정점 투영
    Given BodySDF에 관절 위치가 설정되어 있다
    And CollisionHandler가 margin=0.005로 생성되어 있다
    When 신체를 관통하는 정점들을 resolve한다
    Then 관통 정점이 표면 + margin 위치로 투영되어야 한다

  Scenario: 비관통 정점은 변경되지 않음
    Given BodySDF에 관절 위치가 설정되어 있다
    And CollisionHandler가 생성되어 있다
    When 신체 외부의 충분히 먼 정점들을 resolve한다
    Then 정점 좌표가 변경되지 않아야 한다

  Scenario: 관통률 계산
    Given BodySDF에 관절 위치가 설정되어 있다
    And CollisionHandler가 생성되어 있다
    When 일부 관통 정점이 포함된 메쉬를 resolve한다
    Then 관통률이 0과 1 사이여야 한다
    And penetration_ratio 속성으로 조회할 수 있어야 한다

  Scenario: 관통률 5% 이내 달성
    Given BodySDF에 관절 위치가 설정되어 있다
    And CollisionHandler가 생성되어 있다
    When 신체 주변 의류 메쉬를 resolve한다
    Then resolve 후 관통률이 5% 이내여야 한다

  Scenario: 빈 정점 배열 처리
    Given BodySDF에 관절 위치가 설정되어 있다
    And CollisionHandler가 생성되어 있다
    When 빈 정점 배열을 resolve한다
    Then 빈 배열과 관통률 0.0을 반환해야 한다

  Scenario: 여러 타원체 Union SDF
    Given BodySDF에 관절 위치가 설정되어 있다
    When 두 타원체 사이 점의 SDF를 쿼리한다
    Then SDF는 가장 가까운 타원체까지의 거리여야 한다

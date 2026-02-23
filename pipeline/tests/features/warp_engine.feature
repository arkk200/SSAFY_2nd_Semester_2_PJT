Feature: Warp XPBD 천 시뮬레이션
  NVIDIA Warp 기반 XPBD 솔버로 의류 메쉬의 물리 시뮬레이션을 수행한다.
  중력, 거리 제약, 바닥 충돌, 감쇠를 포함하는 기초 천 시뮬레이션을 제공한다.

  Background:
    Given 간소화된 의류 메쉬(정점, 삼각형)가 준비되어 있다

  Scenario: 메쉬 로드
    When WarpClothEngine에 메쉬를 로드한다
    Then 정점 수와 삼각형 수가 원본과 일치해야 한다
    And 내부 GPU 버퍼가 할당되어야 한다

  Scenario: 중력 적용
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 물리 스텝을 1회 실행한다
    Then 모든 정점의 y좌표가 초기 위치보다 감소해야 한다

  Scenario: 바닥 충돌 평면
    Given WarpClothEngine에 메쉬가 로드되어 있다
    And 바닥 평면이 y=0에 설정되어 있다
    When 물리 스텝을 충분히 실행하여 메쉬가 낙하한다
    Then 모든 정점의 y좌표가 0 이상이어야 한다

  Scenario: 거리 제약 유지
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 물리 스텝을 10회 실행한다
    Then 엣지 길이의 변화율이 원본 대비 20% 이내여야 한다

  Scenario: 시간 스텝 성능
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 물리 스텝을 1회 실행한다
    Then 소요 시간이 10ms 미만이어야 한다

  Scenario: 리셋 기능
    Given WarpClothEngine에 메쉬가 로드되어 있다
    And 물리 스텝을 여러 회 실행하여 정점이 이동한 상태이다
    When 엔진을 리셋한다
    Then 정점 좌표가 초기 상태로 복원되어야 한다

  Scenario: 감쇠 효과
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 물리 스텝을 연속 실행한다
    Then 정점의 속도가 시간이 지남에 따라 감소해야 한다

  Scenario: PhysicsOutput 타입 반환
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 물리 스텝을 실행하고 결과를 조회한다
    Then vertices 속성은 numpy 배열이어야 한다
    And 배열의 shape는 (정점수, 3)이어야 한다

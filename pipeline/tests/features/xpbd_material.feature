Feature: XPBD 솔버 재질 파라미터 매핑
  재질 프리셋(knit, cotton_woven, stretch_blend 등)의 물리 파라미터를
  XPBD 제약(거리, 굽힘, 전단)에 매핑하여 재질별 시뮬레이션 결과를 차별화한다.

  Background:
    Given 10x10 그리드 천 메쉬가 준비되어 있다

  Scenario: 재질 프리셋 로드
    Given "cotton_woven" 재질 프리셋이 정의되어 있다
    When 프리셋을 MaterialPreset으로 로드한다
    Then stretch, bending, shear, density 속성을 가져야 한다

  Scenario: 재질 파라미터를 엔진에 적용
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When "cotton_woven" 재질을 엔진에 적용한다
    Then 엔진의 거리 제약 강성이 재질의 stretch 값에 기반해야 한다
    And 엔진의 굽힘 제약 강성이 재질의 bending 값에 기반해야 한다
    And 엔진의 전단 제약 강성이 재질의 shear 값에 기반해야 한다
    And 입자 질량이 재질의 density 값에 기반해야 한다

  Scenario: 서브스텝 분할
    Given WarpClothEngine에 메쉬가 로드되어 있다
    And 서브스텝 수가 4로 설정되어 있다
    When dt=1/60으로 물리 스텝을 실행한다
    Then 내부적으로 4번의 서브스텝이 실행되어야 한다
    And 각 서브스텝의 dt는 원래 dt의 1/4이어야 한다

  Scenario: 높은 stretch 재질은 덜 늘어남
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When "cotton_woven"(낮은 신축성) 재질로 시뮬레이션한다
    And "stretch_blend"(높은 신축성) 재질로 시뮬레이션한다
    Then cotton_woven의 엣지 길이 변화가 stretch_blend보다 작아야 한다

  Scenario: 높은 bending 재질은 굽힘에 저항
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When "cotton_woven"(높은 굽힘 강성) 재질로 시뮬레이션한다
    And "knit"(낮은 굽힘 강성) 재질로 시뮬레이션한다
    Then cotton_woven의 인접 삼각형 각도 변화가 knit보다 작아야 한다

  Scenario: density에 따른 낙하 속도 차이
    Given WarpClothEngine에 메쉬가 로드되어 있다
    When 높은 density 재질로 시뮬레이션한다
    And 낮은 density 재질로 시뮬레이션한다
    Then 높은 density 재질의 낙하 거리가 더 커야 한다

  Scenario: 재질 미적용 시 기본값 동작
    Given WarpClothEngine에 메쉬가 로드되어 있다
    And 재질을 적용하지 않았다
    When 물리 스텝을 실행한다
    Then 기존 기본 파라미터로 동작해야 한다
    And 기존 테스트가 모두 통과해야 한다

  Scenario: 안정성 검증
    Given WarpClothEngine에 메쉬가 로드되어 있다
    And "knit" 재질을 적용한다
    When 물리 스텝을 100회 실행한다
    Then 모든 정점에 NaN 또는 Inf가 없어야 한다
    And 모든 정점이 바닥 위에 있어야 한다

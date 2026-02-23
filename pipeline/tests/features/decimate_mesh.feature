Feature: 의류 메쉬 간소화
  고해상도 의류 메쉬를 500-1000 vertex로 간소화한다.

  Scenario: 메쉬 간소화 정의 검증
    Then 3종 간소화 대상이 정의되어야 한다
    And 각 대상에 입력/출력 파일명이 있어야 한다
    And 타겟 정점 수가 500-1000 범위이어야 한다

  Scenario: Open3D 기반 간소화
    Given 원본 메쉬 파일이 존재한다
    When simplify_mesh()를 호출한다
    Then 간소화된 메쉬의 정점 수가 타겟 이하이어야 한다

  Scenario: Open3D 미설치 시 안전 처리
    Given Open3D가 설치되지 않았다
    When 간소화를 시도한다
    Then 에러 로그를 남기고 실패 카운트를 반환한다

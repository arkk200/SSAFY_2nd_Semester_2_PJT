Feature: 합성기 — 카메라 + 의류 블렌딩
  카메라 배경 영상 위에 의류 메쉬 렌더링 결과를 자연스럽게 합성한다.
  얼굴/손 보호 마스크를 적용하여 신체 위에 의류만 표시한다.

  Background:
    Given 1920×1080 RGB 카메라 프레임이 있다
    And 의류 메쉬가 OpenGL로 렌더링된 상태이다

  Scenario: 카메라 배경 위에 의류 합성
    When 합성기로 배경과 전경을 블렌딩한다
    Then 합성 결과 프레임의 크기는 원본과 동일하다
    And 합성 결과 프레임의 dtype은 uint8이다

  Scenario: 얼굴 보호 마스크 생성
    Given COCO 17 키포인트가 존재한다
    When 얼굴 보호 마스크를 생성한다
    Then 코, 눈, 귀 키포인트 주변 영역이 마스킹된다
    And 마스킹 영역에서는 카메라 원본이 그대로 보인다

  Scenario: 손 보호 마스크 생성
    Given COCO 17 키포인트가 존재한다
    When 손 보호 마스크를 생성한다
    Then 양쪽 손목 키포인트 주변 영역이 마스킹된다

  Scenario: Edge-aware 가우시안 블렌딩
    When 마스크 경계에 가우시안 블러를 적용한다
    Then 블렌딩 마스크의 값은 0.0~1.0 범위이다
    And 경계 영역이 부드럽게 전환된다

  Scenario: 키포인트 없이 합성
    Given 키포인트 정보가 없다
    When 합성기로 블렌딩한다
    Then 보호 마스크 없이 전체 영역을 블렌딩한다

  Scenario: 의류 렌더 결과가 없을 때
    Given 의류 렌더링 결과가 없다
    When 합성기로 블렌딩한다
    Then 카메라 원본 프레임을 그대로 반환한다

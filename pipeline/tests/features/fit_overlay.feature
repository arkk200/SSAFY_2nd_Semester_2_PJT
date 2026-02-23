Feature: QML 오버레이 — 부위별 핏 정보 표시
  핏 판정 결과를 반투명 오버레이로 실시간 표시한다.
  부위별 핏 클래스에 따라 색상을 구분한다.

  Background:
    Given FitResult 데이터가 존재한다

  Scenario: 부위별 핏 정보를 색상 코딩으로 표시
    Given 가슴=tight, 어깨=regular, 허리=relaxed, 소매=slim 핏 결과가 있다
    When 오버레이 모델을 업데이트한다
    Then 가슴 영역은 빨강 계열 색상이다
    And 어깨 영역은 초록 계열 색상이다
    And 허리 영역은 파랑 계열 색상이다
    And 소매 영역은 주황 계열 색상이다

  Scenario: 5단계 핏 클래스 색상 매핑
    When tight 클래스의 색상을 조회한다
    Then 빨강(#FF4444)이 반환된다
    When regular 클래스의 색상을 조회한다
    Then 초록(#44CC44)이 반환된다

  Scenario: FitResult 변경 시 실시간 갱신
    Given 초기 핏 결과가 표시 중이다
    When 새로운 FitResult로 업데이트한다
    Then 오버레이 데이터가 즉시 갱신된다
    And 부위별 표시가 새로운 핏 결과를 반영한다

  Scenario: 추천 사이즈 표시
    Given recommendation="L" 핏 결과가 있다
    When 오버레이 모델을 업데이트한다
    Then 추천 사이즈가 "L"로 표시된다

  Scenario: 신뢰도 표시
    Given confidence=0.85 핏 결과가 있다
    When 오버레이 모델을 업데이트한다
    Then 신뢰도가 85%로 표시된다

  Scenario: 핏 결과 없을 때
    Given FitResult가 없다
    When 오버레이를 렌더링한다
    Then 오버레이가 숨겨진다

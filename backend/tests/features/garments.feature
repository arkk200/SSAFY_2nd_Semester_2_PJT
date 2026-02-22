Feature: 의류 관리
  관리자가 의류를 등록, 조회, 수정, 삭제할 수 있다.

  Background:
    Given 활성 상태의 관리자 계정이 존재한다
    And 관리자로 로그인되어 있다

  Scenario: 의류 등록 성공
    When 유효한 의류 정보로 등록을 요청한다
    Then 응답 상태코드가 201이어야 한다
    And 응답에 의류 ID와 SKU 코드가 포함되어야 한다

  Scenario: 중복 SKU로 의류 등록 실패
    Given SKU "TST-DUP-001"인 의류가 이미 존재한다
    When 같은 SKU "TST-DUP-001"로 등록을 요청한다
    Then 응답 상태코드가 409이어야 한다

  Scenario: 의류 목록 조회 성공
    Given 의류 3건이 등록되어 있다
    When 의류 목록을 조회한다
    Then 응답 상태코드가 200이어야 한다
    And 응답의 items에 3건이 포함되어야 한다

  Scenario: 카테고리별 의류 목록 필터링
    Given 카테고리 "tshirt" 의류 2건과 "jacket" 의류 1건이 등록되어 있다
    When 카테고리 "tshirt"로 의류 목록을 필터링한다
    Then 응답의 items에 2건이 포함되어야 한다

  Scenario: SKU로 의류 상세 조회 성공
    Given SKU "TST-DETAIL-001"인 의류가 등록되어 있다
    When SKU "TST-DETAIL-001"로 의류 상세를 조회한다
    Then 응답 상태코드가 200이어야 한다
    And 응답에 사이즈 목록이 포함되어야 한다

  Scenario: 존재하지 않는 SKU로 조회 실패
    When 존재하지 않는 SKU "NONEXIST-001"로 의류 상세를 조회한다
    Then 응답 상태코드가 404이어야 한다

  Scenario: 의류 소프트 삭제 성공
    Given SKU "TST-DEL-001"인 의류가 등록되어 있다
    When 해당 의류를 삭제 요청한다
    Then 응답 상태코드가 200이어야 한다
    And 응답의 status가 "inactive"이어야 한다

  Scenario: viewer 역할로 의류 등록 실패
    Given viewer 역할의 사용자로 로그인되어 있다
    When 유효한 의류 정보로 등록을 요청한다
    Then 응답 상태코드가 403이어야 한다

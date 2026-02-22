Feature: 사용자 인증
  사용자가 이메일과 비밀번호로 로그인하고 JWT 토큰을 관리한다.

  Scenario: 유효한 자격증명으로 로그인 성공
    Given 활성 상태의 관리자 계정이 존재한다
    When 올바른 이메일과 비밀번호로 로그인을 요청한다
    Then 응답 상태코드가 200이어야 한다
    And 응답에 access_token과 refresh_token이 포함되어야 한다
    And token_type이 "bearer"이어야 한다

  Scenario: 잘못된 비밀번호로 로그인 실패
    Given 활성 상태의 관리자 계정이 존재한다
    When 잘못된 비밀번호로 로그인을 요청한다
    Then 응답 상태코드가 401이어야 한다

  Scenario: 존재하지 않는 이메일로 로그인 실패
    Given 활성 상태의 관리자 계정이 존재한다
    When 존재하지 않는 이메일로 로그인을 요청한다
    Then 응답 상태코드가 401이어야 한다

  Scenario: 리프레시 토큰으로 토큰 갱신 성공
    Given 활성 상태의 관리자 계정이 존재한다
    And 유효한 리프레시 토큰이 있다
    When 리프레시 토큰으로 토큰 갱신을 요청한다
    Then 응답 상태코드가 200이어야 한다
    And 응답에 새로운 access_token과 refresh_token이 포함되어야 한다

  Scenario: 만료된 리프레시 토큰으로 갱신 실패
    Given 만료된 리프레시 토큰이 있다
    When 리프레시 토큰으로 토큰 갱신을 요청한다
    Then 응답 상태코드가 401이어야 한다

  Scenario: 토큰 없이 보호된 API 접근 실패
    When 인증 헤더 없이 내 정보 조회를 요청한다
    Then 응답 상태코드가 401이어야 한다

  Scenario: 비활성 계정으로 로그인 실패
    Given 비활성 상태의 관리자 계정이 존재한다
    When 올바른 이메일과 비밀번호로 로그인을 요청한다
    Then 응답 상태코드가 401이어야 한다

Feature: 파이프라인 이벤트 발행
  파이프라인의 FitResult를 Redis로 발행하여 백엔드와 연동한다.

  Scenario: 핏 결과를 Redis에 발행한다
    Given 파이프라인이 핏 계산을 완료했다
    When EventPublisher가 결과를 발행한다
    Then Redis "fitting:events" 채널에 메시지가 도착해야 한다

  Scenario: Redis 연결 실패 시 파이프라인이 계속 동작한다
    Given Redis 연결이 불가능한 상태이다
    When EventPublisher가 발행을 시도한다
    Then 에러가 로깅되고 파이프라인은 중단되지 않아야 한다

  Scenario: 직렬화된 메시지가 BE-026 소비자 형식과 호환된다
    Given 유효한 FitResult가 존재한다
    When EventPublisher가 직렬화를 수행한다
    Then 메시지에 session_id, garment_id, selected_size, fit_class, fit_scores, confidence, recommendation 키가 포함되어야 한다

  Scenario: 빈 FitResult도 직렬화에 성공한다
    Given 기본값만 가진 빈 FitResult가 존재한다
    When EventPublisher가 직렬화를 수행한다
    Then msgpack 바이너리가 정상적으로 생성되어야 한다

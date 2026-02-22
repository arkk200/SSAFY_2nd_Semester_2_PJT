Feature: Redis 이벤트 소비자
  파이프라인에서 Redis로 발행된 피팅 이벤트를 구독하여 DB에 배치 저장한다.

  Scenario: 배치 크기 도달 시 자동 저장
    Given Redis "fitting:events" 채널을 구독하고 있다
    When 파이프라인이 10건의 피팅 이벤트를 msgpack으로 PUBLISH한다
    Then DB에 10건의 피팅 이벤트가 저장되어야 한다
    And 유실된 이벤트가 없어야 한다

  Scenario: 배치 타임아웃 발동
    Given Redis "fitting:events" 채널을 구독하고 있다
    When 파이프라인이 3건의 이벤트를 PUBLISH하고 1초가 경과한다
    Then DB에 3건의 피팅 이벤트가 저장되어야 한다

  Scenario: 유효하지 않은 메시지 수신
    Given Redis "fitting:events" 채널을 구독하고 있다
    When 잘못된 형식의 메시지가 PUBLISH된다
    Then 에러가 로깅되고 소비자는 계속 동작해야 한다

  Scenario: Redis 연결 복구
    Given Redis "fitting:events" 채널을 구독하고 있다
    When Redis 연결이 일시적으로 끊어졌다가 복구된다
    Then 자동으로 재연결하여 이벤트 수신을 재개해야 한다

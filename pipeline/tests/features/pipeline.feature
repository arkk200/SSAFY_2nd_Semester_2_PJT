Feature: 메인 파이프라인 프레임 루프
  카메라 캡처부터 디스플레이까지 E2E 프레임 루프를 실행한다.
  각 모듈(카메라, 비전, 바디 추정, 핏 엔진, 물리, 합성, 디스플레이)을
  순차적으로 호출하여 실시간 가상 피팅을 수행한다.

  Background:
    Given 모든 파이프라인 모듈이 mock으로 준비되어 있다
    And 기본 PipelineConfig가 설정되어 있다

  Scenario: 파이프라인 시작 및 중지
    When 파이프라인을 시작한다
    Then is_running이 True이다
    When 파이프라인을 중지한다
    Then is_running이 False이다

  Scenario: 단일 프레임 처리 (frame_step)
    Given 카메라가 정상적으로 프레임을 반환한다
    And 비전 트래커가 인물을 검출한다
    When frame_step을 호출한다
    Then FrameMetrics가 반환된다
    And FrameMetrics의 frame_id가 0 이상이다
    And FrameMetrics의 total_ms가 0보다 크다
    And person_detected가 True이다

  Scenario: 카메라 캡처 실패 시 프레임 스킵
    Given 카메라가 None을 반환한다
    When frame_step을 호출한다
    Then None이 반환된다
    And 파이프라인은 계속 실행 중이다

  Scenario: 비전 트래커 실패 시 빈 결과로 계속 진행
    Given 카메라가 정상적으로 프레임을 반환한다
    And 비전 트래커가 예외를 발생시킨다
    When frame_step을 호출한다
    Then FrameMetrics가 반환된다
    And person_detected가 False이다

  Scenario: 인물 미검출 시 핏 계산 스킵
    Given 카메라가 정상적으로 프레임을 반환한다
    And 비전 트래커가 인물을 검출하지 못한다
    When frame_step을 호출한다
    Then FrameMetrics가 반환된다
    And person_detected가 False이다

  Scenario: 물리 엔진 비활성화
    Given enable_physics가 False인 PipelineConfig가 설정되어 있다
    And 카메라가 정상적으로 프레임을 반환한다
    When frame_step을 호출한다
    Then 물리 엔진 step이 호출되지 않는다
    And FrameMetrics의 physics_ms가 0.0이다

  Scenario: 합성기 비활성화
    Given enable_compositor가 False인 PipelineConfig가 설정되어 있다
    And 카메라가 정상적으로 프레임을 반환한다
    When frame_step을 호출한다
    Then 합성기 composite가 호출되지 않는다

  Scenario: FPS 측정
    Given 카메라가 정상적으로 프레임을 반환한다
    When frame_step을 3회 호출한다
    Then fps 속성이 0보다 크다

  Scenario: 메인 루프 실행 및 중지
    Given 카메라가 정상적으로 프레임을 반환한다
    When 파이프라인을 시작하고 3프레임 후 중지한다
    Then 총 처리된 프레임 수가 3 이상이다

  Scenario: 의존성 주입으로 모듈 교체
    Given 커스텀 mock 카메라를 주입한다
    When frame_step을 호출한다
    Then 주입된 카메라의 capture가 호출된다

  Scenario: 이벤트 발행
    Given 카메라가 정상적으로 프레임을 반환한다
    And 비전 트래커가 인물을 검출한다
    When frame_step을 호출한다
    Then 이벤트 발행자의 publish_sync가 호출된다

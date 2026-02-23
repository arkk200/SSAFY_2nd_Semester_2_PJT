Feature: CUDA 스트림 파이프라이닝
  3개 CUDA 스트림으로 비전/물리/렌더 스테이지를 오버래핑하여
  프레임 처리량을 향상시킨다. CUDA 미설치 환경에서는 CPU fallback으로
  순차 실행한다.

  Background:
    Given CudaStreamManager가 초기화되어 있다

  # ---------------------------------------------------------------------------
  # CudaStreamManager 초기화
  # ---------------------------------------------------------------------------

  Scenario: 기본 3개 스트림으로 초기화
    When CudaStreamManager를 기본값으로 생성한다
    Then vision, physics, render 3개 스트림이 존재한다

  Scenario: 커스텀 스트림 개수로 초기화
    When CudaStreamManager를 num_streams=5로 생성한다
    Then 5개 스트림이 존재한다

  Scenario: CUDA 사용 가능 여부 확인
    When is_available 속성을 조회한다
    Then bool 값을 반환한다

  # ---------------------------------------------------------------------------
  # 스트림 관리
  # ---------------------------------------------------------------------------

  Scenario: 스테이지별 스트림 반환
    When get_stream("vision")을 호출한다
    Then vision 스트림 객체를 반환한다

  Scenario: 잘못된 스테이지 이름으로 스트림 요청
    When get_stream("invalid_stage")를 호출한다
    Then KeyError가 발생한다

  # ---------------------------------------------------------------------------
  # 이벤트 기록 및 동기화
  # ---------------------------------------------------------------------------

  Scenario: 스테이지 완료 이벤트 기록
    When record_event("vision")을 호출한다
    Then vision 스테이지의 CUDA 이벤트가 기록된다

  Scenario: 특정 스테이지 동기화
    Given vision 스트림에 작업이 제출되어 있다
    When synchronize("vision")을 호출한다
    Then vision 스트림의 모든 작업이 완료된다

  Scenario: 모든 스트림 동기화
    Given 모든 스트림에 작업이 제출되어 있다
    When synchronize_all()을 호출한다
    Then 모든 스트림의 작업이 완료된다

  Scenario: 스트림 간 이벤트 대기
    Given vision 스테이지가 완료 이벤트를 기록했다
    When wait_event("physics", "vision")을 호출한다
    Then physics 스트림이 vision 이벤트 완료를 대기한다

  # ---------------------------------------------------------------------------
  # CPU fallback
  # ---------------------------------------------------------------------------

  Scenario: CUDA 미설치 시 CPU fallback
    Given CUDA가 사용 불가능한 환경이다
    When CudaStreamManager를 생성한다
    Then is_available이 False이다
    And get_stream()은 CPU fallback 스트림을 반환한다

  Scenario: CPU fallback 스트림은 순차 실행
    Given CUDA가 사용 불가능한 환경이다
    When synchronize("vision")을 호출한다
    Then 에러 없이 즉시 반환된다

  # ---------------------------------------------------------------------------
  # PipelinedExecutor 초기화
  # ---------------------------------------------------------------------------

  Scenario: PipelinedExecutor 생성
    Given CudaStreamManager가 준비되어 있다
    When PipelinedExecutor를 생성한다
    Then 정상적으로 초기화된다

  # ---------------------------------------------------------------------------
  # PipelinedExecutor 스테이지 제출
  # ---------------------------------------------------------------------------

  Scenario: 비전 스테이지 제출
    Given PipelinedExecutor가 준비되어 있다
    When submit_vision(func, args)을 호출한다
    Then func가 vision 스트림에서 실행된다

  Scenario: 물리 스테이지 제출
    Given PipelinedExecutor가 준비되어 있다
    When submit_physics(func, args)을 호출한다
    Then func가 physics 스트림에서 실행된다

  Scenario: 렌더 스테이지 제출
    Given PipelinedExecutor가 준비되어 있다
    When submit_render(func, args)을 호출한다
    Then func가 render 스트림에서 실행된다

  # ---------------------------------------------------------------------------
  # PipelinedExecutor 파이프라이닝
  # ---------------------------------------------------------------------------

  Scenario: flush로 모든 스테이지 완료 대기
    Given PipelinedExecutor에 작업이 제출되어 있다
    When flush()를 호출한다
    Then 모든 스트림의 작업이 완료된다

  Scenario: 파이프라인 순서 보장 (물리는 비전 완료 후 실행)
    Given PipelinedExecutor가 준비되어 있다
    When 비전과 물리 스테이지를 순서대로 제출한다
    Then 물리 스트림이 비전 이벤트 완료를 대기한 후 실행된다

  Scenario: 파이프라인 순서 보장 (렌더는 물리 완료 후 실행)
    Given PipelinedExecutor가 준비되어 있다
    When 물리와 렌더 스테이지를 순서대로 제출한다
    Then 렌더 스트림이 물리 이벤트 완료를 대기한 후 실행된다

  # ---------------------------------------------------------------------------
  # 에러 처리
  # ---------------------------------------------------------------------------

  Scenario: 스테이지 함수 예외 시 에러 전파
    Given PipelinedExecutor가 준비되어 있다
    When 예외를 발생시키는 함수를 submit_vision에 제출한다
    Then 예외가 호출자에게 전파된다

  Scenario: 잘못된 스테이지 이벤트 대기 시 KeyError
    When wait_event("vision", "nonexistent")를 호출한다
    Then KeyError가 발생한다

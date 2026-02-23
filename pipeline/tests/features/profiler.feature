Feature: 파이프라인 프로파일러 (모듈별 실행 시간 측정 및 병목 분석)
  파이프라인의 각 모듈(vision, physics, render, display)의 실행 시간을 측정하고
  병목을 자동 식별하여 최적화 제안을 생성한다.
  프로파일링 결과를 JSON/마크다운으로 내보낼 수 있다.

  Background:
    Given 기본 설정의 PipelineProfiler가 생성되어 있다

  # --- 모듈별 실행 시간 측정 ---

  Scenario: 프로파일러가 모듈별 실행 시간을 측정한다
    When vision 모듈을 10ms 동안 실행한다
    And physics 모듈을 8ms 동안 실행한다
    And render 모듈을 5ms 동안 실행한다
    Then vision 모듈의 평균 시간은 약 10ms이다
    And physics 모듈의 평균 시간은 약 8ms이다
    And render 모듈의 평균 시간은 약 5ms이다

  Scenario: 각 모듈의 실행 시간을 독립 추적한다
    When vision 모듈을 15ms로 5회 실행한다
    And physics 모듈을 10ms로 3회 실행한다
    Then vision 모듈의 측정 횟수는 5이다
    And physics 모듈의 측정 횟수는 3이다

  # --- GPU 타임라인 ---

  Scenario: GPU 타임라인을 기록한다
    Given CUDA 미설치 환경이다
    When vision 모듈을 CPU 폴백으로 측정한다
    Then CPU 기반 타이밍이 기록된다

  # --- 통계 추적 ---

  Scenario: 슬라이딩 윈도우로 통계를 추적한다
    Given 윈도우 크기가 120프레임인 ModuleTimer가 있다
    When 150회 측정을 수행한다
    Then 통계는 최근 120회 데이터만 반영한다

  Scenario: p95/p99 백분위수를 정확히 계산한다
    Given 100회 측정 데이터가 있다
    Then p95 값은 상위 5%에 해당한다
    And p99 값은 상위 1%에 해당한다

  # --- 병목 식별 ---

  Scenario: 병목 모듈을 자동 식별한다
    Given 전체 프레임 시간이 50ms이다
    When vision 모듈이 25ms를 차지한다
    And physics 모듈이 15ms를 차지한다
    And render 모듈이 10ms를 차지한다
    Then vision이 병목으로 식별된다
    And physics는 병목이 아니다

  Scenario: 40% 이상 차지하는 모듈이 병목이다
    Given 전체 프레임 시간이 40ms이다
    When 하나의 모듈이 전체의 40% 이상을 차지한다
    Then 해당 모듈이 병목 목록에 포함된다

  # --- FPS 목표 달성 ---

  Scenario: FPS 목표 달성 여부를 판단한다
    Given 목표 FPS가 20이다
    When 평균 프레임 시간이 40ms이다
    Then FPS 목표가 달성되었다

  Scenario: FPS 목표 미달 시 미달로 판단한다
    Given 목표 FPS가 20이다
    When 평균 프레임 시간이 100ms이다
    Then FPS 목표가 달성되지 않았다

  # --- 지터 분석 ---

  Scenario: 연속 프레임의 지터를 분석한다
    Given 프레임 시간이 [30, 31, 29, 30, 32]ms인 시퀀스가 있다
    When 지터를 분석한다
    Then CV(변동계수)가 0.3 미만이다
    And 안정적이라고 판정된다

  Scenario: 스파이크를 감지한다
    Given 프레임 시간이 [30, 30, 90, 30, 30]ms인 시퀀스가 있다
    When 지터를 분석한다
    Then 스파이크 비율이 0보다 크다

  # --- CPU-GPU 동기화 오버헤드 ---

  Scenario: CPU-GPU 동기화 오버헤드를 감지한다
    Given 모듈 합계 시간이 30ms이다
    And 전체 프레임 시간이 40ms이다
    Then GPU 동기화 오버헤드가 감지된다

  Scenario: 동기화 오버헤드가 없으면 감지하지 않는다
    Given 모듈 합계 시간이 30ms이다
    And 전체 프레임 시간이 32ms이다
    Then GPU 동기화 오버헤드가 감지되지 않는다

  # --- 최적화 제안 ---

  Scenario: vision 병목 시 최적화 제안을 생성한다
    Given vision이 병목으로 식별되었다
    When 최적화 제안을 요청한다
    Then "TensorRT FP16 적용 또는 입력 해상도 축소 권장" 제안이 포함된다

  Scenario: physics 병목 시 최적화 제안을 생성한다
    Given physics가 병목으로 식별되었다
    When 최적화 제안을 요청한다
    Then "서브스텝 수 감소 또는 메쉬 해상도 축소 권장" 제안이 포함된다

  Scenario: render 병목 시 최적화 제안을 생성한다
    Given render가 병목으로 식별되었다
    When 최적화 제안을 요청한다
    Then "렌더 스케일 축소 또는 셰이더 복잡도 감소 권장" 제안이 포함된다

  Scenario: display 병목 시 최적화 제안을 생성한다
    Given display가 병목으로 식별되었다
    When 최적화 제안을 요청한다
    Then "디스플레이 동기화 최적화 권장" 제안이 포함된다

  # --- 보고서 내보내기 ---

  Scenario: 프로파일링 결과를 JSON으로 내보낸다
    Given 프로파일링 세션이 완료되었다
    When JSON으로 내보낸다
    Then 유효한 딕셔너리가 반환된다
    And modules, fps, bottlenecks, suggestions 필드가 포함된다

  Scenario: 프로파일링 결과를 마크다운으로 내보낸다
    Given 프로파일링 세션이 완료되었다
    When 마크다운으로 내보낸다
    Then 마크다운 형식의 보고서가 반환된다
    And 모듈별 통계 테이블이 포함된다

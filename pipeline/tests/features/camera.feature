Feature: 카메라 캡처 모듈
  USB 카메라(또는 RealSense)로부터 RGB 프레임을 획득하고
  CaptureOutput 타입 계약에 맞는 데이터를 반환한다.

  Background:
    Given OpenCV VideoCapture가 사용 가능하다

  Scenario: RGB 프레임 캡처 성공
    Given 카메라가 device_id 0으로 초기화된 상태
    When capture()를 호출하면
    Then CaptureOutput이 반환되어야 한다
    And frame_rgb의 형태는 [H, W, 3]이어야 한다
    And frame_depth의 형태는 [H, W, 1]이어야 한다
    And timestamp_ns는 양의 정수여야 한다

  Scenario: 프레임 ID 자동 증가
    Given 카메라가 초기화된 상태
    When capture()를 3회 연속 호출하면
    Then frame_id는 0, 1, 2로 순차 증가해야 한다

  Scenario: 타임스탬프 단조 증가
    Given 카메라가 초기화된 상태
    When capture()를 2회 연속 호출하면
    Then 두 번째 timestamp_ns는 첫 번째보다 크거나 같아야 한다

  Scenario: 카메라 연결 실패 시 None 반환
    Given 카메라가 연결되지 않은 상태
    When capture()를 호출하면
    Then None이 반환되어야 한다
    And 예외가 발생하지 않아야 한다

  Scenario: 프레임 읽기 실패 시 None 반환
    Given 카메라가 초기화되었으나 프레임 읽기가 실패하는 상태
    When capture()를 호출하면
    Then None이 반환되어야 한다

  Scenario: 해상도 설정
    Given 카메라가 1280x720 해상도로 초기화된 상태
    When capture()를 호출하면
    Then frame_rgb의 너비는 1280이고 높이는 720이어야 한다

  Scenario: 리소스 해제
    Given 카메라가 초기화된 상태
    When release()를 호출하면
    Then VideoCapture 리소스가 해제되어야 한다
    And 이후 capture()는 None을 반환해야 한다

  Scenario: 컨텍스트 매니저 지원
    Given 카메라를 with 구문으로 사용하면
    When 블록이 종료되면
    Then 자동으로 리소스가 해제되어야 한다

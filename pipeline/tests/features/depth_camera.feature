Feature: Depth 카메라 통합 (RealSense D435i)
  RealSense SDK를 통해 RGB + Depth를 동시 캡처한다.
  align_to_color로 RGB 좌표계에 depth를 정렬한다.

  Background:
    Given RealSense D435i 카메라가 연결되어 있다

  Scenario: RGB + Depth 동시 캡처
    When 프레임을 캡처한다
    Then CaptureOutput에 frame_rgb와 frame_depth가 모두 포함된다
    And frame_rgb는 [H, W, 3] uint8이다
    And frame_depth는 [H, W, 1] float32이다

  Scenario: Depth 값이 미터 단위
    When 프레임을 캡처한다
    Then frame_depth의 값은 미터 단위이다

  Scenario: align_to_color 정렬
    When 프레임을 캡처한다
    Then frame_depth가 frame_rgb와 동일한 좌표계에 정렬된다
    And 두 프레임의 해상도가 일치한다

  Scenario: RealSense 미연결 시 안전 처리
    Given RealSense가 연결되지 않은 상태이다
    When 캡처를 시도한다
    Then None을 반환하고 예외가 발생하지 않는다

  Scenario: Depth 컬러맵 시각화
    Given 유효한 Depth 프레임이 있다
    When 컬러맵을 적용한다
    Then 시각화 결과는 [H, W, 3] uint8이다

  Scenario: 리소스 해제
    When release()를 호출한다
    Then RealSense 파이프라인이 정리된다
    And 후속 capture()는 None을 반환한다

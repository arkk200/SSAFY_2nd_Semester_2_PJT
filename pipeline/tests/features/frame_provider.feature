Feature: 카메라 프레임 → OpenGL 표시
  Camera로부터 받은 RGB 프레임을 OpenGL 텍스처로 업로드하여
  GLWidget에 풀스크린 쿼드로 렌더링한다.

  Scenario: 프레임 텍스처 업로드
    Given FrameProvider가 초기화된 상태
    When CaptureOutput을 수신하면
    Then RGB 프레임이 OpenGL 텍스처로 업로드되어야 한다
    And 텍스처 크기가 프레임 해상도와 일치해야 한다

  Scenario: 더블 버퍼링 동작
    Given FrameProvider에 더블 버퍼링이 활성화된 상태
    When 연속 프레임 2개를 수신하면
    Then 프론트/백 버퍼가 교대로 사용되어야 한다
    And 이전 프레임이 유실되지 않아야 한다

  Scenario: 풀스크린 쿼드 렌더링
    Given 텍스처가 업로드된 상태
    When render()를 호출하면
    Then 화면 전체에 카메라 프레임이 표시되어야 한다

  Scenario: FPS 카운터
    Given FrameProvider가 프레임을 처리 중인 상태
    When 1초 동안 30프레임을 처리하면
    Then current_fps가 약 30으로 측정되어야 한다

  Scenario: 프레임 없이 렌더링
    Given FrameProvider에 프레임이 아직 수신되지 않은 상태
    When render()를 호출하면
    Then 검은 화면이 표시되어야 한다
    And 예외가 발생하지 않아야 한다

  Scenario: 해상도 변경 대응
    Given 이전 프레임이 1920x1080이었을 때
    When 1280x720 프레임이 수신되면
    Then 텍스처가 새 해상도로 재생성되어야 한다

Feature: PySide6 미러 디스플레이 윈도우
  QOpenGLWidget 기반의 전체화면 미러 디스플레이를 제공한다.
  OpenGL 초기화, 테스트 렌더링, 키보드 이벤트를 처리한다.

  Scenario: OpenGL 초기화
    Given GLWidget이 생성되면
    When initializeGL()이 호출되면
    Then OpenGL 배경색이 설정되어야 한다
    And GL 초기화 상태가 True여야 한다

  Scenario: 뷰포트 리사이즈
    Given GLWidget이 초기화된 상태
    When 윈도우 크기가 1920x1080으로 변경되면
    Then 뷰포트가 해당 크기로 업데이트되어야 한다

  Scenario: 테스트 삼각형 렌더링
    Given GLWidget이 초기화된 상태
    When paintGL()이 호출되면
    Then 화면이 클리어되고 삼각형이 렌더링되어야 한다

  Scenario: ESC 키로 윈도우 종료
    Given 미러 윈도우가 표시된 상태
    When ESC 키를 누르면
    Then 윈도우가 닫혀야 한다

  Scenario: 전체화면 모드
    Given 앱이 시작되면
    When 메인 윈도우가 생성되면
    Then 전체화면으로 표시되어야 한다

  Scenario: 윈도우 타이틀 설정
    Given GLWidget이 생성되면
    Then 윈도우 타이틀이 "AutoFit Mirror"여야 한다

Feature: OpenGL 메쉬 렌더러
  moderngl 기반으로 의류 메쉬를 Phong 조명과 함께 렌더링한다.
  물리 엔진의 출력(변형된 정점/법선)을 받아 실시간 렌더링한다.

  Scenario: 셰이더 컴파일
    Given GLRenderer가 초기화되면
    When 버텍스/프래그먼트 셰이더가 컴파일되면
    Then 셰이더 프로그램이 유효해야 한다

  Scenario: 메쉬 업로드
    Given GLRenderer가 초기화된 상태
    When 정점, 법선, UV, 인덱스 데이터를 업로드하면
    Then VAO가 생성되어야 한다
    And 버퍼 크기가 데이터와 일치해야 한다

  Scenario: MVP 변환
    Given 모델/뷰/프로젝션 행렬이 설정된 상태
    When render()를 호출하면
    Then MVP 유니폼이 셰이더에 전달되어야 한다

  Scenario: Phong 조명 적용
    Given 조명 파라미터가 설정된 상태
    When 메쉬가 렌더링되면
    Then ambient + diffuse + specular 조명이 적용되어야 한다

  Scenario: 텍스처 매핑
    Given 텍스처 이미지가 로드된 상태
    When 메쉬가 렌더링되면
    Then UV 좌표에 따라 텍스처가 매핑되어야 한다

  Scenario: 정점 데이터 동적 업데이트
    Given 메쉬가 이미 업로드된 상태
    When 물리 엔진이 변형된 정점을 전달하면
    Then VBO가 새 데이터로 업데이트되어야 한다
    And 전체 재업로드 없이 서브데이터만 갱신해야 한다

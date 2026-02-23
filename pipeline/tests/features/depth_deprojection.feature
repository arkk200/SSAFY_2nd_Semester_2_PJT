Feature: Depth Deprojection 파이프라인 (DATA-019-A)
  2D RTMPose 키포인트와 Depth 맵을 결합하여 3D 실세계 좌표로 변환한다.
  카메라 내부 파라미터(CameraIntrinsics)를 사용하여 핀홀 모델 기반 역투영을 수행한다.

  Background:
    Given 카메라 내부 파라미터(CameraIntrinsics)가 설정되어 있다

  Scenario: 유효한 키포인트의 3D 좌표 변환
    Given 유효한 2D 키포인트 [K, 3] (x, y, confidence)가 주어졌다
    And 유효한 Depth 맵 [H, W] float32 (미터 단위)가 주어졌다
    When deproject()를 호출하면
    Then 반환값은 [K, 4] (X, Y, Z, valid) 형태이어야 한다
    And 좌표는 미터 단위 실세계 좌표이어야 한다
    And valid 플래그가 1.0이어야 한다

  Scenario: 핀홀 모델 역투영 공식 검증
    Given 카메라 내부 파라미터 fx, fy, cx, cy가 설정되어 있다
    And 픽셀 좌표 (u, v)와 깊이 값 depth가 주어졌다
    When deproject()를 호출하면
    Then X = (u - cx) * depth / fx
    And Y = (v - cy) * depth / fy
    And Z = depth

  Scenario: 깊이 0인 키포인트 처리 — 주변 탐색
    Given 특정 키포인트 위치의 깊이가 0이다
    And 주변 radius=3 내에 유효한 깊이 값이 존재한다
    When deproject()를 호출하면
    Then 주변 유효 깊이의 중앙값을 사용하여 변환해야 한다
    And valid 플래그가 1.0이어야 한다

  Scenario: 깊이 0이고 주변에도 유효 깊이 없음
    Given 특정 키포인트 위치와 주변 radius=3 내 모든 깊이가 0이다
    When deproject()를 호출하면
    Then 해당 키포인트의 valid 플래그가 0.0이어야 한다
    And X, Y, Z 좌표는 0.0이어야 한다

  Scenario: confidence 임계값 미달 키포인트 처리
    Given confidence가 임계값(기본 0.3) 미만인 키포인트가 있다
    When deproject()를 호출하면
    Then 해당 키포인트의 valid 플래그가 0.0이어야 한다
    And X, Y, Z 좌표는 0.0이어야 한다

  Scenario: 빈 키포인트 배열 입력
    Given 빈 키포인트 배열 [0, 3]이 주어졌다
    And 유효한 Depth 맵이 주어졌다
    When deproject()를 호출하면
    Then 빈 배열 [0, 4]이 반환되어야 한다

  Scenario: 이미지 경계 밖 키포인트 처리
    Given 이미지 경계 밖의 좌표를 가진 키포인트가 있다
    When deproject()를 호출하면
    Then 해당 키포인트의 valid 플래그가 0.0이어야 한다

  Scenario: RealSense 기본 내부 파라미터
    Given CameraIntrinsics가 None으로 주어졌다
    When DepthDeprojector를 생성하면
    Then RealSense D435i 기본 내부 파라미터가 사용되어야 한다

  Scenario: 사용자 지정 내부 파라미터
    Given 사용자 지정 CameraIntrinsics가 주어졌다
    When DepthDeprojector를 생성하면
    Then 지정된 내부 파라미터가 사용되어야 한다

  Scenario: 배치 처리 성능
    Given 17개 COCO 키포인트가 주어졌다
    And 1920x1080 Depth 맵이 주어졌다
    When deproject()를 호출하면
    Then 모든 17개 키포인트의 3D 좌표가 반환되어야 한다
    And 각 키포인트별 유효성이 독립적으로 판정되어야 한다

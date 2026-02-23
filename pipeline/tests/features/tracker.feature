Feature: RTMPose 추론 래퍼 (VisionTracker)
  RTMDet-nano(인물 검출)와 RTMPose-m(포즈 추정)을 결합하여
  카메라 프레임에서 인체 관절 좌표를 추정하는 비전 추적 모듈이다.

  Background:
    Given rtmlib Body 래퍼가 사용 가능하다

  Scenario: 인물 검출 및 포즈 추정 성공
    Given VisionTracker가 모델 경로로 초기화된 상태
    And 인물이 포함된 CaptureOutput이 주어졌을 때
    When infer()를 호출하면
    Then VisionOutput이 반환되어야 한다
    And keypoints_2d의 형태는 [K, 3]이어야 한다
    And bbox의 형태는 [4]이어야 한다
    And confidence는 0.0보다 커야 한다

  Scenario: 인물 미검출 시 빈 VisionOutput 반환
    Given VisionTracker가 초기화된 상태
    And 인물이 없는 CaptureOutput이 주어졌을 때
    When infer()를 호출하면
    Then VisionOutput이 반환되어야 한다
    And confidence는 0.0이어야 한다
    And keypoints_2d는 빈 배열이어야 한다
    And bbox는 빈 배열이어야 한다

  Scenario: segmentation 마스크 반환
    Given VisionTracker가 초기화된 상태
    And 인물이 포함된 CaptureOutput이 주어졌을 때
    When infer()를 호출하면
    Then segmentation 마스크의 형태는 [H, W]이어야 한다

  Scenario: rtmlib 미설치 시 예외 발생
    Given rtmlib가 설치되지 않은 환경
    When VisionTracker를 초기화하면
    Then RuntimeError가 발생해야 한다

  Scenario: 잘못된 모델 경로 처리
    Given 존재하지 않는 모델 경로가 주어졌을 때
    When VisionTracker를 초기화하면
    Then FileNotFoundError가 발생해야 한다

  Scenario: CaptureOutput의 frame_id 유지
    Given VisionTracker가 초기화된 상태
    And frame_id가 42인 CaptureOutput이 주어졌을 때
    When infer()를 호출하면
    Then VisionOutput은 반환되지 않아도 frame_id 관련 정보를 유지해야 한다

  Scenario: 다중 프레임 연속 추론
    Given VisionTracker가 초기화된 상태
    When 3개의 CaptureOutput으로 infer()를 연속 호출하면
    Then 3개의 VisionOutput이 각각 반환되어야 한다
    And 각 VisionOutput의 구조가 올바라야 한다

  Scenario: 최고 confidence bbox 선택
    Given VisionTracker가 초기화된 상태
    And 여러 인물이 검출된 CaptureOutput이 주어졌을 때
    When infer()를 호출하면
    Then 가장 높은 confidence의 인물이 선택되어야 한다

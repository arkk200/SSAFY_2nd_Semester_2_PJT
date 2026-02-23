Feature: RTMPose TensorRT 변환
  ONNX 모델을 TensorRT FP16 엔진으로 변환한다.

  Scenario: 변환 대상 모델 정의
    Then RTMDet-nano과 RTMPose-m 2개 모델이 정의되어야 한다
    And 각 모델에 onnx_file, engine_file, input_shape이 있어야 한다

  Scenario: ONNX → TensorRT 변환
    Given ONNX 모델 파일이 존재한다
    When TensorRT 변환을 실행한다
    Then .engine 파일이 생성된다

  Scenario: TensorRT 미설치 시 안전 처리
    Given TensorRT가 설치되지 않았다
    When 변환을 시도한다
    Then 에러 로그를 남기고 실패를 반환한다

  Scenario: 이미 변환된 엔진 건너뜀
    Given .engine 파일이 이미 존재한다
    When 변환을 실행한다
    Then 기존 파일을 건너뛰어야 한다

  Scenario: force 옵션으로 재변환
    Given .engine 파일이 이미 존재한다
    When force=True로 변환을 실행한다
    Then 기존 파일을 덮어쓰기 시도해야 한다

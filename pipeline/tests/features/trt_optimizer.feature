Feature: TensorRT FP16 최적화 비전 파이프라인
  RTMPose/RTMDet 추론 파이프라인에 TensorRT FP16 엔진과
  GPU 전처리를 적용하여 추론 속도를 최적화한다.
  TensorRT 미설치 환경에서는 CPU fallback으로 동작한다.

  # ---------------------------------------------------------------------------
  # TensorRTInferencer 초기화
  # ---------------------------------------------------------------------------

  Scenario: TensorRT 엔진 경로로 추론기 초기화
    Given 유효한 TensorRT 엔진 파일이 존재한다
    When TensorRTInferencer를 엔진 경로로 생성한다
    Then 추론기가 정상적으로 초기화된다

  Scenario: TensorRT 미설치 시 CPU fallback 초기화
    Given TensorRT가 설치되지 않은 환경이다
    When TensorRTInferencer를 생성한다
    Then is_available이 False이다
    And CPU fallback 모드로 초기화된다

  Scenario: 존재하지 않는 엔진 파일 경로
    Given 존재하지 않는 엔진 파일 경로를 사용한다
    When TensorRTInferencer를 생성한다
    Then FileNotFoundError가 발생한다

  # ---------------------------------------------------------------------------
  # TensorRTInferencer 추론
  # ---------------------------------------------------------------------------

  Scenario: 입력 텐서로 TensorRT 추론 실행
    Given TensorRTInferencer가 초기화되어 있다
    When infer()에 입력 텐서를 전달한다
    Then 출력 텐서를 반환한다

  Scenario: TensorRT 미설치 시 더미 추론
    Given TensorRT가 설치되지 않은 환경이다
    And TensorRTInferencer가 CPU fallback 모드이다
    When infer()에 입력 텐서를 전달한다
    Then zeros로 채워진 더미 출력을 반환한다

  # ---------------------------------------------------------------------------
  # TensorRTInferencer 워밍업
  # ---------------------------------------------------------------------------

  Scenario: 워밍업 실행 및 평균 추론 시간 반환
    Given TensorRTInferencer가 초기화되어 있다
    When warmup(iterations=10)을 호출한다
    Then 평균 추론 시간(ms)을 float로 반환한다
    And 반환값이 0.0 이상이다

  # ---------------------------------------------------------------------------
  # GPUPreprocessor 초기화
  # ---------------------------------------------------------------------------

  Scenario: GPU 전처리기 초기화
    Given 대상 크기 (256, 192)가 지정되어 있다
    When GPUPreprocessor를 생성한다
    Then 전처리기가 정상적으로 초기화된다

  Scenario: torch 미설치 시 CPU fallback 전처리기
    Given torch가 설치되지 않은 환경이다
    When GPUPreprocessor를 생성한다
    Then CPU fallback 모드로 전처리기가 초기화된다

  # ---------------------------------------------------------------------------
  # GPUPreprocessor 전처리
  # ---------------------------------------------------------------------------

  Scenario: GPU에서 프레임 전처리
    Given GPUPreprocessor가 초기화되어 있다
    And 입력 프레임이 (480, 640, 3) BGR uint8 이미지이다
    When preprocess()를 호출한다
    Then 출력 형태가 (1, 3, target_h, target_w) float32이다
    And 값이 정규화되어 있다

  Scenario: CPU fallback 전처리
    Given torch가 설치되지 않은 환경이다
    And GPUPreprocessor가 CPU fallback 모드이다
    And 입력 프레임이 (480, 640, 3) BGR uint8 이미지이다
    When preprocess()를 호출한다
    Then 출력 형태가 (1, 3, target_h, target_w) float32이다

  Scenario: 전처리 BGR→RGB 변환
    Given GPUPreprocessor가 초기화되어 있다
    And 입력 프레임이 BGR 이미지이다
    When preprocess()를 호출한다
    Then BGR이 RGB로 변환된다

  Scenario: 전처리 HWC→CHW 변환
    Given GPUPreprocessor가 초기화되어 있다
    And 입력 프레임이 HWC 형식이다
    When preprocess()를 호출한다
    Then CHW 형식으로 변환된다

  # ---------------------------------------------------------------------------
  # OptimizedVisionPipeline 초기화
  # ---------------------------------------------------------------------------

  Scenario: DI 기반 통합 파이프라인 초기화
    Given TensorRTInferencer와 GPUPreprocessor가 준비되어 있다
    When OptimizedVisionPipeline을 생성한다
    Then 파이프라인이 정상적으로 초기화된다

  Scenario: 모든 컴포넌트 None으로 초기화
    When OptimizedVisionPipeline을 모든 인자 None으로 생성한다
    Then CPU fallback 모드로 파이프라인이 초기화된다

  # ---------------------------------------------------------------------------
  # OptimizedVisionPipeline 추론
  # ---------------------------------------------------------------------------

  Scenario: 통합 파이프라인 추론
    Given OptimizedVisionPipeline이 초기화되어 있다
    And 입력 프레임이 BGR uint8 이미지이다
    When infer()에 프레임을 전달한다
    Then keypoints, bbox, confidence가 포함된 딕셔너리를 반환한다

  Scenario: CPU fallback 파이프라인 추론
    Given OptimizedVisionPipeline이 CPU fallback 모드이다
    And 입력 프레임이 BGR uint8 이미지이다
    When infer()에 프레임을 전달한다
    Then 더미 keypoints와 confidence=0.0을 반환한다

  # ---------------------------------------------------------------------------
  # OptimizedVisionPipeline 벤치마크
  # ---------------------------------------------------------------------------

  Scenario: 모듈별 소요 시간 측정
    Given OptimizedVisionPipeline이 초기화되어 있다
    When benchmark(iterations=10)을 호출한다
    Then preprocess_ms, det_ms, pose_ms, total_ms 키가 포함된 딕셔너리를 반환한다
    And 모든 시간 값이 0.0 이상이다

  # ---------------------------------------------------------------------------
  # CPU-GPU 전송 최소화
  # ---------------------------------------------------------------------------

  Scenario: 카메라 프레임 GPU 단일 업로드
    Given GPU 모드로 OptimizedVisionPipeline이 동작 중이다
    When 프레임을 전처리하고 추론한다
    Then GPU 업로드가 전처리 단계에서 1회만 발생한다

  # ---------------------------------------------------------------------------
  # 에러 처리
  # ---------------------------------------------------------------------------

  Scenario: 잘못된 입력 형태에 대한 에러
    Given OptimizedVisionPipeline이 초기화되어 있다
    When 2D 배열을 infer()에 전달한다
    Then ValueError가 발생한다

  Scenario: 엔진 추론 실패 시 빈 결과 반환
    Given TensorRT 엔진 추론이 실패한다
    When OptimizedVisionPipeline.infer()를 호출한다
    Then confidence=0.0인 빈 결과를 반환한다

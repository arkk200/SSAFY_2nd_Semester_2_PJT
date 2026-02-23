Feature: CUDA-GL Interop — 제로카피 텍스처 전송
  CUDA에서 생성된 프레임 데이터를 CPU 경유 없이 OpenGL 텍스처로 직접 전송한다.
  PBO(Pixel Buffer Object)를 CUDA에 등록하여 GPU 메모리 내에서 직접 복사한다.
  CUDA-GL Interop 미지원 환경에서는 CPU 경유 폴백을 사용한다.

  Background:
    Given 1920x1080 해상도의 프레임 버퍼가 준비되어 있다

  Scenario: CudaGLInterop 초기화
    When CudaGLInterop을 1920x1080으로 생성하면
    Then 폭과 높이가 올바르게 설정되어야 한다
    And CUDA-GL 사용 가능 여부가 판별되어야 한다

  Scenario: PBO 생성 및 CUDA 리소스 등록
    Given OpenGL PBO가 생성된 상태이다
    When register_buffer로 PBO를 CUDA에 등록하면
    Then CUDA 그래픽스 리소스가 생성되어야 한다
    And 등록된 버퍼 ID가 저장되어야 한다

  Scenario: 제로카피 CUDA-to-GL 전송
    Given PBO가 CUDA에 등록된 상태이다
    When copy_to_gl로 CUDA 배열을 전송하면
    Then cudaGraphicsMapResources로 PBO가 매핑되어야 한다
    And CUDA 메모리 복사가 수행되어야 한다
    And cudaGraphicsUnmapResources로 매핑이 해제되어야 한다

  Scenario: CPU 폴백 모드
    Given CUDA-GL Interop이 사용 불가능한 환경이다
    When copy_to_gl로 numpy 배열을 전송하면
    Then glTexSubImage2D를 통한 CPU 경유 업로드가 수행되어야 한다

  Scenario: 리소스 정리
    Given PBO가 CUDA에 등록된 상태이다
    When unregister를 호출하면
    Then CUDA 그래픽스 리소스가 해제되어야 한다
    And PBO가 삭제되어야 한다

  Scenario: 중복 등록 방지
    Given PBO가 이미 CUDA에 등록된 상태이다
    When 같은 PBO를 다시 등록하면
    Then 기존 리소스를 먼저 해제한 후 재등록해야 한다

  Scenario: 등록 전 전송 시도
    Given PBO가 등록되지 않은 상태이다
    When copy_to_gl을 호출하면
    Then RuntimeError가 발생해야 한다

  Scenario: 텍스처 바인딩
    Given PBO에 프레임 데이터가 전송된 상태이다
    When blit_to_texture로 텍스처를 업데이트하면
    Then PBO 데이터가 OpenGL 텍스처로 복사되어야 한다

  Scenario: 전송 카운터 추적
    When copy_to_gl를 3회 호출하면
    Then transfer_count가 3이어야 한다

  Scenario: 안전한 중복 해제
    When unregister를 여러 번 호출하면
    Then 예외 없이 안전하게 동작해야 한다

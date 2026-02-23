Feature: QML UI 컴포넌트 — SizeSelector, GarmentInfo, StatusBar
  미러 UI에 필요한 3개 QML 컴포넌트의 Python 바인딩을 제공한다.

  Scenario: 사이즈 선택 바 (SizeSelector)
    Given 사이즈 목록 [S, M, L, XL]이 존재한다
    When 사용자가 L 사이즈를 선택한다
    Then 선택된 사이즈가 L로 변경된다
    And Python 콜백이 호출된다

  Scenario: 의류 정보 카드 (GarmentInfo)
    Given SKU=TSHIRT-001, brand=Cotton Basic 의류 정보가 있다
    When 의류 정보를 업데이트한다
    Then GarmentInfo 모델에 SKU와 브랜드가 반영된다
    And 신뢰도가 퍼센트로 표시된다

  Scenario: 상태바 (StatusBar)
    Given FPS=24, QoS=HIGH 상태이다
    When 상태를 업데이트한다
    Then StatusBar에 FPS와 QoS 레벨이 반영된다

  Scenario: QoS 레벨 한국어 표시
    When QoS 레벨별 한국어 라벨을 조회한다
    Then ULTRA=최고, HIGH=높음, MEDIUM=보통, LOW=낮음, MINIMAL=최소 이다

  Scenario: 사이즈 선택 콜백 등록
    Given 콜백 함수가 등록되어 있다
    When 사이즈 변경 이벤트가 발생한다
    Then 등록된 콜백이 새 사이즈로 호출된다

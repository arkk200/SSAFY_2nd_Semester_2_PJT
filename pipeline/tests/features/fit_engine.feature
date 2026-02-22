Feature: Fit Engine 핏 계산
  신체 치수와 의류 사이즈를 비교하여 적합도를 산출한다.

  Scenario Outline: 체형별 사이즈 핏 판정
    Given 사용자의 신체 치수가 가슴 <body_chest>cm, 어깨 <body_shoulder>cm, 허리 <body_waist>cm, 소매 <body_sleeve>cm이다
    And 의류 사이즈가 가슴 <garment_chest>cm, 어깨 <garment_shoulder>cm, 허리 <garment_waist>cm, 소매 <garment_sleeve>cm이다
    And 재질이 <material_group>이다
    When Fit Engine이 핏을 계산한다
    Then 종합 핏 클래스는 "<expected_class>"이어야 한다
    And 모든 부위별 핏 점수는 0과 1 사이여야 한다

    Examples: 표준 체형 (가슴95/어깨43/허리82/소매58)
      | body_chest | body_shoulder | body_waist | body_sleeve | garment_chest | garment_shoulder | garment_waist | garment_sleeve | material_group | expected_class |
      |    95      |      43       |     82     |     58      |      90       |       41         |      78       |      56        | cotton_woven   | tight          |
      |    95      |      43       |     82     |     58      |      98       |       44         |      85       |      59        | cotton_woven   | regular        |
      |    95      |      43       |     82     |     58      |     108       |       48         |      94       |      63        | cotton_woven   | oversized      |
      |    95      |      43       |     82     |     58      |     115       |       50         |     100       |      66        | cotton_woven   | oversized      |

    Examples: 마른 체형 (가슴85/어깨40/허리72/소매55)
      | body_chest | body_shoulder | body_waist | body_sleeve | garment_chest | garment_shoulder | garment_waist | garment_sleeve | material_group | expected_class |
      |    85      |      40       |     72     |     55      |      90       |       41         |      78       |      56        | knit           | regular        |
      |    85      |      40       |     72     |     55      |      98       |       44         |      85       |      59        | knit           | oversized      |
      |    85      |      40       |     72     |     55      |     108       |       48         |      94       |      63        | knit           | oversized      |
      |    85      |      40       |     72     |     55      |     115       |       50         |     100       |      66        | knit           | oversized      |

    Examples: 큰 체형 (가슴105/어깨47/허리92/소매62)
      | body_chest | body_shoulder | body_waist | body_sleeve | garment_chest | garment_shoulder | garment_waist | garment_sleeve | material_group | expected_class |
      |   105      |      47       |     92     |     62      |      90       |       41         |      78       |      56        | stretch_blend  | tight          |
      |   105      |      47       |     92     |     62      |      98       |       44         |      85       |      59        | stretch_blend  | tight          |
      |   105      |      47       |     92     |     62      |     108       |       48         |      94       |      63        | stretch_blend  | regular        |
      |   105      |      47       |     92     |     62      |     115       |       50         |     100       |      66        | stretch_blend  | relaxed        |

  Scenario: 신축성 높은 재질이 핏을 완화시킨다
    Given 동일한 신체와 의류 치수 조건에서
    When 면직물(cotton_woven)과 니트(knit) 재질로 각각 계산한다
    Then 니트의 핏 점수가 면직물보다 높아야 한다

  Scenario: 동작 진폭이 핏을 타이트하게 만든다
    Given 동일한 신체와 의류 치수 및 재질 조건에서
    When 정지 상태(0.0)와 활발한 동작(0.8)으로 각각 계산한다
    Then 활발한 동작의 핏 점수가 정지 상태보다 낮아야 한다

  Scenario: 사이즈 추천
    Given 사용자의 신체 치수가 가슴 95cm, 어깨 43cm, 허리 82cm, 소매 58cm이다
    And 의류가 S/M/L/XL 4가지 사이즈를 제공한다
    When Fit Engine이 최적 사이즈를 추천한다
    Then 추천 사이즈는 종합 핏 점수가 0.5에 가장 가까운 사이즈여야 한다

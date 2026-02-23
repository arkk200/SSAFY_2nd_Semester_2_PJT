Feature: 의류 3D 에셋 확보 — 메쉬 다운로드
  오픈소스 의류 메쉬를 다운로드하여 data/garment_meshes/에 저장한다.

  Background:
    Given 다운로드 대상은 상반신 3종 (티셔츠, 셔츠, 재킷)이다

  Scenario: 메쉬 정의 검증
    Then 3개 의류 메쉬가 정의되어야 한다
    And 각 메쉬에 name, filename, url 필드가 있어야 한다
    And 파일명이 .obj 또는 .glb 확장자이어야 한다

  Scenario: 저장 디렉토리 검증
    Then 저장 디렉토리는 data/garment_meshes/이어야 한다

  Scenario: 이미 존재하는 파일 건너뜀
    Given 메쉬 파일이 이미 존재한다
    When 다운로드를 실행한다
    Then 기존 파일을 건너뛰어야 한다

  Scenario: force 옵션으로 덮어쓰기
    Given 메쉬 파일이 이미 존재한다
    When force=True로 다운로드를 실행한다
    Then 파일을 덮어쓰기 시도해야 한다

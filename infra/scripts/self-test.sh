#!/bin/sh
set -eu

# 개발/배포 공통 기본 인프라 헬스체크 스크립트

BASE_URL="${AUTOFIT_BASE_URL:-http://localhost}"
PROM_URL="${AUTOFIT_PROMETHEUS_URL:-http://localhost:9090}"
GRAFANA_URL="${AUTOFIT_GRAFANA_URL:-http://localhost:3001}"

echo "[1/5] API 헬스체크 확인"
curl -fsS "${BASE_URL}/api/v1/health" >/dev/null

echo "[2/5] API 메트릭 엔드포인트 확인"
curl -fsS "${BASE_URL}/api/v1/metrics" >/dev/null

echo "[3/5] 게이트웨이 루트 확인"
curl -fsS "${BASE_URL}/" >/dev/null

echo "[4/5] Prometheus 상태 확인"
curl -fsS "${PROM_URL}/-/healthy" >/dev/null

echo "[5/5] Grafana 상태 확인"
curl -fsS "${GRAFANA_URL}/api/health" >/dev/null

echo "인프라 셀프테스트 통과"

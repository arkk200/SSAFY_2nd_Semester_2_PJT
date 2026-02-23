#!/usr/bin/env bash
# RTMPose/RTMDet ONNX 모델 다운로드 스크립트
#
# 사용법:
#   cd pipeline && bash scripts/download_models.sh
#   cd pipeline && bash scripts/download_models.sh --force  # 기존 파일 덮어쓰기
#
# 참조: DATA-006 태스크

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIPELINE_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PIPELINE_DIR"

echo "=== AutoFit RTMPose 모델 다운로드 ==="
echo "  파이프라인 디렉토리: $PIPELINE_DIR"
echo ""

# Python 다운로드 스크립트 실행
uv run python scripts/download_models.py "$@"

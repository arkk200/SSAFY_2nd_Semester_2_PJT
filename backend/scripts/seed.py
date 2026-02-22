"""시드 데이터 검증/적재 스크립트.

현재 단계에서는 `data/seed`의 JSON 파일 유효성만 검증한다.
실제 DB 적재 로직은 백엔드 서비스 계층 구현과 함께 확장한다.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED_DIR = PROJECT_ROOT / "data" / "seed"


def _setup_logging() -> logging.Logger:
    """스크립트 전용 로거를 초기화한다."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    return logging.getLogger("seed")


def _load_seed_file(seed_path: Path) -> dict | list:
    """단일 시드 JSON 파일을 로드한다."""

    with seed_path.open("r", encoding="utf-8") as file:
        return json.load(file)


def main() -> int:
    """시드 파일을 검증하고 결과를 로그로 남긴다."""

    logger = _setup_logging()

    if not SEED_DIR.exists():
        logger.warning("시드 디렉토리가 없습니다: %s", SEED_DIR)
        return 0

    seed_files = sorted(SEED_DIR.glob("*.json"))
    if not seed_files:
        logger.warning("검증할 시드 JSON 파일이 없습니다: %s", SEED_DIR)
        return 0

    for seed_file in seed_files:
        _load_seed_file(seed_file)
        logger.info("시드 파일 검증 완료: %s", seed_file.name)

    logger.info("총 %d개 시드 파일 검증 완료", len(seed_files))
    logger.warning("DB 적재 로직은 아직 구현되지 않았습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""설치 캘리브레이션 실행 스크립트.

RealSense 기반 바닥면 캘리브레이션은 DATA-019-B 단계에서 구현한다.
현재는 통합 테스트 및 초기 부트스트랩을 위해 floor_config.json 기본 템플릿을 생성한다.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path


def _build_placeholder_floor_config() -> dict:
    """기본 바닥면 캘리브레이션 설정을 생성한다."""
    return {
        "version": 1,
        "mode": "placeholder",
        "normal": [0.0, 1.0, 0.0],
        "offset": 0.0,
        "unit": "meter",
        "created_at": datetime.now(UTC).isoformat(),
        "note": "DATA-019-B 구현 전 기본 템플릿",
    }


def main() -> int:
    """캘리브레이션 기본 템플릿을 생성한다."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("calibration")

    project_root = Path(__file__).resolve().parents[2]
    output_path = project_root / "data" / "floor_config.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    config = _build_placeholder_floor_config()
    output_path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    logger.warning("설치 캘리브레이션 상세 알고리즘은 아직 구현되지 않았습니다.")
    logger.info("기본 floor_config 템플릿을 생성했습니다: %s", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

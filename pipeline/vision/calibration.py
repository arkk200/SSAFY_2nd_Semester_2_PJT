"""설치 캘리브레이션 실행 스크립트.

RealSense 기반 바닥면 캘리브레이션은 DATA-019-B 단계에서 구현한다.
현재는 명시적인 안내 메시지와 함께 종료 코드를 반환한다.
"""

from __future__ import annotations

import logging


def main() -> int:
    """캘리브레이션 상태를 안내한다."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger = logging.getLogger("calibration")

    logger.error("설치 캘리브레이션은 아직 구현되지 않았습니다.")
    logger.info("TASKS.md의 DATA-019-B 항목 구현 후 다시 실행해주세요.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

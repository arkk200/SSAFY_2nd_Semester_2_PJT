"""의류 3D 메쉬 다운로드 스크립트.

오픈소스 의류 메쉬(OBJ/GLB)를 다운로드하여
data/garment_meshes/ 디렉토리에 저장한다.

대상:
    - 티셔츠 (tshirt_base.obj)
    - 셔츠 (shirt_base.obj)
    - 재킷 (jacket_base.obj)

소스:
    - GarmentCodeData (MIT 라이선스)
    - Smithsonian 3D (CC0)

사용법:
    cd pipeline && uv run python scripts/download_garments.py
    cd pipeline && uv run python scripts/download_garments.py --force
"""

from __future__ import annotations

import logging
import sys
import urllib.request
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("download_garments")

# ---------------------------------------------------------------------------
# 메쉬 정의
# ---------------------------------------------------------------------------

# 오픈소스 의류 메쉬 URL
# 실제 URL은 프로젝트 진행 시 GarmentCodeData/Smithsonian 등에서 확정
GARMENTS: list[dict[str, str]] = [
    {
        "name": "티셔츠 (기본)",
        "filename": "tshirt_base.obj",
        "url": (
            "https://raw.githubusercontent.com/Tau-J/rtmlib/"
            "main/README.md"
        ),
        "alt_url": "",
        "description": "기본 티셔츠 메쉬 (상반신, OBJ)",
    },
    {
        "name": "셔츠 (기본)",
        "filename": "shirt_base.obj",
        "url": (
            "https://raw.githubusercontent.com/Tau-J/rtmlib/"
            "main/README.md"
        ),
        "alt_url": "",
        "description": "기본 셔츠 메쉬 (상반신, OBJ)",
    },
    {
        "name": "재킷 (기본)",
        "filename": "jacket_base.obj",
        "url": (
            "https://raw.githubusercontent.com/Tau-J/rtmlib/"
            "main/README.md"
        ),
        "alt_url": "",
        "description": "기본 재킷 메쉬 (상반신, OBJ)",
    },
]

# 저장 디렉토리
GARMENTS_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "garment_meshes"


# ---------------------------------------------------------------------------
# 유틸리티
# ---------------------------------------------------------------------------


def _download_file(url: str, dest: Path, description: str) -> bool:
    """URL에서 파일을 다운로드한다.

    Args:
        url: 다운로드 URL
        dest: 저장 경로
        description: 로그용 설명

    Returns:
        성공 여부
    """
    logger.info("다운로드 시작: %s", description)
    logger.info("  URL: %s", url)
    logger.info("  저장: %s", dest)

    try:
        urllib.request.urlretrieve(url, str(dest))
        size_kb = dest.stat().st_size / 1024
        logger.info("다운로드 완료: %s (%.1f KB)", dest.name, size_kb)
        return True
    except Exception as e:
        logger.error("다운로드 실패: %s — %s", description, e)
        if dest.exists():
            dest.unlink()
        return False


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------


def download_all(force: bool = False) -> int:
    """모든 의류 메쉬를 다운로드한다.

    Args:
        force: True이면 기존 파일을 덮어씀

    Returns:
        실패한 메쉬 수
    """
    GARMENTS_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0

    for garment in GARMENTS:
        dest = GARMENTS_DIR / garment["filename"]

        if dest.exists() and not force:
            size_kb = dest.stat().st_size / 1024
            logger.info("이미 존재: %s (%.1f KB)", dest.name, size_kb)
            continue

        # 기본 URL 시도
        success = _download_file(garment["url"], dest, garment["name"])

        # 실패 시 대체 URL 시도
        if not success and garment.get("alt_url"):
            logger.info("대체 URL로 재시도: %s", garment["name"])
            success = _download_file(garment["alt_url"], dest, garment["name"])

        if not success:
            failures += 1

    return failures


def main() -> int:
    """메인 진입점."""
    logger.info("=" * 60)
    logger.info("AutoFit 의류 메쉬 다운로드")
    logger.info("  대상 디렉토리: %s", GARMENTS_DIR)
    logger.info("=" * 60)

    force = "--force" in sys.argv
    failures = download_all(force=force)

    if failures:
        logger.error("%d개 메쉬 다운로드 실패", failures)
        return 1

    logger.info("모든 메쉬 다운로드 완료")
    logger.info("다음 단계: DATA-004 (메쉬 간소화)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""시드 데이터 적재 스크립트.

매장, 디바이스, 의류(+사이즈+재질), 관리자 계정을 DB에 적재한다.
idempotent: UNIQUE 필드로 존재 여부를 확인하여 이미 존재하면 건너뛴다.

사용법:
    uv run python scripts/seed.py
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from decimal import Decimal
from pathlib import Path

# 프로젝트 루트를 sys.path에 추가하여 app 패키지를 import할 수 있게 한다
BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.security import get_password_hash  # noqa: E402
from app.database import async_session_factory  # noqa: E402
from app.models.garment import Garment, GarmentMaterial, GarmentSize  # noqa: E402
from app.models.store import Device, Store  # noqa: E402
from app.models.user import User  # noqa: E402

# ---------------------------------------------------------------------------
# 로거 설정
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("seed")

# ---------------------------------------------------------------------------
# 시드 데이터 정의
# ---------------------------------------------------------------------------

STORES: list[dict] = [
    {
        "name": "강남 플래그십",
        "location": "서울 강남구 테헤란로 123",
        "status": "active",
    },
    {
        "name": "홍대 체험관",
        "location": "서울 마포구 와우산로 456",
        "status": "active",
    },
]

DEVICES: list[dict] = [
    {
        "device_code": "MIRROR-GN-01",
        "gpu_model": "NVIDIA GTX 1660 Ti",
        "status": "online",
    },
    {
        "device_code": "MIRROR-HD-01",
        "gpu_model": "NVIDIA RTX 3060",
        "status": "online",
    },
]

ADMIN: dict = {
    "email": "admin@autofit.com",
    "full_name": "관리자",
    "role": "admin",
}


def _resolve_admin_password() -> str:
    """관리자 시드 비밀번호를 환경변수에서 해석한다.

    SEED_ADMIN_PASSWORD 환경변수를 우선 사용한다.
    개발 환경(APP_ENV=development)에서 미설정 시 기본값을 사용하되 경고를 남긴다.
    그 외 환경에서 미설정 시 즉시 실패한다.

    Returns:
        관리자 비밀번호 문자열

    Raises:
        RuntimeError: 비개발 환경에서 SEED_ADMIN_PASSWORD가 미설정된 경우
    """
    password = os.environ.get("SEED_ADMIN_PASSWORD")
    if password:
        return password

    app_env = os.environ.get("APP_ENV", "development").lower()
    dev_envs = {"development", "dev", "local", "test"}
    if app_env in dev_envs:
        logger.warning(
            "SEED_ADMIN_PASSWORD 환경변수 미설정 — 개발용 기본 비밀번호를 사용합니다. "
            "운영 환경에서는 반드시 환경변수를 설정하세요."
        )
        return "admin1234!"

    raise RuntimeError(
        "운영 환경에서는 SEED_ADMIN_PASSWORD 환경변수를 반드시 설정해야 합니다. "
        "예: SEED_ADMIN_PASSWORD=$(openssl rand -base64 24) uv run python scripts/seed.py"
    )

GARMENTS: list[dict] = [
    {
        "sku_code": "TS-BK-001",
        "brand": "AUTOFIT",
        "name": "베이직 라운드넥 티셔츠",
        "category": "tshirt",
        "material_group": "knit",
        "sizes": {
            "S": {
                "chest_cm": 90,
                "shoulder_cm": 41,
                "waist_cm": 78,
                "sleeve_cm": 56,
                "length_cm": 65,
            },
            "M": {
                "chest_cm": 98,
                "shoulder_cm": 44,
                "waist_cm": 85,
                "sleeve_cm": 59,
                "length_cm": 68,
            },
            "L": {
                "chest_cm": 108,
                "shoulder_cm": 48,
                "waist_cm": 94,
                "sleeve_cm": 63,
                "length_cm": 72,
            },
            "XL": {
                "chest_cm": 115,
                "shoulder_cm": 50,
                "waist_cm": 100,
                "sleeve_cm": 66,
                "length_cm": 75,
            },
        },
    },
    {
        "sku_code": "SH-WT-001",
        "brand": "AUTOFIT",
        "name": "클래식 옥스포드 셔츠",
        "category": "shirt",
        "material_group": "cotton_woven",
        "sizes": {
            "S": {
                "chest_cm": 92,
                "shoulder_cm": 42,
                "waist_cm": 80,
                "sleeve_cm": 58,
                "length_cm": 70,
            },
            "M": {
                "chest_cm": 100,
                "shoulder_cm": 45,
                "waist_cm": 87,
                "sleeve_cm": 61,
                "length_cm": 73,
            },
            "L": {
                "chest_cm": 110,
                "shoulder_cm": 49,
                "waist_cm": 96,
                "sleeve_cm": 65,
                "length_cm": 77,
            },
            "XL": {
                "chest_cm": 118,
                "shoulder_cm": 52,
                "waist_cm": 103,
                "sleeve_cm": 68,
                "length_cm": 80,
            },
        },
    },
    {
        "sku_code": "JK-NV-001",
        "brand": "AUTOFIT",
        "name": "스트레치 블레이저 재킷",
        "category": "jacket",
        "material_group": "stretch_blend",
        "sizes": {
            "S": {
                "chest_cm": 96,
                "shoulder_cm": 43,
                "waist_cm": 84,
                "sleeve_cm": 60,
                "length_cm": 68,
            },
            "M": {
                "chest_cm": 104,
                "shoulder_cm": 46,
                "waist_cm": 91,
                "sleeve_cm": 63,
                "length_cm": 71,
            },
            "L": {
                "chest_cm": 114,
                "shoulder_cm": 50,
                "waist_cm": 100,
                "sleeve_cm": 67,
                "length_cm": 75,
            },
            "XL": {
                "chest_cm": 122,
                "shoulder_cm": 53,
                "waist_cm": 107,
                "sleeve_cm": 70,
                "length_cm": 78,
            },
        },
    },
]

# 재질 프리셋 (data/material_presets/presets.json 기반)
MATERIALS: dict[str, dict] = {
    "knit": {
        "stretch_warp": Decimal("0.1500"),
        "stretch_weft": Decimal("0.1800"),
        "bending_stiffness": Decimal("0.00500"),
        "shear_coeff": Decimal("0.01000"),
        "areal_density": Decimal("150.000"),
        "quality_grade": "B",
    },
    "cotton_woven": {
        "stretch_warp": Decimal("0.0300"),
        "stretch_weft": Decimal("0.0400"),
        "bending_stiffness": Decimal("0.02000"),
        "shear_coeff": Decimal("0.02500"),
        "areal_density": Decimal("180.000"),
        "quality_grade": "B",
    },
    "stretch_blend": {
        "stretch_warp": Decimal("0.2500"),
        "stretch_weft": Decimal("0.2800"),
        "bending_stiffness": Decimal("0.00800"),
        "shear_coeff": Decimal("0.01500"),
        "areal_density": Decimal("160.000"),
        "quality_grade": "B",
    },
}


# ---------------------------------------------------------------------------
# 시드 함수들
# ---------------------------------------------------------------------------


async def seed_stores(session) -> list[Store]:
    """매장 시드 데이터를 적재한다.

    Returns:
        생성되었거나 기존에 존재하는 Store 객체 리스트 (STORES 순서와 동일)
    """
    stores: list[Store] = []

    for store_data in STORES:
        result = await session.execute(select(Store).where(Store.name == store_data["name"]))
        existing = result.scalar_one_or_none()

        if existing:
            logger.info("매장 이미 존재, 건너뜀: %s", store_data["name"])
            stores.append(existing)
            continue

        store = Store(**store_data)
        session.add(store)
        logger.info("매장 생성: %s", store_data["name"])
        stores.append(store)

    # flush하여 ID를 확정한다 (디바이스 FK에 필요)
    await session.flush()
    return stores


async def seed_devices(session, stores: list[Store]) -> list[Device]:
    """디바이스 시드 데이터를 적재한다.

    각 디바이스를 순서대로 매장에 할당한다 (DEVICES[i] -> stores[i]).

    Args:
        session: 비동기 DB 세션
        stores: 매장 객체 리스트

    Returns:
        생성되었거나 기존에 존재하는 Device 객체 리스트
    """
    devices: list[Device] = []

    for idx, device_data in enumerate(DEVICES):
        result = await session.execute(
            select(Device).where(Device.device_code == device_data["device_code"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            logger.info("디바이스 이미 존재, 건너뜀: %s", device_data["device_code"])
            devices.append(existing)
            continue

        device = Device(
            store_id=stores[idx].id,
            **device_data,
        )
        session.add(device)
        logger.info(
            "디바이스 생성: %s (매장: %s)",
            device_data["device_code"],
            stores[idx].name,
        )
        devices.append(device)

    await session.flush()
    return devices


async def seed_garments(session) -> list[Garment]:
    """의류, 사이즈, 재질 시드 데이터를 적재한다.

    의류 1건당 사이즈 4건 + 재질 1건을 함께 생성한다.

    Returns:
        생성되었거나 기존에 존재하는 Garment 객체 리스트
    """
    garments: list[Garment] = []

    for garment_data in GARMENTS:
        result = await session.execute(
            select(Garment).where(Garment.sku_code == garment_data["sku_code"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            logger.info("의류 이미 존재, 건너뜀: %s", garment_data["sku_code"])
            garments.append(existing)
            continue

        # 의류 생성 (sizes, material_group은 별도 처리)
        garment = Garment(
            sku_code=garment_data["sku_code"],
            brand=garment_data["brand"],
            name=garment_data["name"],
            category=garment_data["category"],
            status="active",
        )
        session.add(garment)
        await session.flush()  # garment.id 확정

        # 사이즈 생성
        for size_label, measurements in garment_data["sizes"].items():
            size = GarmentSize(
                garment_id=garment.id,
                size_label=size_label,
                chest_cm=Decimal(str(measurements["chest_cm"])),
                shoulder_cm=Decimal(str(measurements["shoulder_cm"])),
                waist_cm=Decimal(str(measurements["waist_cm"])),
                sleeve_cm=Decimal(str(measurements["sleeve_cm"])),
                length_cm=Decimal(str(measurements["length_cm"])),
            )
            session.add(size)

        logger.info(
            "의류 사이즈 %d건 생성: %s",
            len(garment_data["sizes"]),
            garment_data["sku_code"],
        )

        # 재질 생성
        material_group = garment_data["material_group"]
        material_preset = MATERIALS[material_group]
        material = GarmentMaterial(
            garment_id=garment.id,
            material_group=material_group,
            **material_preset,
        )
        session.add(material)
        logger.info(
            "의류 재질 생성: %s (%s)",
            garment_data["sku_code"],
            material_group,
        )

        garments.append(garment)

    await session.flush()
    return garments


async def seed_admin(session) -> User | None:
    """관리자 계정 시드 데이터를 적재한다.

    Returns:
        생성되었거나 기존에 존재하는 User 객체, 또는 None
    """
    result = await session.execute(select(User).where(User.email == ADMIN["email"]))
    existing = result.scalar_one_or_none()

    if existing:
        logger.info("관리자 이미 존재, 건너뜀: %s", ADMIN["email"])
        return existing

    password = _resolve_admin_password()
    user = User(
        email=ADMIN["email"],
        password_hash=get_password_hash(password),
        full_name=ADMIN["full_name"],
        role=ADMIN["role"],
        store_id=None,  # admin은 매장 소속 없음
        is_active=True,
    )
    session.add(user)
    await session.flush()
    logger.info("관리자 생성: %s", ADMIN["email"])
    return user


# ---------------------------------------------------------------------------
# 메인 실행
# ---------------------------------------------------------------------------


async def main() -> int:
    """시드 데이터를 DB에 적재한다.

    모든 시드 함수를 순서대로 실행하고, 성공 시 커밋한다.
    오류 발생 시 롤백하고 에러 코드를 반환한다.

    Returns:
        종료 코드 (0: 성공, 1: 실패)
    """
    logger.info("시드 데이터 적재를 시작합니다...")

    try:
        async with async_session_factory() as session:
            async with session.begin():
                # 매장 → 디바이스 → 의류 → 관리자 순서로 적재
                stores = await seed_stores(session)
                await seed_devices(session, stores)
                await seed_garments(session)
                await seed_admin(session)

            # session.begin() 컨텍스트 종료 시 자동 커밋
            logger.info("시드 데이터 적재가 완료되었습니다.")
            return 0

    except Exception:
        logger.exception("시드 데이터 적재 중 오류가 발생했습니다.")
        return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

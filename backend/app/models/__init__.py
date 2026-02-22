"""ORM 모델 패키지.

Alembic autogenerate가 모든 모델을 인식하도록 전체 re-export한다.
이 파일을 import하면 모든 테이블 메타데이터가 Base.metadata에 등록된다.
"""

from app.models.fitting import FittingEvent, FittingSession
from app.models.garment import Garment, GarmentMaterial, GarmentSize
from app.models.store import Device, Store
from app.models.user import User

__all__ = [
    "Store",
    "Device",
    "Garment",
    "GarmentSize",
    "GarmentMaterial",
    "FittingSession",
    "FittingEvent",
    "User",
]

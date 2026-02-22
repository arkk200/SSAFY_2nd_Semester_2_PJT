"""의류 관련 ORM 모델.

ERD v1.1 §4.4~4.6 기준. Garment, GarmentSize, GarmentMaterial 3개 모델을 포함한다.
모든 물리 재질 파라미터와 치수 데이터는 DB 레벨에서 범위 제약을 강제한다.
"""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Garment(Base):
    """의류 엔티티.

    스마트 미러에서 가상 피팅에 사용되는 의류 아이템을 관리한다.
    3D 메쉬, 텍스처, 썸네일 URI와 함께 메타데이터를 저장한다.
    """

    __tablename__ = "garments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    brand: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    sku_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    texture_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    mesh_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    thumbnail_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="draft"
    )
    created_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        nullable=False, server_default=text("now()"), onupdate=datetime.utcnow
    )

    # 관계
    sizes: Mapped[list["GarmentSize"]] = relationship(
        back_populates="garment", cascade="all, delete-orphan"
    )
    material: Mapped["GarmentMaterial | None"] = relationship(
        back_populates="garment", cascade="all, delete-orphan", uselist=False
    )

    __table_args__ = (
        CheckConstraint(
            "category IN ('tshirt', 'shirt', 'jacket', 'pants')",
            name="chk_garments_category",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'inactive')",
            name="chk_garments_status",
        ),
        Index("idx_garments_category", "category"),
        Index("idx_garments_status", "status"),
        Index("idx_garments_brand", "brand"),
    )


class GarmentSize(Base):
    """의류 치수 엔티티.

    의류별 사이즈 라벨과 각 부위 치수(cm)를 저장한다.
    동일 의류에 동일 사이즈 라벨이 중복 등록되지 않도록 복합 유니크 제약을 적용한다.
    """

    __tablename__ = "garment_sizes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    garment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("garments.id", ondelete="CASCADE"),
        nullable=False,
    )
    size_label: Mapped[str] = mapped_column(String(8), nullable=False)
    # 각 부위 치수 — 양수 강제
    chest_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    shoulder_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    waist_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    sleeve_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    length_cm: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)

    # 관계
    garment: Mapped["Garment"] = relationship(back_populates="sizes")

    __table_args__ = (
        CheckConstraint(
            "size_label IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_garment_sizes_size_label",
        ),
        CheckConstraint("chest_cm > 0", name="chk_garment_sizes_chest_cm"),
        CheckConstraint("shoulder_cm > 0", name="chk_garment_sizes_shoulder_cm"),
        CheckConstraint("waist_cm > 0", name="chk_garment_sizes_waist_cm"),
        CheckConstraint("sleeve_cm > 0", name="chk_garment_sizes_sleeve_cm"),
        CheckConstraint("length_cm > 0", name="chk_garment_sizes_length_cm"),
        UniqueConstraint(
            "garment_id", "size_label", name="uq_garment_sizes_garment_size"
        ),
        Index("idx_garment_sizes_garment_id", "garment_id"),
    )


class GarmentMaterial(Base):
    """의류 물리 재질 엔티티.

    XPBD 물리 시뮬레이션에 사용되는 재질 파라미터를 저장한다.
    의류 1개당 재질 레코드는 1개만 허용된다(1:1 관계).
    """

    __tablename__ = "garment_materials"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    garment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("garments.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    material_group: Mapped[str] = mapped_column(String(32), nullable=False)
    # 탄성 계수 — 0~1 범위
    stretch_warp: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    stretch_weft: Mapped[float | None] = mapped_column(Numeric(6, 4), nullable=True)
    # 물리 파라미터 — 양수 강제
    bending_stiffness: Mapped[float | None] = mapped_column(
        Numeric(8, 5), nullable=True
    )
    shear_coeff: Mapped[float | None] = mapped_column(Numeric(8, 5), nullable=True)
    areal_density: Mapped[float | None] = mapped_column(Numeric(8, 3), nullable=True)
    # 품질 등급 (A=최고, C=기본)
    quality_grade: Mapped[str] = mapped_column(
        String(1), nullable=False, server_default="C"
    )

    # 관계
    garment: Mapped["Garment"] = relationship(back_populates="material")

    __table_args__ = (
        CheckConstraint(
            "material_group IN ('knit', 'cotton_woven', 'stretch_blend', 'default')",
            name="chk_garment_materials_material_group",
        ),
        CheckConstraint(
            "stretch_warp IS NULL OR (stretch_warp >= 0 AND stretch_warp <= 1)",
            name="chk_garment_materials_stretch_warp",
        ),
        CheckConstraint(
            "stretch_weft IS NULL OR (stretch_weft >= 0 AND stretch_weft <= 1)",
            name="chk_garment_materials_stretch_weft",
        ),
        CheckConstraint(
            "bending_stiffness IS NULL OR bending_stiffness > 0",
            name="chk_garment_materials_bending_stiffness",
        ),
        CheckConstraint(
            "shear_coeff IS NULL OR shear_coeff > 0",
            name="chk_garment_materials_shear_coeff",
        ),
        CheckConstraint(
            "areal_density IS NULL OR areal_density > 0",
            name="chk_garment_materials_areal_density",
        ),
        CheckConstraint(
            "quality_grade IN ('A', 'B', 'C')",
            name="chk_garment_materials_quality_grade",
        ),
        Index("idx_garment_materials_group", "material_group"),
    )

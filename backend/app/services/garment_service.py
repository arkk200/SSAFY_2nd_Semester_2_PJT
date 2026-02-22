"""의류 관리 서비스 모듈.

의류 CRUD 비즈니스 로직을 담당한다.
"""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.logging import get_logger
from app.models.garment import Garment, GarmentMaterial, GarmentSize
from app.schemas.garment import GarmentCreateRequest, GarmentUpdateRequest

logger = get_logger(__name__)


class GarmentService:
    """의류 CRUD 비즈니스 로직을 처리한다."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_garment(self, request: GarmentCreateRequest) -> Garment:
        """의류를 생성한다.

        Args:
            request: 의류 생성 요청 DTO

        Returns:
            생성된 Garment 엔티티 (sizes, material 관계 로드됨)

        Raises:
            IntegrityError: SKU 중복 시
        """
        garment = Garment(
            sku_code=request.sku_code,
            brand=request.brand,
            category=request.category,
            name=request.name,
            description=request.description,
            texture_uri=request.texture_uri,
            mesh_uri=request.mesh_uri,
            thumbnail_uri=request.thumbnail_uri,
        )
        self.db.add(garment)
        await self.db.flush()

        # 사이즈 생성
        for size_input in request.sizes:
            size = GarmentSize(
                garment_id=garment.id,
                size_label=size_input.size_label,
                chest_cm=size_input.chest_cm,
                shoulder_cm=size_input.shoulder_cm,
                waist_cm=size_input.waist_cm,
                sleeve_cm=size_input.sleeve_cm,
                length_cm=size_input.length_cm,
            )
            self.db.add(size)

        # 재질 생성 (선택 사항)
        if request.material:
            material = GarmentMaterial(
                garment_id=garment.id,
                material_group=request.material.material_group,
                stretch_warp=request.material.stretch_warp,
                stretch_weft=request.material.stretch_weft,
                bending_stiffness=request.material.bending_stiffness,
                shear_coeff=request.material.shear_coeff,
                areal_density=request.material.areal_density,
                quality_grade=request.material.quality_grade,
            )
            self.db.add(material)

        await self.db.commit()
        await self.db.refresh(garment, attribute_names=["sizes", "material"])
        logger.info("의류가 등록되었습니다.", garment_id=str(garment.id), sku_code=garment.sku_code)
        return garment

    async def get_by_sku(self, sku: str) -> Garment | None:
        """SKU 코드로 의류를 조회한다.

        Args:
            sku: 의류 SKU 코드

        Returns:
            Garment 엔티티 또는 None (sizes, material 관계 로드됨)
        """
        result = await self.db.execute(
            select(Garment)
            .where(Garment.sku_code == sku)
            .options(selectinload(Garment.sizes), selectinload(Garment.material))
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, garment_id: UUID) -> Garment | None:
        """ID로 의류를 조회한다.

        Args:
            garment_id: 의류 UUID

        Returns:
            Garment 엔티티 또는 None (sizes, material 관계 로드됨)
        """
        result = await self.db.execute(
            select(Garment)
            .where(Garment.id == garment_id)
            .options(selectinload(Garment.sizes), selectinload(Garment.material))
        )
        return result.scalar_one_or_none()

    async def list_garments(
        self,
        offset: int = 0,
        limit: int = 20,
        category: str | None = None,
        status: str | None = None,
    ) -> tuple[list[Garment], int]:
        """의류 목록을 조회한다.

        Args:
            offset: 건너뛸 레코드 수
            limit: 반환할 최대 레코드 수
            category: 카테고리 필터 (선택)
            status: 상태 필터 (선택)

        Returns:
            (의류 목록, 전체 개수) 튜플
        """
        query = select(Garment).options(selectinload(Garment.sizes), selectinload(Garment.material))
        count_query = select(func.count(Garment.id))

        if category:
            query = query.where(Garment.category == category)
            count_query = count_query.where(Garment.category == category)

        if status:
            query = query.where(Garment.status == status)
            count_query = count_query.where(Garment.status == status)

        query = query.order_by(Garment.created_at.desc()).offset(offset).limit(limit)

        result = await self.db.execute(query)
        garments = list(result.scalars().unique().all())

        total_result = await self.db.execute(count_query)
        total = total_result.scalar_one()

        return garments, total

    async def update_garment(
        self, garment_id: UUID, request: GarmentUpdateRequest
    ) -> Garment | None:
        """의류 정보를 수정한다.

        Args:
            garment_id: 수정할 의류 UUID
            request: 수정 요청 DTO (exclude_unset으로 부분 업데이트)

        Returns:
            수정된 Garment 엔티티 또는 None (미존재 시)
        """
        garment = await self.get_by_id(garment_id)
        if garment is None:
            return None

        update_data = request.model_dump(exclude_unset=True, exclude_none=True)
        for field, value in update_data.items():
            setattr(garment, field, value)

        await self.db.commit()
        await self.db.refresh(garment, attribute_names=["sizes", "material"])
        logger.info(
            "의류 정보가 수정되었습니다.",
            garment_id=str(garment.id),
            updated_fields=list(update_data),
        )
        return garment

    async def delete_garment(self, garment_id: UUID) -> Garment | None:
        """의류를 소프트 삭제한다 (status를 inactive로 변경).

        Args:
            garment_id: 삭제할 의류 UUID

        Returns:
            비활성화된 Garment 엔티티 또는 None (미존재 시)
        """
        garment = await self.get_by_id(garment_id)
        if garment is None:
            return None

        garment.status = "inactive"
        await self.db.commit()
        await self.db.refresh(garment)
        logger.info(
            "의류가 비활성화되었습니다.",
            garment_id=str(garment.id),
            sku_code=garment.sku_code,
        )
        return garment

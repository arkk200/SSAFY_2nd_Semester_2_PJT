"""초기 스키마 생성 — 8개 테이블 전체 DDL.

ERD v1.1 기준으로 stores, devices, users, garments, garment_sizes,
garment_materials, fitting_sessions, fitting_events 테이블을 생성한다.
모든 CHECK, UNIQUE, INDEX, FK 제약조건을 DB 레벨에서 강제한다.

Revision ID: 001
Revises: None
Create Date: 2026-02-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

# 리비전 식별자
revision: str = "001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """모든 테이블을 의존성 순서에 따라 생성한다."""

    # UUID 생성 함수(gen_random_uuid) 사용을 위한 확장 보장
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    # ──────────────────────────────────────────────
    # 1. stores — 매장 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "stores",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("location", sa.String(200), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        # CHECK 제약조건
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'maintenance')",
            name="chk_stores_status",
        ),
    )
    # 인덱스
    op.create_index("idx_stores_status", "stores", ["status"])

    # ──────────────────────────────────────────────
    # 2. devices — 디바이스(스마트 미러) 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "devices",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "store_id",
            UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("device_code", sa.String(32), unique=True, nullable=False),
        sa.Column("gpu_model", sa.String(64), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="offline"),
        sa.Column("api_key_hash", sa.String(255), nullable=True),
        sa.Column("api_key_issued_at", sa.DateTime(), nullable=True),
        sa.Column("last_heartbeat", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        # CHECK 제약조건
        sa.CheckConstraint(
            "status IN ('online', 'offline', 'error')",
            name="chk_devices_status",
        ),
        sa.CheckConstraint(
            "(api_key_hash IS NULL AND api_key_issued_at IS NULL) OR "
            "(api_key_hash IS NOT NULL AND api_key_issued_at IS NOT NULL)",
            name="chk_devices_api_key_pair",
        ),
        # 복합 UNIQUE 제약조건 — fitting_sessions의 복합 FK가 참조
        sa.UniqueConstraint("store_id", "id", name="uq_devices_store_id_id"),
        comment="매장에 설치된 미러 하드웨어",
    )
    # 인덱스
    op.create_index("idx_devices_store_id", "devices", ["store_id"])
    op.create_index("idx_devices_status", "devices", ["status"])
    op.create_index("idx_devices_last_heartbeat", "devices", ["last_heartbeat"])

    # ──────────────────────────────────────────────
    # 3. users — 사용자(관리자) 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(100), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column(
            "store_id",
            UUID(as_uuid=True),
            sa.ForeignKey("stores.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        # CHECK 제약조건
        sa.CheckConstraint(
            "role IN ('admin', 'store_manager', 'viewer')",
            name="chk_users_role",
        ),
        sa.CheckConstraint(
            "email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}$'",
            name="chk_users_email_format",
        ),
        sa.CheckConstraint(
            "email = lower(email)",
            name="chk_users_email_lowercase",
        ),
        sa.CheckConstraint(
            "(role <> 'store_manager' OR store_id IS NOT NULL) "
            "AND (role <> 'admin' OR store_id IS NULL)",
            name="chk_users_role_store_mapping",
        ),
    )
    # 인덱스
    op.create_index("idx_users_store_id", "users", ["store_id"])
    op.create_index("idx_users_role", "users", ["role"])

    # ──────────────────────────────────────────────
    # 4. garments — 의류 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "garments",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("brand", sa.String(64), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("sku_code", sa.String(64), unique=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("texture_uri", sa.Text(), nullable=True),
        sa.Column("mesh_uri", sa.Text(), nullable=True),
        sa.Column("thumbnail_uri", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        # CHECK 제약조건
        sa.CheckConstraint(
            "category IN ('tshirt', 'shirt', 'jacket', 'pants')",
            name="chk_garments_category",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'inactive')",
            name="chk_garments_status",
        ),
    )
    # 인덱스
    op.create_index("idx_garments_category", "garments", ["category"])
    op.create_index("idx_garments_status", "garments", ["status"])
    op.create_index("idx_garments_brand", "garments", ["brand"])

    # ──────────────────────────────────────────────
    # 5. garment_sizes — 의류 치수 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "garment_sizes",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "garment_id",
            UUID(as_uuid=True),
            sa.ForeignKey("garments.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("size_label", sa.String(8), nullable=False),
        sa.Column("chest_cm", sa.Numeric(5, 2), nullable=False),
        sa.Column("shoulder_cm", sa.Numeric(5, 2), nullable=False),
        sa.Column("waist_cm", sa.Numeric(5, 2), nullable=False),
        sa.Column("sleeve_cm", sa.Numeric(5, 2), nullable=False),
        sa.Column("length_cm", sa.Numeric(5, 2), nullable=False),
        # CHECK 제약조건
        sa.CheckConstraint(
            "size_label IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_garment_sizes_size_label",
        ),
        sa.CheckConstraint("chest_cm > 0", name="chk_garment_sizes_chest_cm"),
        sa.CheckConstraint("shoulder_cm > 0", name="chk_garment_sizes_shoulder_cm"),
        sa.CheckConstraint("waist_cm > 0", name="chk_garment_sizes_waist_cm"),
        sa.CheckConstraint("sleeve_cm > 0", name="chk_garment_sizes_sleeve_cm"),
        sa.CheckConstraint("length_cm > 0", name="chk_garment_sizes_length_cm"),
        # 복합 UNIQUE 제약조건 — 동일 의류에 동일 사이즈 중복 방지
        sa.UniqueConstraint("garment_id", "size_label", name="uq_garment_sizes_garment_size"),
    )
    # 인덱스
    op.create_index("idx_garment_sizes_garment_id", "garment_sizes", ["garment_id"])

    # ──────────────────────────────────────────────
    # 6. garment_materials — 의류 물리 재질 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "garment_materials",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "garment_id",
            UUID(as_uuid=True),
            sa.ForeignKey("garments.id", ondelete="CASCADE"),
            unique=True,
            nullable=False,
        ),
        sa.Column("material_group", sa.String(32), nullable=False),
        sa.Column("stretch_warp", sa.Numeric(6, 4), nullable=True),
        sa.Column("stretch_weft", sa.Numeric(6, 4), nullable=True),
        sa.Column("bending_stiffness", sa.Numeric(8, 5), nullable=True),
        sa.Column("shear_coeff", sa.Numeric(8, 5), nullable=True),
        sa.Column("areal_density", sa.Numeric(8, 3), nullable=True),
        sa.Column("quality_grade", sa.String(1), nullable=False, server_default="C"),
        # CHECK 제약조건
        sa.CheckConstraint(
            "material_group IN ('knit', 'cotton_woven', 'stretch_blend', 'default')",
            name="chk_garment_materials_material_group",
        ),
        sa.CheckConstraint(
            "stretch_warp IS NULL OR (stretch_warp >= 0 AND stretch_warp <= 1)",
            name="chk_garment_materials_stretch_warp",
        ),
        sa.CheckConstraint(
            "stretch_weft IS NULL OR (stretch_weft >= 0 AND stretch_weft <= 1)",
            name="chk_garment_materials_stretch_weft",
        ),
        sa.CheckConstraint(
            "bending_stiffness IS NULL OR bending_stiffness > 0",
            name="chk_garment_materials_bending_stiffness",
        ),
        sa.CheckConstraint(
            "shear_coeff IS NULL OR shear_coeff > 0",
            name="chk_garment_materials_shear_coeff",
        ),
        sa.CheckConstraint(
            "areal_density IS NULL OR areal_density > 0",
            name="chk_garment_materials_areal_density",
        ),
        sa.CheckConstraint(
            "quality_grade IN ('A', 'B', 'C')",
            name="chk_garment_materials_quality_grade",
        ),
    )
    # 인덱스
    op.create_index("idx_garment_materials_group", "garment_materials", ["material_group"])

    # ──────────────────────────────────────────────
    # 7. fitting_sessions — 피팅 세션 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "fitting_sessions",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("store_id", UUID(as_uuid=True), nullable=False),
        sa.Column("device_id", UUID(as_uuid=True), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("avg_fps", sa.Numeric(5, 2), nullable=True),
        sa.Column("p95_latency_ms", sa.Numeric(7, 2), nullable=True),
        sa.Column("error_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        # 복합 FK: (store_id, device_id) → devices(store_id, id) — 매장-디바이스 정합성 보장
        sa.ForeignKeyConstraint(
            ["store_id", "device_id"],
            ["devices.store_id", "devices.id"],
            ondelete="RESTRICT",
            name="fk_fitting_sessions_device",
        ),
        # store_id 단독 FK — stores 테이블 직접 참조
        sa.ForeignKeyConstraint(
            ["store_id"],
            ["stores.id"],
            ondelete="RESTRICT",
            name="fk_fitting_sessions_store",
        ),
        # CHECK 제약조건
        sa.CheckConstraint(
            "ended_at IS NULL OR ended_at > started_at",
            name="chk_fitting_sessions_time_range",
        ),
        sa.CheckConstraint(
            "avg_fps IS NULL OR avg_fps > 0",
            name="chk_fitting_sessions_avg_fps",
        ),
        sa.CheckConstraint(
            "p95_latency_ms IS NULL OR p95_latency_ms > 0",
            name="chk_fitting_sessions_p95_latency_ms",
        ),
        sa.CheckConstraint(
            "error_count >= 0",
            name="chk_fitting_sessions_error_count",
        ),
    )
    # 일반 인덱스
    op.create_index("idx_fitting_sessions_store_id", "fitting_sessions", ["store_id"])
    op.create_index("idx_fitting_sessions_device_id", "fitting_sessions", ["device_id"])
    op.create_index("idx_fitting_sessions_started_at", "fitting_sessions", ["started_at"])
    op.create_index(
        "idx_fitting_sessions_store_started",
        "fitting_sessions",
        ["store_id", "started_at"],
    )
    # Partial UNIQUE Index: 디바이스당 활성 세션(ended_at IS NULL)은 1개만 허용
    op.create_index(
        "uq_fitting_sessions_device_active",
        "fitting_sessions",
        ["device_id"],
        unique=True,
        postgresql_where=sa.text("ended_at IS NULL"),
    )

    # ──────────────────────────────────────────────
    # 8. fitting_events — 피팅 이벤트 테이블
    # ──────────────────────────────────────────────
    op.create_table(
        "fitting_events",
        sa.Column(
            "id",
            UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("session_id", UUID(as_uuid=True), nullable=False),
        sa.Column("garment_id", UUID(as_uuid=True), nullable=False),
        sa.Column("selected_size", sa.String(8), nullable=False),
        sa.Column("fit_class", sa.String(16), nullable=False),
        sa.Column("fit_scores", JSONB(), nullable=False),
        sa.Column("body_measurements", JSONB(), nullable=True),
        sa.Column("confidence", sa.Numeric(4, 3), nullable=True),
        sa.Column("recommendation", sa.String(8), nullable=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        # session_id FK
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["fitting_sessions.id"],
            ondelete="CASCADE",
            name="fk_fitting_events_session",
        ),
        # 복합 FK: (garment_id, selected_size) → garment_sizes(garment_id, size_label)
        sa.ForeignKeyConstraint(
            ["garment_id", "selected_size"],
            ["garment_sizes.garment_id", "garment_sizes.size_label"],
            ondelete="RESTRICT",
            name="fk_fitting_events_garment_size",
        ),
        # 복합 FK: (garment_id, recommendation) → garment_sizes(garment_id, size_label)
        # recommendation이 NULL이면 FK 체크 자동 스킵
        sa.ForeignKeyConstraint(
            ["garment_id", "recommendation"],
            ["garment_sizes.garment_id", "garment_sizes.size_label"],
            ondelete="RESTRICT",
            name="fk_fitting_events_garment_recommendation",
        ),
        # CHECK 제약조건
        sa.CheckConstraint(
            "selected_size IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_fitting_events_selected_size",
        ),
        sa.CheckConstraint(
            "fit_class IN ('tight', 'slim', 'regular', 'relaxed', 'oversized')",
            name="chk_fitting_events_fit_class",
        ),
        # fit_scores JSONB 구조 검증: 4개 키 필수, 값 0~1
        sa.CheckConstraint(
            "jsonb_typeof(fit_scores) = 'object' "
            "AND (fit_scores ? 'chest') "
            "AND (fit_scores ? 'shoulder') "
            "AND (fit_scores ? 'waist') "
            "AND (fit_scores ? 'sleeve') "
            "AND (fit_scores->>'chest')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'shoulder')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'waist')::numeric BETWEEN 0 AND 1 "
            "AND (fit_scores->>'sleeve')::numeric BETWEEN 0 AND 1",
            name="chk_fitting_events_fit_scores",
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="chk_fitting_events_confidence",
        ),
        sa.CheckConstraint(
            "recommendation IS NULL OR recommendation IN ('XS', 'S', 'M', 'L', 'XL', 'XXL')",
            name="chk_fitting_events_recommendation",
        ),
    )
    # 인덱스
    op.create_index("idx_fitting_events_session_id", "fitting_events", ["session_id"])
    op.create_index("idx_fitting_events_garment_id", "fitting_events", ["garment_id"])
    op.create_index("idx_fitting_events_timestamp", "fitting_events", ["timestamp"])
    op.create_index("idx_fitting_events_fit_class", "fitting_events", ["fit_class"])


def downgrade() -> None:
    """모든 테이블을 역순으로 삭제한다."""

    # 8. fitting_events — 피팅 이벤트
    op.drop_index("idx_fitting_events_fit_class", table_name="fitting_events")
    op.drop_index("idx_fitting_events_timestamp", table_name="fitting_events")
    op.drop_index("idx_fitting_events_garment_id", table_name="fitting_events")
    op.drop_index("idx_fitting_events_session_id", table_name="fitting_events")
    op.drop_table("fitting_events")

    # 7. fitting_sessions — 피팅 세션
    op.drop_index(
        "uq_fitting_sessions_device_active",
        table_name="fitting_sessions",
    )
    op.drop_index("idx_fitting_sessions_store_started", table_name="fitting_sessions")
    op.drop_index("idx_fitting_sessions_started_at", table_name="fitting_sessions")
    op.drop_index("idx_fitting_sessions_device_id", table_name="fitting_sessions")
    op.drop_index("idx_fitting_sessions_store_id", table_name="fitting_sessions")
    op.drop_table("fitting_sessions")

    # 6. garment_materials — 의류 물리 재질
    op.drop_index("idx_garment_materials_group", table_name="garment_materials")
    op.drop_table("garment_materials")

    # 5. garment_sizes — 의류 치수
    op.drop_index("idx_garment_sizes_garment_id", table_name="garment_sizes")
    op.drop_table("garment_sizes")

    # 4. garments — 의류
    op.drop_index("idx_garments_brand", table_name="garments")
    op.drop_index("idx_garments_status", table_name="garments")
    op.drop_index("idx_garments_category", table_name="garments")
    op.drop_table("garments")

    # 3. users — 사용자(관리자)
    op.drop_index("idx_users_role", table_name="users")
    op.drop_index("idx_users_store_id", table_name="users")
    op.drop_table("users")

    # 2. devices — 디바이스(스마트 미러)
    op.drop_index("idx_devices_last_heartbeat", table_name="devices")
    op.drop_index("idx_devices_status", table_name="devices")
    op.drop_index("idx_devices_store_id", table_name="devices")
    op.drop_table("devices")

    # 1. stores — 매장
    op.drop_index("idx_stores_status", table_name="stores")
    op.drop_table("stores")

"""Property-scoped administrator drafts; publication is a database operation only."""
from sqlalchemy import String, Text, Integer, JSON, ForeignKey, UniqueConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, now
from .models import Scoped

class AdminMapVersion(Scoped, Base):
    __tablename__ = 'admin_map_versions'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'), index=True)
    map_id: Mapped[str] = mapped_column(String(100))
    map_revision: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default='', server_default='')
    source_version_id: Mapped[str | None] = mapped_column(ForeignKey('admin_map_versions.id'), nullable=True)
    archived_from: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='draft')
    revision: Mapped[int] = mapped_column(Integer, default=1)
    geometry: Mapped[dict] = mapped_column(JSON)
    points: Mapped[list] = mapped_column(JSON, default=list)
    image_filename: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    published_by: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    __mapper_args__ = {'version_id_col': revision}

class AdminWorkflow(Scoped, Base):
    __tablename__ = 'admin_workflows'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    name: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(40))
    map_id: Mapped[str] = mapped_column(String(100))
    map_revision: Mapped[str] = mapped_column(String(40))
    checkpoint_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default='draft')
    errors: Mapped[list] = mapped_column(JSON, default=list)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    validated_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    __mapper_args__ = {'version_id_col': revision}

class AdminSetting(Scoped, Base):
    __tablename__ = 'admin_settings'
    group: Mapped[str] = mapped_column(String(40))
    values: Mapped[dict] = mapped_column(JSON, default=dict)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    __table_args__ = (UniqueConstraint('property_id', 'group'),)
    __mapper_args__ = {'version_id_col': revision}

class MappingSession(Scoped, Base):
    __tablename__ = 'mapping_sessions'
    floor_id: Mapped[str] = mapped_column(ForeignKey('floors.id'))
    robot_id: Mapped[str | None] = mapped_column(ForeignKey('robots.id'), nullable=True)
    map_version_id: Mapped[str | None] = mapped_column(ForeignKey('admin_map_versions.id'), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default='prepared')
    created_by: Mapped[str] = mapped_column(ForeignKey('users.id'))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    __table_args__ = (Index('uq_mapping_session_prepared_floor','floor_id',unique=True,
        sqlite_where=text("status = 'prepared'"),postgresql_where=text("status = 'prepared'")),)
    __mapper_args__ = {'version_id_col': revision}

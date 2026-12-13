"""SQLAlchemy ORM models for DataGate metadata, scan history, findings, and settings."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class SchemaMigration(Base):
    __tablename__ = "schema_migrations"

    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    root_path: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True, index=True)
    format: Mapped[str] = mapped_column(String(32), nullable=False, default="yolo")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    last_scan_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    scans: Mapped[List["Scan"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan", order_by="Scan.started_at.desc()"
    )
    versions: Mapped[List["DatasetVersion"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class Scan(Base):
    __tablename__ = "scans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    format: Mapped[str] = mapped_column(String(32), nullable=False)
    root_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    config_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    total_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_files_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_images: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_images: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    corrupted_images: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_annotations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    total_issues: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    critical_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    high_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    medium_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    low_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    info_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    engine_version: Mapped[str] = mapped_column(String(32), nullable=False, default="0.1.0")

    dataset: Mapped["Dataset"] = relationship(back_populates="scans")
    progress: Mapped[Optional["ScanProgressRecord"]] = relationship(
        back_populates="scan", uselist=False, cascade="all, delete-orphan"
    )
    detector_runs: Mapped[List["DetectorRun"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    images: Mapped[List["ScannedImage"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    skipped_files: Mapped[List["SkippedFile"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    findings: Mapped[List["Finding"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    duplicate_groups: Mapped[List["DuplicateGroup"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    class_distributions: Mapped[List["ClassDistribution"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )
    reports: Mapped[List["Report"]] = relationship(
        back_populates="scan", cascade="all, delete-orphan"
    )


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("dataset_id", "version_number", name="uq_dataset_version_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="versions")


class ScanProgressRecord(Base):
    __tablename__ = "scan_progress"

    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), primary_key=True
    )
    current_stage: Mapped[str] = mapped_column(String(64), nullable=False, default="initializing")
    current_detector: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    files_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    elapsed_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    issues_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    severity_counts_json: Mapped[Dict[str, int]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    scan: Mapped["Scan"] = relationship(back_populates="progress")


class DetectorRun(Base):
    __tablename__ = "detector_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    detector_name: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    issues_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    scan: Mapped["Scan"] = relationship(back_populates="detector_runs")


class ScannedImage(Base):
    __tablename__ = "scanned_images"
    __table_args__ = (
        Index("ix_scanned_images_scan_split", "scan_id", "split"),
        Index("ix_scanned_images_scan_sha256", "scan_id", "sha256"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    canonical_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    split: Mapped[str] = mapped_column(String(64), nullable=False, default="unspecified")
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    aspect_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    format_name: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    color_mode: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_grayscale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mean_r: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mean_g: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mean_b: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    std_brightness: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    blur_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    phash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_corrupted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    annotation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    labels_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    boxes_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    scan: Mapped["Scan"] = relationship(back_populates="images")


class SkippedFile(Base):
    __tablename__ = "skipped_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    scan: Mapped["Scan"] = relationship(back_populates="skipped_files")


class Finding(Base):
    __tablename__ = "findings"
    __table_args__ = (
        Index("ix_findings_scan_severity", "scan_id", "severity"),
        Index("ix_findings_scan_detector", "scan_id", "detector_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    issue_id: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_name: Mapped[str] = mapped_column(String(64), nullable=False)
    detector_version: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    certainty: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    split: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    class_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    evidence_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    why_flagged: Mapped[str] = mapped_column(Text, nullable=False, default="")
    possible_consequences: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recommended_next_step: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sample_paths_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    scan: Mapped["Scan"] = relationship(back_populates="findings")


class DuplicateGroup(Base):
    __tablename__ = "duplicate_groups"
    __table_args__ = (Index("ix_dup_groups_scan_type", "scan_id", "group_type"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    group_type: Mapped[str] = mapped_column(String(16), nullable=False)  # exact | near
    signature: Mapped[str] = mapped_column(String(128), nullable=False)
    max_hamming_distance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    min_similarity: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    splits_involved_json: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    is_cross_split: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    member_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    scan: Mapped["Scan"] = relationship(back_populates="duplicate_groups")
    members: Mapped[List["DuplicateGroupMember"]] = relationship(
        back_populates="group", cascade="all, delete-orphan"
    )


class DuplicateGroupMember(Base):
    __tablename__ = "duplicate_group_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    group_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("duplicate_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scanned_image_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("scanned_images.id", ondelete="SET NULL"), nullable=True
    )
    relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    split: Mapped[str] = mapped_column(String(64), nullable=False, default="unspecified")
    sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    phash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    hamming_distance_to_anchor: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    similarity_to_anchor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    group: Mapped["DuplicateGroup"] = relationship(back_populates="members")


class ClassDistribution(Base):
    __tablename__ = "class_distributions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    split: Mapped[str] = mapped_column(String(64), nullable=False)
    class_id: Mapped[int] = mapped_column(Integer, nullable=False)
    class_name: Mapped[str] = mapped_column(String(128), nullable=False)
    image_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    annotation_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    scan: Mapped["Scan"] = relationship(back_populates="class_distributions")


class Comparison(Base):
    __tablename__ = "comparisons"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    base_scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("scans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    format: Mapped[str] = mapped_column(String(16), nullable=False)  # html | json | csv
    file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    scan: Mapped["Scan"] = relationship(back_populates="reports")


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FileHashCache(Base):
    __tablename__ = "file_hash_cache"

    canonical_path: Mapped[str] = mapped_column(String(1024), primary_key=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mtime_ns: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    phash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

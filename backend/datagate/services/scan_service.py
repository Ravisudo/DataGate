"""Scan execution orchestration, persistence, querying, cancellation, and safe image previews."""

import io
import logging
import threading
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from uuid import uuid4

from PIL import Image
from sqlalchemy import func, select

from datagate import __version__
from datagate.config import get_app_config
from datagate.core.enums import ScanStatus, Severity
from datagate.core.exceptions import (
    DataGateError,
    ScanCancelledError,
    ScanNotFoundError,
    SecurityValidationError,
)
from datagate.core.progress import CancellationToken, ProgressSnapshot
from datagate.core.types import ScanConfigData, ScanExecutionResult
from datagate.models import (
    ClassDistribution,
    Dataset,
    DatasetVersion,
    DetectorRun,
    DuplicateGroup,
    DuplicateGroupMember,
    FileHashCache,
    Finding,
    Scan,
    ScanProgressRecord,
    ScannedImage,
    SkippedFile,
)
from datagate.scanners import compute_dataset_quality_score, run_scan_pipeline
from datagate.schemas import (
    ClassDistributionItem,
    ClassDistributionResponse,
    CreateScanRequest,
    DetectorRunSchema,
    DuplicateGroupMemberSchema,
    DuplicateGroupSchema,
    FindingResponse,
    FindingsListResponse,
    ScanDetailResponse,
    ScanProgressResponse,
    ScanSummaryResponse,
    ScannedImageBoxSchema,
    ScannedImageSchema,
    ScannedImagesResponse,
)
from datagate.security.paths import safe_resolve_within, sanitize_log_value, validate_dataset_root
from datagate.services.settings_service import SettingsService
from datagate.storage import DatabaseManager

logger = logging.getLogger("datagate.scan_service")


def _serialize_image_boxes(img, img_anns, class_names: Dict[int, str]) -> List[Dict]:
    """Convert YOLO or COCO parsed annotations into normalized [x1, y1, x2, y2] overlay dicts."""
    serialized: List[Dict] = []
    for ann in img_anns[:200]:
        if len(ann.bbox) != 4:
            continue
        cname = ann.class_name or (
            class_names.get(ann.class_id) if ann.class_id is not None else None
        ) or (f"class_{ann.class_id}" if ann.class_id is not None else "unknown")
        err: Optional[str] = "; ".join(ann.parse_errors) if ann.parse_errors else None
        valid = not bool(ann.parse_errors)

        if ann.bbox_is_normalized:
            xc, yc, bw, bh = ann.bbox
            x1 = xc - bw / 2.0
            y1 = yc - bh / 2.0
            x2 = xc + bw / 2.0
            y2 = yc + bh / 2.0
            area_ratio = max(0.0, bw * bh)
            if bw <= 0.0 or bh <= 0.0:
                valid = False
                err = err or "Zero-area or negative dimension"
            elif not (0.0 <= xc <= 1.0 and 0.0 <= yc <= 1.0 and x1 >= -1e-4 and y1 >= -1e-4 and x2 <= 1.0001 and y2 <= 1.0001):
                valid = False
                err = err or "Out of [0, 1] image bounds"
        else:
            if not img.width or not img.height:
                continue
            x, y, bw, bh = ann.bbox
            x1 = x / img.width
            y1 = y / img.height
            x2 = (x + bw) / img.width
            y2 = (y + bh) / img.height
            area_ratio = max(0.0, (bw * bh) / float(img.width * img.height))
            if bw <= 0.0 or bh <= 0.0:
                valid = False
                err = err or "Zero-area or negative dimension"
            elif x < 0.0 or y < 0.0 or (x + bw) > img.width + 0.5 or (y + bh) > img.height + 0.5:
                valid = False
                err = err or "Box exceeds image bounds"

        serialized.append(
            {
                "class_id": ann.class_id,
                "class_name": cname,
                "x1": round(x1, 5),
                "y1": round(y1, 5),
                "x2": round(x2, 5),
                "y2": round(y2, 5),
                "area_ratio": round(area_ratio, 6),
                "valid": valid,
                "error": err,
            }
        )
    return serialized


class ScanService:
    """Coordinates dataset scans, live progress persistence, cancellation, and query APIs."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self._lock = threading.Lock()
        self._active_tokens: Dict[str, CancellationToken] = {}
        self._live_progress: Dict[str, ProgressSnapshot] = {}
        self._threads: Dict[str, threading.Thread] = {}

    def _build_scan_config(self, req: CreateScanRequest, root: Path) -> ScanConfigData:
        defaults = SettingsService(self.db).get_settings()
        scan_name = (req.scan_name or "").strip() or f"{root.name} ({req.dataset_format.value})"
        enabled = req.enabled_detectors or [
            "file_integrity",
            "exact_duplicates",
            "near_duplicates",
            "image_quality",
            "annotation_validation",
            "annotation_anomaly",
            "class_distribution",
            "dataset_leakage",
        ]
        return ScanConfigData(
            dataset_path=str(root),
            scan_name=scan_name,
            dataset_format=req.dataset_format,
            enabled_detectors=enabled,
            split_folders=req.split_folders,
            class_names=req.class_names,
            coco_annotation_files=req.coco_annotation_files,
            workers=req.workers if req.workers is not None else defaults.default_workers,
            phash_max_distance=(
                req.phash_max_distance
                if req.phash_max_distance is not None
                else defaults.default_phash_threshold
            ),
            blur_laplacian_threshold=(
                req.blur_laplacian_threshold
                if req.blur_laplacian_threshold is not None
                else defaults.default_blur_threshold
            ),
            min_width=req.min_width if req.min_width is not None else defaults.default_min_width,
            min_height=req.min_height if req.min_height is not None else defaults.default_min_height,
            max_aspect_ratio=(
                req.max_aspect_ratio
                if req.max_aspect_ratio is not None
                else defaults.default_max_aspect_ratio
            ),
            max_file_size_mb=(
                req.max_file_size_mb if req.max_file_size_mb is not None else defaults.max_file_size_mb
            ),
            min_bbox_area_ratio=req.min_bbox_area_ratio or 0.0001,
            max_bbox_area_ratio=req.max_bbox_area_ratio or 0.95,
            imbalance_ratio_threshold=req.imbalance_ratio_threshold or 10.0,
            use_hash_cache=req.use_hash_cache and defaults.use_hash_cache,
        )

    def _create_scan_record(self, cfg: ScanConfigData, root: Path) -> Tuple[str, str]:
        scan_id = str(uuid4())
        now = datetime.now(timezone.utc)
        with self.db.session_scope() as session:
            ds = session.execute(
                select(Dataset).where(Dataset.root_path == str(root))
            ).scalar_one_or_none()
            if ds is None:
                ds = Dataset(
                    name=root.name or str(root),
                    root_path=str(root),
                    format=cfg.dataset_format.value,
                    last_scan_at=now,
                )
                session.add(ds)
                session.flush()
            else:
                ds.format = cfg.dataset_format.value
                ds.last_scan_at = now

            scan = Scan(
                id=scan_id,
                dataset_id=ds.id,
                name=cfg.scan_name,
                status=ScanStatus.RUNNING.value,
                format=cfg.dataset_format.value,
                root_path=str(root),
                config_json={
                    "dataset_format": cfg.dataset_format.value,
                    "enabled_detectors": cfg.enabled_detectors,
                    "split_folders": cfg.split_folders,
                    "class_names": cfg.class_names,
                    "coco_annotation_files": cfg.coco_annotation_files,
                    "workers": cfg.workers,
                    "phash_max_distance": cfg.phash_max_distance,
                    "blur_laplacian_threshold": cfg.blur_laplacian_threshold,
                    "min_width": cfg.min_width,
                    "min_height": cfg.min_height,
                    "max_aspect_ratio": cfg.max_aspect_ratio,
                    "max_file_size_mb": cfg.max_file_size_mb,
                    "min_bbox_area_ratio": cfg.min_bbox_area_ratio,
                    "max_bbox_area_ratio": cfg.max_bbox_area_ratio,
                    "imbalance_ratio_threshold": cfg.imbalance_ratio_threshold,
                    "use_hash_cache": cfg.use_hash_cache,
                },
                started_at=now,
                engine_version=__version__,
            )
            session.add(scan)
            session.add(
                ScanProgressRecord(
                    scan_id=scan_id,
                    current_stage="initializing",
                    current_detector="",
                    files_processed=0,
                    total_files=0,
                    progress_pct=0.0,
                    elapsed_seconds=0.0,
                    issues_found=0,
                    skipped_count=0,
                    severity_counts_json={s.value: 0 for s in Severity},
                )
            )
            return scan_id, ds.id

    def start_scan(self, req: CreateScanRequest) -> ScanSummaryResponse:
        root = validate_dataset_root(req.dataset_path)
        cfg = self._build_scan_config(req, root)
        scan_id, _ = self._create_scan_record(cfg, root)

        token = CancellationToken()
        with self._lock:
            self._active_tokens[scan_id] = token

        worker = threading.Thread(
            target=self._execute_and_persist,
            args=(scan_id, cfg, token),
            name=f"datagate-scan-{scan_id[:8]}",
            daemon=True,
        )
        with self._lock:
            self._threads[scan_id] = worker
        worker.start()

        return self.get_scan_summary(scan_id)

    def run_scan_sync(
        self,
        req: CreateScanRequest,
        progress_callback=None,
        cancellation_token: Optional[CancellationToken] = None,
    ) -> ScanSummaryResponse:
        root = validate_dataset_root(req.dataset_path)
        cfg = self._build_scan_config(req, root)
        scan_id, _ = self._create_scan_record(cfg, root)
        token = cancellation_token or CancellationToken()
        with self._lock:
            self._active_tokens[scan_id] = token
        self._execute_and_persist(scan_id, cfg, token, external_progress_cb=progress_callback)
        return self.get_scan_summary(scan_id)

    def _load_hash_cache(self, root: Path) -> Dict[Tuple[str, int, int], Tuple[str, Optional[str]]]:
        prefix = str(root)
        result: Dict[Tuple[str, int, int], Tuple[str, Optional[str]]] = {}
        with self.db.session_scope() as session:
            rows = session.execute(
                select(FileHashCache).where(FileHashCache.canonical_path.startswith(prefix))
            ).scalars().all()
            for row in rows:
                result[(row.canonical_path, row.file_size_bytes, row.mtime_ns)] = (
                    row.sha256,
                    row.phash,
                )
        return result

    def _persist_progress(self, snap: ProgressSnapshot) -> None:
        with self._lock:
            self._live_progress[snap.scan_id] = snap
        try:
            with self.db.session_scope() as session:
                rec = session.get(ScanProgressRecord, snap.scan_id)
                if rec is not None:
                    rec.current_stage = snap.current_stage
                    rec.current_detector = snap.current_detector
                    rec.files_processed = snap.files_processed
                    rec.total_files = snap.total_files
                    rec.progress_pct = snap.progress_pct
                    rec.elapsed_seconds = snap.elapsed_seconds
                    rec.issues_found = snap.issues_found
                    rec.skipped_count = snap.skipped_count
                    rec.severity_counts_json = snap.severity_counts
        except Exception:
            # Avoid crashing scanner thread if concurrent SQLite progress update hits a brief race
            pass

    def _execute_and_persist(
        self,
        scan_id: str,
        cfg: ScanConfigData,
        token: CancellationToken,
        external_progress_cb=None,
    ) -> None:
        def on_progress(snap: ProgressSnapshot) -> None:
            self._persist_progress(snap)
            if external_progress_cb:
                external_progress_cb(snap)

        try:
            cache = self._load_hash_cache(Path(cfg.dataset_path)) if cfg.use_hash_cache else {}
            result = run_scan_pipeline(
                scan_id=scan_id,
                config=cfg,
                cancellation_token=token,
                progress_callback=on_progress,
                hash_cache=cache,
            )
            self._save_completed_scan(result)
        except ScanCancelledError:
            self._mark_scan_cancelled(scan_id)
        except Exception as exc:
            logger.exception("Scan %s failed: %s", sanitize_log_value(scan_id), sanitize_log_value(exc))
            self._mark_scan_failed(scan_id, str(exc))
        finally:
            with self._lock:
                self._active_tokens.pop(scan_id, None)
                self._threads.pop(scan_id, None)

    def _save_completed_scan(self, result: ScanExecutionResult) -> None:
        sev_counts = {s.value: 0 for s in Severity}
        cat_counts: Dict[str, int] = defaultdict(int)
        for f in result.findings:
            sev_counts[f.severity.value] = sev_counts.get(f.severity.value, 0) + 1
            cat_counts[f.category.value] += 1

        corrupted_count = sum(1 for img in result.images if img.is_corrupted)
        valid_count = sum(1 for img in result.images if img.is_valid)
        total_bytes = sum(img.file_size_bytes for img in result.images)
        blur_scores = [img.blur_score for img in result.images if img.blur_score is not None]
        widths = [img.width for img in result.images if img.width is not None]
        heights = [img.height for img in result.images if img.height is not None]

        quality_score = compute_dataset_quality_score(
            total_images=len(result.images),
            corrupted_images=corrupted_count,
            findings=result.findings,
        )

        splits_summary: Dict[str, int] = defaultdict(int)
        for img in result.images:
            splits_summary[img.split] += 1

        box_size_buckets = {
            "tiny (<1%)": 0,
            "small (1-5%)": 0,
            "medium (5-25%)": 0,
            "large (>25%)": 0,
        }
        img_boxes_map: Dict[str, List[Dict]] = {}
        anns_by_img = result.parsed_dataset.annotations_by_image
        for img in result.images:
            boxes = _serialize_image_boxes(
                img,
                anns_by_img.get(img.relative_path, []),
                result.parsed_dataset.class_names,
            )
            img_boxes_map[img.relative_path] = boxes
            for b in boxes:
                ar = b.get("area_ratio") or 0.0
                if ar < 0.01:
                    box_size_buckets["tiny (<1%)"] += 1
                elif ar < 0.05:
                    box_size_buckets["small (1-5%)"] += 1
                elif ar < 0.25:
                    box_size_buckets["medium (5-25%)"] += 1
                else:
                    box_size_buckets["large (>25%)"] += 1

        summary_payload = {
            "total_size_bytes": total_bytes,
            "splits": dict(splits_summary),
            "categories": dict(cat_counts),
            "mean_blur_score": round(sum(blur_scores) / len(blur_scores), 2) if blur_scores else None,
            "min_blur_score": round(min(blur_scores), 2) if blur_scores else None,
            "mean_width": round(sum(widths) / len(widths), 1) if widths else None,
            "mean_height": round(sum(heights) / len(heights), 1) if heights else None,
            "grayscale_images": sum(1 for img in result.images if img.is_grayscale),
            "exact_duplicate_groups": sum(1 for g in result.duplicate_groups if g.group_type == "exact"),
            "near_duplicate_groups": sum(1 for g in result.duplicate_groups if g.group_type == "near"),
            "box_size_buckets": box_size_buckets,
            "parser_metadata": result.parsed_dataset.metadata,
        }

        now = datetime.now(timezone.utc)
        with self.db.session_scope() as session:
            scan = session.get(Scan, result.scan_id)
            if scan is None:
                return

            scan.status = ScanStatus.COMPLETED.value
            scan.completed_at = now
            scan.duration_seconds = result.duration_seconds
            scan.total_files = len(result.images) + len(result.skipped_files)
            scan.files_processed = len(result.images)
            scan.skipped_files_count = len(result.skipped_files)
            scan.total_images = len(result.images)
            scan.valid_images = valid_count
            scan.corrupted_images = corrupted_count
            scan.total_annotations = result.parsed_dataset.total_annotations
            scan.total_issues = len(result.findings)
            scan.critical_count = sev_counts[Severity.CRITICAL.value]
            scan.high_count = sev_counts[Severity.HIGH.value]
            scan.medium_count = sev_counts[Severity.MEDIUM.value]
            scan.low_count = sev_counts[Severity.LOW.value]
            scan.info_count = sev_counts[Severity.INFO.value]
            scan.quality_score = quality_score
            scan.summary_json = summary_payload

            # Assign dataset version
            existing_ver_max = session.execute(
                select(func.max(DatasetVersion.version_number)).where(
                    DatasetVersion.dataset_id == scan.dataset_id
                )
            ).scalar_one()
            next_ver = int(existing_ver_max or 0) + 1
            session.add(
                DatasetVersion(
                    dataset_id=scan.dataset_id,
                    scan_id=scan.id,
                    version_number=next_ver,
                    label=f"v{next_ver}",
                )
            )

            # Persist detector runs
            for run in result.detector_runs:
                session.add(
                    DetectorRun(
                        scan_id=scan.id,
                        detector_name=run.detector_name,
                        detector_version=run.detector_version,
                        status=run.status,
                        issues_count=run.issues_count,
                        duration_ms=run.duration_ms,
                        summary_json=run.summary,
                    )
                )

            # Persist scanned images & map relative_path -> ID
            img_id_by_rel: Dict[str, str] = {}
            for img in result.images:
                img_anns = anns_by_img.get(img.relative_path, [])
                labels = sorted({a.class_name or f"class_{a.class_id}" for a in img_anns if a.class_id is not None})
                db_img = ScannedImage(
                    scan_id=scan.id,
                    relative_path=img.relative_path,
                    canonical_path=img.canonical_path,
                    split=img.split,
                    file_size_bytes=img.file_size_bytes,
                    width=img.width,
                    height=img.height,
                    aspect_ratio=img.aspect_ratio,
                    format_name=img.format_name,
                    color_mode=img.color_mode,
                    is_grayscale=img.is_grayscale,
                    mean_r=img.mean_r,
                    mean_g=img.mean_g,
                    mean_b=img.mean_b,
                    std_brightness=img.std_brightness,
                    blur_score=img.blur_score,
                    sha256=img.sha256,
                    phash=img.phash,
                    is_corrupted=img.is_corrupted,
                    is_valid=img.is_valid,
                    annotation_count=len(img_anns),
                    labels_json=labels,
                    boxes_json=img_boxes_map.get(img.relative_path, []),
                )
                session.add(db_img)
                session.flush()
                img_id_by_rel[img.relative_path] = db_img.id

                # Update hash cache for valid inspected images
                if img.sha256:
                    cached = session.get(FileHashCache, img.canonical_path)
                    if cached is None:
                        session.add(
                            FileHashCache(
                                canonical_path=img.canonical_path,
                                file_size_bytes=img.file_size_bytes,
                                mtime_ns=img.mtime_ns,
                                sha256=img.sha256,
                                phash=img.phash,
                            )
                        )
                    else:
                        cached.file_size_bytes = img.file_size_bytes
                        cached.mtime_ns = img.mtime_ns
                        cached.sha256 = img.sha256
                        cached.phash = img.phash

            # Skipped files
            for skipped in result.skipped_files:
                session.add(
                    SkippedFile(
                        scan_id=scan.id,
                        relative_path=skipped.relative_path,
                        reason=skipped.reason,
                        file_size_bytes=skipped.file_size_bytes,
                    )
                )

            # Findings
            for f in result.findings:
                session.add(
                    Finding(
                        scan_id=scan.id,
                        issue_id=f.issue_id,
                        detector_name=f.detector_name,
                        detector_version=f.detector_version,
                        category=f.category.value,
                        severity=f.severity.value,
                        certainty=f.certainty.value,
                        title=f.title,
                        description=f.description,
                        file_path=f.file_path,
                        split=f.split,
                        class_name=f.class_name,
                        evidence_json=f.evidence,
                        why_flagged=f.why_flagged,
                        possible_consequences=f.possible_consequences,
                        recommended_next_step=f.recommended_next_step,
                        sample_paths_json=f.sample_paths,
                    )
                )

            # Duplicate groups
            for grp in result.duplicate_groups:
                db_grp = DuplicateGroup(
                    scan_id=scan.id,
                    group_type=grp.group_type,
                    signature=grp.signature,
                    max_hamming_distance=grp.max_hamming_distance,
                    min_similarity=grp.min_similarity,
                    splits_involved_json=grp.splits_involved,
                    is_cross_split=grp.is_cross_split,
                    member_count=len(grp.members),
                )
                session.add(db_grp)
                session.flush()
                for m in grp.members:
                    session.add(
                        DuplicateGroupMember(
                            group_id=db_grp.id,
                            scanned_image_id=img_id_by_rel.get(m.relative_path),
                            relative_path=m.relative_path,
                            split=m.split,
                            sha256=m.sha256,
                            phash=m.phash,
                            hamming_distance_to_anchor=m.hamming_distance_to_anchor,
                            similarity_to_anchor=m.similarity_to_anchor,
                            file_size_bytes=m.file_size_bytes,
                            width=m.width,
                            height=m.height,
                        )
                    )

            # Class distribution
            for row in result.class_distribution:
                session.add(
                    ClassDistribution(
                        scan_id=scan.id,
                        split=row.split,
                        class_id=row.class_id,
                        class_name=row.class_name,
                        image_count=row.image_count,
                        annotation_count=row.annotation_count,
                    )
                )

            # Finalize progress record cleanly
            prog = session.get(ScanProgressRecord, scan.id)
            if prog is not None:
                prog.current_stage = "completed"
                prog.current_detector = ""
                prog.files_processed = len(result.images)
                prog.total_files = len(result.images)
                prog.progress_pct = 100.0
                prog.elapsed_seconds = result.duration_seconds
                prog.issues_found = len(result.findings)
                prog.skipped_count = len(result.skipped_files)
                prog.severity_counts_json = sev_counts

    def _mark_scan_cancelled(self, scan_id: str) -> None:
        now = datetime.now(timezone.utc)
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is not None:
                scan.status = ScanStatus.CANCELLED.value
                scan.completed_at = now
                scan.error_message = "Scan cancelled by user before completion."
            prog = session.get(ScanProgressRecord, scan_id)
            if prog is not None:
                prog.current_stage = "cancelled"
                prog.current_detector = ""

    def _mark_scan_failed(self, scan_id: str, error_message: str) -> None:
        now = datetime.now(timezone.utc)
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is not None:
                scan.status = ScanStatus.FAILED.value
                scan.completed_at = now
                scan.error_message = error_message
            prog = session.get(ScanProgressRecord, scan_id)
            if prog is not None:
                prog.current_stage = "failed"
                prog.current_detector = ""

    def cancel_scan(self, scan_id: str) -> ScanProgressResponse:
        with self._lock:
            token = self._active_tokens.get(scan_id)
        if token is not None:
            token.cancel()

        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            if scan.status in {ScanStatus.PENDING.value, ScanStatus.RUNNING.value}:
                scan.status = ScanStatus.CANCELLED.value
                scan.completed_at = datetime.now(timezone.utc)
                scan.error_message = "Cancellation requested by user."
                prog = session.get(ScanProgressRecord, scan_id)
                if prog is not None:
                    prog.current_stage = "cancelling" if token is not None else "cancelled"

        return self.get_progress(scan_id)

    def _to_summary(self, scan: Scan) -> ScanSummaryResponse:
        exists = False
        try:
            exists = Path(scan.root_path).is_dir()
        except OSError:
            exists = False
        return ScanSummaryResponse(
            id=scan.id,
            dataset_id=scan.dataset_id,
            name=scan.name,
            status=scan.status,
            format=scan.format,
            root_path=scan.root_path,
            dataset_exists_on_disk=exists,
            started_at=scan.started_at,
            completed_at=scan.completed_at,
            duration_seconds=scan.duration_seconds,
            total_files=scan.total_files,
            files_processed=scan.files_processed,
            skipped_files_count=scan.skipped_files_count,
            total_images=scan.total_images,
            valid_images=scan.valid_images,
            corrupted_images=scan.corrupted_images,
            total_annotations=scan.total_annotations,
            total_issues=scan.total_issues,
            critical_count=scan.critical_count,
            high_count=scan.high_count,
            medium_count=scan.medium_count,
            low_count=scan.low_count,
            info_count=scan.info_count,
            quality_score=scan.quality_score,
            engine_version=scan.engine_version,
        )

    def list_scans(self, limit: int = 100, status: Optional[str] = None) -> List[ScanSummaryResponse]:
        with self.db.session_scope() as session:
            stmt = select(Scan).order_by(Scan.started_at.desc()).limit(limit)
            if status:
                stmt = stmt.where(Scan.status == status)
            scans = session.execute(stmt).scalars().all()
            return [self._to_summary(s) for s in scans]

    def get_scan_summary(self, scan_id: str) -> ScanSummaryResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            return self._to_summary(scan)

    def get_scan_detail(self, scan_id: str) -> ScanDetailResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            summary = self._to_summary(scan)
            runs = [
                DetectorRunSchema(
                    detector_name=r.detector_name,
                    detector_version=r.detector_version,
                    status=r.status,
                    issues_count=r.issues_count,
                    duration_ms=r.duration_ms,
                    summary=r.summary_json or {},
                )
                for r in scan.detector_runs
            ]
            skipped = [
                {
                    "relative_path": sf.relative_path,
                    "reason": sf.reason,
                    "file_size_bytes": sf.file_size_bytes,
                }
                for sf in scan.skipped_files
            ]
            return ScanDetailResponse(
                **summary.model_dump(),
                config=scan.config_json or {},
                summary=scan.summary_json or {},
                error_message=scan.error_message,
                detector_runs=runs,
                skipped_files=skipped,
            )

    def get_progress(self, scan_id: str) -> ScanProgressResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            with self._lock:
                live = self._live_progress.get(scan_id)
            if live and scan.status == ScanStatus.RUNNING.value:
                return ScanProgressResponse(
                    scan_id=scan_id,
                    status=scan.status,
                    current_stage=live.current_stage,
                    current_detector=live.current_detector,
                    files_processed=live.files_processed,
                    total_files=live.total_files,
                    progress_pct=live.progress_pct,
                    elapsed_seconds=live.elapsed_seconds,
                    issues_found=live.issues_found,
                    skipped_count=live.skipped_count,
                    severity_counts=live.severity_counts,
                    updated_at=datetime.now(timezone.utc),
                )
            rec = session.get(ScanProgressRecord, scan_id)
            if rec is None:
                return ScanProgressResponse(
                    scan_id=scan_id,
                    status=scan.status,
                    current_stage=scan.status,
                    current_detector="",
                    files_processed=scan.files_processed,
                    total_files=scan.total_files,
                    progress_pct=100.0 if scan.status == ScanStatus.COMPLETED.value else 0.0,
                    elapsed_seconds=scan.duration_seconds,
                    issues_found=scan.total_issues,
                    skipped_count=scan.skipped_files_count,
                    severity_counts={},
                )
            return ScanProgressResponse(
                scan_id=scan_id,
                status=scan.status,
                current_stage=rec.current_stage,
                current_detector=rec.current_detector,
                files_processed=rec.files_processed,
                total_files=rec.total_files,
                progress_pct=rec.progress_pct,
                elapsed_seconds=rec.elapsed_seconds,
                issues_found=rec.issues_found,
                skipped_count=rec.skipped_count,
                severity_counts=rec.severity_counts_json or {},
                updated_at=rec.updated_at,
            )

    def get_findings(
        self,
        scan_id: str,
        severity: Optional[str] = None,
        detector: Optional[str] = None,
        category: Optional[str] = None,
        split: Optional[str] = None,
        class_name: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> FindingsListResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")

            stmt = select(Finding).where(Finding.scan_id == scan_id)
            if severity:
                stmt = stmt.where(Finding.severity == severity.upper())
            if detector:
                stmt = stmt.where(Finding.detector_name == detector)
            if category:
                stmt = stmt.where(Finding.category == category)
            if split:
                stmt = stmt.where(Finding.split.ilike(f"%{split}%"))
            if class_name:
                stmt = stmt.where(Finding.class_name == class_name)
            if search:
                pattern = f"%{search}%"
                stmt = stmt.where(
                    (Finding.file_path.ilike(pattern))
                    | (Finding.title.ilike(pattern))
                    | (Finding.description.ilike(pattern))
                )

            all_matching = session.execute(stmt.order_by(Finding.id.asc())).scalars().all()
            total = len(all_matching)
            sliced = all_matching[offset : offset + limit]

            items = [
                FindingResponse(
                    id=f.id,
                    issue_id=f.issue_id,
                    detector_name=f.detector_name,
                    detector_version=f.detector_version,
                    category=f.category,
                    severity=f.severity,
                    certainty=f.certainty,
                    title=f.title,
                    description=f.description,
                    file_path=f.file_path,
                    split=f.split,
                    class_name=f.class_name,
                    evidence=f.evidence_json or {},
                    why_flagged=f.why_flagged,
                    possible_consequences=f.possible_consequences,
                    recommended_next_step=f.recommended_next_step,
                    sample_paths=f.sample_paths_json or [],
                )
                for f in sliced
            ]
            return FindingsListResponse(total=total, limit=limit, offset=offset, items=items)

    def get_duplicates(self, scan_id: str, group_type: Optional[str] = None) -> List[DuplicateGroupSchema]:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            stmt = select(DuplicateGroup).where(DuplicateGroup.scan_id == scan_id)
            if group_type:
                stmt = stmt.where(DuplicateGroup.group_type == group_type)
            groups = session.execute(stmt).scalars().all()
            return [
                DuplicateGroupSchema(
                    id=g.id,
                    group_type=g.group_type,
                    signature=g.signature,
                    max_hamming_distance=g.max_hamming_distance,
                    min_similarity=g.min_similarity,
                    splits_involved=g.splits_involved_json or [],
                    is_cross_split=g.is_cross_split,
                    member_count=g.member_count,
                    members=[
                        DuplicateGroupMemberSchema(
                            scanned_image_id=m.scanned_image_id,
                            relative_path=m.relative_path,
                            split=m.split,
                            sha256=m.sha256,
                            phash=m.phash,
                            hamming_distance_to_anchor=m.hamming_distance_to_anchor,
                            similarity_to_anchor=m.similarity_to_anchor,
                            file_size_bytes=m.file_size_bytes,
                            width=m.width,
                            height=m.height,
                        )
                        for m in g.members
                    ],
                )
                for g in groups
            ]

    def get_distribution(self, scan_id: str) -> ClassDistributionResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")
            rows = session.execute(
                select(ClassDistribution).where(ClassDistribution.scan_id == scan_id)
            ).scalars().all()

            items = [
                ClassDistributionItem(
                    split=r.split,
                    class_id=r.class_id,
                    class_name=r.class_name,
                    image_count=r.image_count,
                    annotation_count=r.annotation_count,
                )
                for r in rows
            ]

            by_class: Dict[str, Dict[str, int]] = {}
            by_split: Dict[str, Dict[str, int]] = {}
            for r in rows:
                c_entry = by_class.setdefault(
                    r.class_name,
                    {"class_id": r.class_id, "class_name": r.class_name, "image_count": 0, "annotation_count": 0},
                )
                c_entry["image_count"] += r.image_count
                c_entry["annotation_count"] += r.annotation_count

                s_entry = by_split.setdefault(
                    r.split, {"split": r.split, "image_count": 0, "annotation_count": 0}
                )
                s_entry["image_count"] += r.image_count
                s_entry["annotation_count"] += r.annotation_count

            return ClassDistributionResponse(
                items=items,
                totals_by_class=sorted(by_class.values(), key=lambda x: x["class_id"]),
                totals_by_split=sorted(by_split.values(), key=lambda x: x["split"]),
            )

    def get_images(
        self,
        scan_id: str,
        split: Optional[str] = None,
        only_issues: bool = False,
        search: Optional[str] = None,
        sort_by: str = "path",
        limit: int = 100,
        offset: int = 0,
    ) -> ScannedImagesResponse:
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")

            stmt = select(ScannedImage).where(ScannedImage.scan_id == scan_id)
            if split:
                stmt = stmt.where(ScannedImage.split == split)
            if only_issues:
                stmt = stmt.where((ScannedImage.is_corrupted == True) | (ScannedImage.is_valid == False))  # noqa: E712
            if search:
                stmt = stmt.where(ScannedImage.relative_path.ilike(f"%{search}%"))

            order_col = ScannedImage.relative_path.asc()
            if sort_by == "blur_asc":
                order_col = ScannedImage.blur_score.asc().nullslast()
            elif sort_by == "blur_desc":
                order_col = ScannedImage.blur_score.desc().nullslast()
            elif sort_by == "size_desc":
                order_col = ScannedImage.file_size_bytes.desc()
            elif sort_by == "annotations_desc":
                order_col = ScannedImage.annotation_count.desc()

            all_imgs = session.execute(stmt.order_by(order_col)).scalars().all()
            total = len(all_imgs)
            sliced = all_imgs[offset : offset + limit]

            blur_vals = [i.blur_score for i in all_imgs if i.blur_score is not None]
            blur_buckets = {
                "<50 (Very Soft)": 0,
                "50-99 (Soft)": 0,
                "100-249 (Moderate)": 0,
                "250-499 (Sharp)": 0,
                "500+ (Crisp)": 0,
            }
            for bv in blur_vals:
                if bv < 50:
                    blur_buckets["<50 (Very Soft)"] += 1
                elif bv < 100:
                    blur_buckets["50-99 (Soft)"] += 1
                elif bv < 250:
                    blur_buckets["100-249 (Moderate)"] += 1
                elif bv < 500:
                    blur_buckets["250-499 (Sharp)"] += 1
                else:
                    blur_buckets["500+ (Crisp)"] += 1

            res_buckets = {
                "<256px": 0,
                "256-639px": 0,
                "640-1279px": 0,
                "1280px+": 0,
            }
            for i in all_imgs:
                if i.width and i.height:
                    max_dim = max(i.width, i.height)
                    if max_dim < 256:
                        res_buckets["<256px"] += 1
                    elif max_dim < 640:
                        res_buckets["256-639px"] += 1
                    elif max_dim < 1280:
                        res_buckets["640-1279px"] += 1
                    else:
                        res_buckets["1280px+"] += 1

            return ScannedImagesResponse(
                total=total,
                limit=limit,
                offset=offset,
                items=[
                    ScannedImageSchema(
                        id=i.id,
                        relative_path=i.relative_path,
                        split=i.split,
                        file_size_bytes=i.file_size_bytes,
                        width=i.width,
                        height=i.height,
                        aspect_ratio=i.aspect_ratio,
                        format_name=i.format_name,
                        color_mode=i.color_mode,
                        is_grayscale=i.is_grayscale,
                        mean_r=i.mean_r,
                        mean_g=i.mean_g,
                        mean_b=i.mean_b,
                        std_brightness=i.std_brightness,
                        blur_score=i.blur_score,
                        sha256=i.sha256,
                        phash=i.phash,
                        is_corrupted=i.is_corrupted,
                        is_valid=i.is_valid,
                        annotation_count=i.annotation_count,
                        labels=i.labels_json or [],
                        boxes=[ScannedImageBoxSchema(**b) for b in (i.boxes_json or [])],
                    )
                    for i in sliced
                ],
                quality_summary={
                    "resolution_buckets": res_buckets,
                    "blur_buckets": blur_buckets,
                    "mean_blur_score": round(sum(blur_vals) / len(blur_vals), 2) if blur_vals else None,
                    "min_blur_score": round(min(blur_vals), 2) if blur_vals else None,
                    "max_blur_score": round(max(blur_vals), 2) if blur_vals else None,
                    "grayscale_count": sum(1 for i in all_imgs if i.is_grayscale),
                    "corrupted_count": sum(1 for i in all_imgs if i.is_corrupted),
                },
            )

    def get_image_preview_bytes(
        self,
        scan_id: str,
        relative_path: Optional[str] = None,
        image_id: Optional[str] = None,
    ) -> Tuple[bytes, str]:
        """Safely render a bounded JPEG thumbnail strictly for an image inside the scanned dataset root."""
        with self.db.session_scope() as session:
            scan = session.get(Scan, scan_id)
            if scan is None:
                raise ScanNotFoundError(f"Scan '{scan_id}' not found.")

            img_row: Optional[ScannedImage] = None
            if image_id:
                img_row = session.execute(
                    select(ScannedImage).where(
                        ScannedImage.scan_id == scan_id, ScannedImage.id == image_id
                    )
                ).scalar_one_or_none()
            elif relative_path:
                img_row = session.execute(
                    select(ScannedImage).where(
                        ScannedImage.scan_id == scan_id,
                        ScannedImage.relative_path == relative_path.replace("\\", "/"),
                    )
                ).scalar_one_or_none()

            if img_row is None:
                raise DataGateError("Requested image is not registered in this scan.")

            root = validate_dataset_root(scan.root_path)
            target = safe_resolve_within(root, img_row.relative_path)

        app_cfg = get_app_config()
        Image.MAX_IMAGE_PIXELS = app_cfg.max_image_pixels
        try:
            with Image.open(target) as im:
                im.thumbnail((480, 480), Image.Resampling.BILINEAR)
                rgb = im.convert("RGB")
                out = io.BytesIO()
                rgb.save(out, format="JPEG", quality=82)
                return out.getvalue(), "image/jpeg"
        except Exception as exc:
            raise DataGateError(f"Cannot render preview for corrupted or unreadable image: {exc}") from exc

    def build_scan_bundle_for_report(self, scan_id: str) -> Dict:
        detail = self.get_scan_detail(scan_id)
        findings = self.get_findings(scan_id, limit=5000, offset=0).items
        dups = self.get_duplicates(scan_id)
        dist = self.get_distribution(scan_id)
        return {
            "scan": {
                "id": detail.id,
                "name": detail.name,
                "status": detail.status,
                "format": detail.format,
                "root_path": detail.root_path,
                "started_at": detail.started_at.isoformat(),
                "completed_at": detail.completed_at.isoformat() if detail.completed_at else None,
                "duration_seconds": detail.duration_seconds,
                "total_files": detail.total_files,
                "files_processed": detail.files_processed,
                "skipped_files_count": detail.skipped_files_count,
                "total_images": detail.total_images,
                "valid_images": detail.valid_images,
                "corrupted_images": detail.corrupted_images,
                "total_annotations": detail.total_annotations,
                "total_issues": detail.total_issues,
                "critical_count": detail.critical_count,
                "high_count": detail.high_count,
                "medium_count": detail.medium_count,
                "low_count": detail.low_count,
                "info_count": detail.info_count,
                "quality_score": detail.quality_score,
                "config": detail.config,
            },
            "quality_metrics": detail.summary,
            "detector_runs": [r.model_dump() for r in detail.detector_runs],
            "skipped_files": detail.skipped_files,
            "class_distribution": [row.model_dump() for row in dist.items],
            "duplicate_groups": [g.model_dump() for g in dups],
            "findings": [f.model_dump() for f in findings],
        }

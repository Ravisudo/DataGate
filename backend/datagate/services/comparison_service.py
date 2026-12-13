"""Dataset version comparison service comparing two completed scans."""

from collections import Counter, defaultdict
from typing import Any, Dict, List, Tuple
from uuid import uuid4

from sqlalchemy import select

from datagate.core.enums import ScanStatus
from datagate.core.exceptions import DataGateError, ScanNotFoundError
from datagate.models import (
    ClassDistribution,
    Comparison,
    DatasetVersion,
    DuplicateGroup,
    Finding,
    Scan,
    ScannedImage,
)
from datagate.schemas import ComparisonResponse
from datagate.storage import DatabaseManager


def _finding_signature(f: Finding) -> Tuple[str, str, str, str, str, str]:
    return (
        f.detector_name,
        f.category,
        f.title,
        f.file_path or "",
        f.split or "",
        f.class_name or "",
    )


def _finding_summary_dict(f: Finding) -> Dict[str, Any]:
    return {
        "issue_id": f.issue_id,
        "severity": f.severity,
        "detector_name": f.detector_name,
        "category": f.category,
        "title": f.title,
        "file_path": f.file_path,
        "split": f.split,
        "class_name": f.class_name,
        "description": f.description,
    }


class ComparisonService:
    """Compares two completed scans and persists comparison summaries."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def compare_scans(self, base_scan_id: str, target_scan_id: str) -> ComparisonResponse:
        if base_scan_id == target_scan_id:
            raise DataGateError("Select two different scans to compare.")

        with self.db.session_scope() as session:
            base = session.get(Scan, base_scan_id)
            target = session.get(Scan, target_scan_id)
            if base is None:
                raise ScanNotFoundError(f"Base scan '{base_scan_id}' not found.")
            if target is None:
                raise ScanNotFoundError(f"Target scan '{target_scan_id}' not found.")

            for label, s in (("base", base), ("target", target)):
                if s.status != ScanStatus.COMPLETED.value:
                    raise DataGateError(
                        f"Cannot compare {label} scan '{s.name}' because its status is '{s.status}' (expected 'completed')."
                    )

            base_ver = session.execute(
                select(DatasetVersion).where(DatasetVersion.scan_id == base.id)
            ).scalar_one_or_none()
            target_ver = session.execute(
                select(DatasetVersion).where(DatasetVersion.scan_id == target.id)
            ).scalar_one_or_none()

            base_imgs = {
                img.relative_path: img
                for img in session.execute(
                    select(ScannedImage).where(ScannedImage.scan_id == base.id)
                ).scalars().all()
            }
            target_imgs = {
                img.relative_path: img
                for img in session.execute(
                    select(ScannedImage).where(ScannedImage.scan_id == target.id)
                ).scalars().all()
            }

            base_paths = set(base_imgs.keys())
            target_paths = set(target_imgs.keys())

            added_images = sorted(target_paths - base_paths)
            removed_images = sorted(base_paths - target_paths)
            shared_paths = sorted(base_paths & target_paths)

            changed_hashes: List[Dict[str, Any]] = []
            changed_annotations: List[Dict[str, Any]] = []

            for rel in shared_paths:
                b_img = base_imgs[rel]
                t_img = target_imgs[rel]
                if b_img.sha256 != t_img.sha256:
                    changed_hashes.append(
                        {
                            "relative_path": rel,
                            "base_sha256": (b_img.sha256 or "")[:12],
                            "target_sha256": (t_img.sha256 or "")[:12],
                        }
                    )
                if b_img.annotation_count != t_img.annotation_count or (
                    (b_img.labels_json or []) != (t_img.labels_json or [])
                ):
                    changed_annotations.append(
                        {
                            "relative_path": rel,
                            "base_annotation_count": b_img.annotation_count,
                            "target_annotation_count": t_img.annotation_count,
                            "base_labels": b_img.labels_json or [],
                            "target_labels": t_img.labels_json or [],
                        }
                    )

            # Issues diff via signature multiset
            base_findings = session.execute(
                select(Finding).where(Finding.scan_id == base.id)
            ).scalars().all()
            target_findings = session.execute(
                select(Finding).where(Finding.scan_id == target.id)
            ).scalars().all()

            base_by_sig: Dict[Tuple, List[Finding]] = defaultdict(list)
            for f in base_findings:
                base_by_sig[_finding_signature(f)].append(f)
            target_by_sig: Dict[Tuple, List[Finding]] = defaultdict(list)
            for f in target_findings:
                target_by_sig[_finding_signature(f)].append(f)

            base_counts = Counter({k: len(v) for k, v in base_by_sig.items()})
            target_counts = Counter({k: len(v) for k, v in target_by_sig.items()})

            new_issues: List[Dict[str, Any]] = []
            resolved_issues: List[Dict[str, Any]] = []

            for sig, cnt in (target_counts - base_counts).items():
                for f in target_by_sig[sig][:cnt]:
                    new_issues.append(_finding_summary_dict(f))

            for sig, cnt in (base_counts - target_counts).items():
                for f in base_by_sig[sig][:cnt]:
                    resolved_issues.append(_finding_summary_dict(f))

            # Duplicate group changes
            base_dups = session.execute(
                select(DuplicateGroup).where(DuplicateGroup.scan_id == base.id)
            ).scalars().all()
            target_dups = session.execute(
                select(DuplicateGroup).where(DuplicateGroup.scan_id == target.id)
            ).scalars().all()

            base_exact = sum(1 for g in base_dups if g.group_type == "exact")
            target_exact = sum(1 for g in target_dups if g.group_type == "exact")
            base_near = sum(1 for g in base_dups if g.group_type == "near")
            target_near = sum(1 for g in target_dups if g.group_type == "near")

            # Class distribution changes (aggregate across splits per class_name)
            base_dist_rows = session.execute(
                select(ClassDistribution).where(ClassDistribution.scan_id == base.id)
            ).scalars().all()
            target_dist_rows = session.execute(
                select(ClassDistribution).where(ClassDistribution.scan_id == target.id)
            ).scalars().all()

            base_class_totals: Dict[str, int] = defaultdict(int)
            target_class_totals: Dict[str, int] = defaultdict(int)
            for r in base_dist_rows:
                base_class_totals[r.class_name] += r.annotation_count
            for r in target_dist_rows:
                target_class_totals[r.class_name] += r.annotation_count

            all_classes = sorted(set(base_class_totals.keys()) | set(target_class_totals.keys()))
            class_changes = [
                {
                    "class_name": cname,
                    "base_annotations": base_class_totals.get(cname, 0),
                    "target_annotations": target_class_totals.get(cname, 0),
                    "delta": target_class_totals.get(cname, 0) - base_class_totals.get(cname, 0),
                }
                for cname in all_classes
            ]

            base_size = int((base.summary_json or {}).get("total_size_bytes", 0))
            target_size = int((target.summary_json or {}).get("total_size_bytes", 0))
            base_blur = (base.summary_json or {}).get("mean_blur_score")
            target_blur = (target.summary_json or {}).get("mean_blur_score")

            summary = {
                "base_scan": {
                    "id": base.id,
                    "name": base.name,
                    "version": base_ver.label if base_ver else "v1",
                    "started_at": base.started_at.isoformat(),
                    "total_images": base.total_images,
                    "total_annotations": base.total_annotations,
                    "total_issues": base.total_issues,
                    "quality_score": base.quality_score,
                    "total_size_bytes": base_size,
                    "mean_blur_score": base_blur,
                    "corrupted_images": base.corrupted_images,
                },
                "target_scan": {
                    "id": target.id,
                    "name": target.name,
                    "version": target_ver.label if target_ver else "v2",
                    "started_at": target.started_at.isoformat(),
                    "total_images": target.total_images,
                    "total_annotations": target.total_annotations,
                    "total_issues": target.total_issues,
                    "quality_score": target.quality_score,
                    "total_size_bytes": target_size,
                    "mean_blur_score": target_blur,
                    "corrupted_images": target.corrupted_images,
                },
                "deltas": {
                    "images_delta": target.total_images - base.total_images,
                    "annotations_delta": target.total_annotations - base.total_annotations,
                    "issues_delta": target.total_issues - base.total_issues,
                    "size_bytes_delta": target_size - base_size,
                    "quality_score_delta": (
                        round(target.quality_score - base.quality_score, 1)
                        if target.quality_score is not None and base.quality_score is not None
                        else None
                    ),
                    "corrupted_images_delta": target.corrupted_images - base.corrupted_images,
                    "mean_blur_delta": (
                        round(target_blur - base_blur, 2)
                        if target_blur is not None and base_blur is not None
                        else None
                    ),
                },
                "added_images_count": len(added_images),
                "added_images": added_images[:200],
                "removed_images_count": len(removed_images),
                "removed_images": removed_images[:200],
                "changed_hashes_count": len(changed_hashes),
                "changed_hashes": changed_hashes[:200],
                "changed_annotations_count": len(changed_annotations),
                "changed_annotations": changed_annotations[:200],
                "new_issues_count": len(new_issues),
                "new_issues": new_issues[:300],
                "resolved_issues_count": len(resolved_issues),
                "resolved_issues": resolved_issues[:300],
                "duplicate_groups_delta": {
                    "base_exact": base_exact,
                    "target_exact": target_exact,
                    "exact_delta": target_exact - base_exact,
                    "base_near": base_near,
                    "target_near": target_near,
                    "near_delta": target_near - base_near,
                },
                "class_distribution_changes": class_changes,
            }

            comp = Comparison(
                id=str(uuid4()),
                base_scan_id=base.id,
                target_scan_id=target.id,
                summary_json=summary,
            )
            session.add(comp)
            session.flush()
            return ComparisonResponse(
                id=comp.id,
                base_scan_id=comp.base_scan_id,
                target_scan_id=comp.target_scan_id,
                created_at=comp.created_at,
                summary=comp.summary_json,
            )

    def list_comparisons(self, limit: int = 50) -> List[ComparisonResponse]:
        with self.db.session_scope() as session:
            rows = session.execute(
                select(Comparison).order_by(Comparison.created_at.desc()).limit(limit)
            ).scalars().all()
            return [
                ComparisonResponse(
                    id=c.id,
                    base_scan_id=c.base_scan_id,
                    target_scan_id=c.target_scan_id,
                    created_at=c.created_at,
                    summary=c.summary_json,
                )
                for c in rows
            ]

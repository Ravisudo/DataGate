"""Detector 7: Class distribution counts, imbalance ratios, and cross-split missing classes."""

from collections import defaultdict
from typing import Dict, List, Set, Tuple

from datagate.core.enums import Certainty, DatasetFormat, IssueCategory, Severity
from datagate.core.types import ClassDistributionRow, DetectorFinding
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult


class ClassDistributionDetector(BaseDetector):
    name = "class_distribution"
    version = "1.0.0"
    category = IssueCategory.CLASS_DISTRIBUTION
    description = (
        "Computes examples and annotations per class across splits, flags severe class count "
        "imbalance and missing split classes without conflating imbalance with semantic bias."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        parsed = context.parsed_dataset
        if parsed.dataset_format == DatasetFormat.UNLABELLED:
            return DetectorResult(
                findings=[],
                class_distribution=[],
                summary={"skipped_reason": "Unlabelled dataset has no class labels."},
            )

        # (split, class_id) -> annotation_count and set of image paths
        ann_counts: Dict[Tuple[str, int], int] = defaultdict(int)
        img_sets: Dict[Tuple[str, int], Set[str]] = defaultdict(set)
        all_splits: Set[str] = set()
        global_ann_counts: Dict[int, int] = defaultdict(int)
        class_names: Dict[int, str] = dict(parsed.class_names)

        for img in context.images:
            all_splits.add(img.split)

        for img_rel, anns in parsed.annotations_by_image.items():
            context.cancellation_token.raise_if_cancelled()
            for ann in anns:
                if ann.parse_errors or ann.class_id is None or ann.class_id < 0:
                    continue
                split = ann.split or "unspecified"
                all_splits.add(split)
                ann_counts[(split, ann.class_id)] += 1
                img_sets[(split, ann.class_id)].add(img_rel)
                global_ann_counts[ann.class_id] += 1
                if ann.class_id not in class_names:
                    class_names[ann.class_id] = ann.class_name or f"class_{ann.class_id}"

        rows: List[ClassDistributionRow] = []
        for split in sorted(all_splits):
            for cid in sorted(class_names.keys() | set(global_ann_counts.keys())):
                cname = class_names.get(cid, f"class_{cid}")
                rows.append(
                    ClassDistributionRow(
                        split=split,
                        class_id=cid,
                        class_name=cname,
                        image_count=len(img_sets.get((split, cid), set())),
                        annotation_count=ann_counts.get((split, cid), 0),
                    )
                )

        findings: List[DetectorFinding] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"DIST-{counter:04d}"

        # Class imbalance ratio across observed classes (plus configured classes with 0 samples)
        observed_ids = sorted(set(class_names.keys()) | set(global_ann_counts.keys()))
        if observed_ids:
            counts_list = [(cid, global_ann_counts.get(cid, 0)) for cid in observed_ids]
            non_zero = [(cid, cnt) for cid, cnt in counts_list if cnt > 0]
            zero_classes = [(cid, class_names.get(cid, f"class_{cid}")) for cid, cnt in counts_list if cnt == 0]

            for cid, cname in zero_classes:
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.MEDIUM,
                        certainty=Certainty.DETERMINISTIC,
                        title=f"Configured class '{cname}' has 0 annotations",
                        description=(
                            f"Class '{cname}' (id={cid}) is declared in metadata/mapping but has 0 annotations "
                            "across the scanned dataset."
                        ),
                        class_name=cname,
                        evidence={"class_id": cid, "class_name": cname, "annotation_count": 0},
                        why_flagged="Class exists in dataset class configuration with zero labeled instances.",
                        possible_consequences="Unused output head neurons or stale class configuration.",
                        recommended_next_step="Verify whether examples for this class are missing or remove unused class entry.",
                    )
                )

            if len(non_zero) >= 2:
                max_cid, max_cnt = max(non_zero, key=lambda x: x[1])
                min_cid, min_cnt = min(non_zero, key=lambda x: x[1])
                ratio = round(max_cnt / min_cnt, 2) if min_cnt > 0 else float("inf")
                if ratio >= context.config.imbalance_ratio_threshold:
                    max_name = class_names.get(max_cid, f"class_{max_cid}")
                    min_name = class_names.get(min_cid, f"class_{min_cid}")
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.MEDIUM,
                            certainty=Certainty.HEURISTIC,
                            title=f"High class count imbalance ({ratio:.1f}:1 ratio)",
                            description=(
                                f"Largest class '{max_name}' has {max_cnt} annotations while smallest active class "
                                f"'{min_name}' has {min_cnt} annotations (ratio {ratio:.1f}:1). "
                                "Note: unequal counts measure dataset label distribution only and do not establish bias on their own."
                            ),
                            class_name=min_name,
                            evidence={
                                "max_class": {"id": max_cid, "name": max_name, "count": max_cnt},
                                "min_class": {"id": min_cid, "name": min_name, "count": min_cnt},
                                "imbalance_ratio": ratio,
                                "threshold": context.config.imbalance_ratio_threshold,
                                "measurement_scope": "Raw annotation count distribution only; real-world prevalence or model bias is not measured.",
                            },
                            why_flagged=(
                                f"Max-to-min active class annotation ratio ({ratio:.1f}) meets or exceeds "
                                f"configured threshold ({context.config.imbalance_ratio_threshold:.1f})."
                            ),
                            possible_consequences=(
                                "Severe minority classes may receive weak gradient signal unless weighted loss, "
                                "oversampling, or natural domain prevalence justifies the ratio."
                            ),
                            recommended_next_step=(
                                "Evaluate whether the distribution matches target deployment prevalence; collect "
                                "minority samples or configure class weighting if appropriate."
                            ),
                        )
                    )

        # Missing classes across train / val / test splits
        named_splits = sorted(s for s in all_splits if s in {"train", "val", "test"})
        if len(named_splits) >= 2:
            for cid in observed_ids:
                cname = class_names.get(cid, f"class_{cid}")
                present_splits = [s for s in named_splits if ann_counts.get((s, cid), 0) > 0]
                missing_splits = [s for s in named_splits if ann_counts.get((s, cid), 0) == 0]
                if present_splits and missing_splits:
                    unseen_in_train = "train" in missing_splits
                    findings.append(
                        DetectorFinding(
                            issue_id=next_id(),
                            detector_name=self.name,
                            detector_version=self.version,
                            category=self.category,
                            severity=Severity.HIGH if unseen_in_train else Severity.MEDIUM,
                            certainty=Certainty.DETERMINISTIC,
                            title=(
                                f"Class '{cname}' missing from train split"
                                if unseen_in_train
                                else f"Class '{cname}' missing from {', '.join(missing_splits)} split(s)"
                            ),
                            description=(
                                f"Class '{cname}' (id={cid}) appears in {', '.join(present_splits)} "
                                f"but has 0 annotations in {', '.join(missing_splits)}."
                            ),
                            class_name=cname,
                            split=", ".join(missing_splits),
                            evidence={
                                "class_id": cid,
                                "class_name": cname,
                                "present_splits": present_splits,
                                "missing_splits": missing_splits,
                            },
                            why_flagged="Class coverage is inconsistent across named dataset splits.",
                            possible_consequences=(
                                "If missing from train, the model cannot learn this class; if missing from val/test, "
                                "evaluation metrics cannot measure per-class performance there."
                            ),
                            recommended_next_step="Re-stratify splits so every active class is represented appropriately.",
                        )
                    )

        return DetectorResult(
            findings=findings,
            class_distribution=rows,
            summary={
                "classes_detected": len(observed_ids),
                "splits_detected": sorted(all_splits),
                "total_annotations": sum(global_ann_counts.values()),
            },
        )

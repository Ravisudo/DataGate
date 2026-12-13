"""Detector 8: Cross-split dataset leakage (exact duplicates, perceptual overlap, identifier collisions)."""

import re
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set

import numpy as np

from datagate.core.enums import Certainty, IssueCategory, Severity
from datagate.core.types import (
    DetectorFinding,
    DuplicateGroupData,
    DuplicateGroupMemberData,
    ImageInspectionResult,
)
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult
from datagate.scanners.image_inspector import phash_hamming_distance

_POPCOUNT_8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
_AUG_SUFFIX_RE = re.compile(r"([_-](aug|flip|rot|crop|blur|copy|dup|v\d+|\d+))$", re.IGNORECASE)


def _normalize_stem(rel_path: str) -> str:
    stem = Path(rel_path).stem.lower()
    # Strip trailing augmentation/copy tokens once to spot stem families like img_01 & img_01_aug
    return _AUG_SUFFIX_RE.sub("", stem)


class DatasetLeakageDetector(BaseDetector):
    name = "dataset_leakage"
    version = "1.0.0"
    category = IssueCategory.DATASET_LEAKAGE
    description = (
        "Detects exact duplicates, perceptual near-duplicates, and repeated image identifiers "
        "crossing train/val/test split boundaries."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        splits_present = {img.split for img in context.images if img.split != "unspecified"}
        if len(splits_present) < 2:
            return DetectorResult(
                findings=[],
                summary={
                    "splits_present": sorted(splits_present),
                    "leakage_checks_skipped": len(splits_present) < 2,
                },
            )

        findings: List[DetectorFinding] = []
        leak_groups: List[DuplicateGroupData] = []
        counter = 0

        def next_id() -> str:
            nonlocal counter
            counter += 1
            return f"LEAK-{counter:04d}"

        # 1. Exact SHA-256 overlap across splits
        by_sha: Dict[str, List[ImageInspectionResult]] = defaultdict(list)
        for img in context.images:
            if img.sha256 and img.split != "unspecified":
                by_sha[img.sha256].append(img)

        exact_leak_pairs: Set[tuple[str, str]] = set()
        for sha, members in sorted(by_sha.items(), key=lambda kv: kv[1][0].relative_path):
            member_splits = sorted({m.split for m in members})
            if len(member_splits) < 2:
                continue
            for m in members:
                for o in members:
                    if m.relative_path < o.relative_path:
                        exact_leak_pairs.add((m.relative_path, o.relative_path))

            involves_test_or_val = "train" in member_splits and ("test" in member_splits or "val" in member_splits)
            sample_paths = [m.relative_path for m in members]
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.CRITICAL if involves_test_or_val else Severity.HIGH,
                    certainty=Certainty.DETERMINISTIC,
                    title=f"Cross-split exact duplicate leakage ({', '.join(member_splits)})",
                    description=(
                        f"{len(members)} byte-identical images (SHA-256 {sha[:12]}...) appear across "
                        f"splits: {', '.join(member_splits)}."
                    ),
                    file_path=sample_paths[0],
                    split=", ".join(member_splits),
                    evidence={
                        "sha256": sha,
                        "splits": member_splits,
                        "paths": sample_paths,
                    },
                    why_flagged="Identical file contents exist in multiple evaluation/training splits.",
                    possible_consequences=(
                        "Evaluation metrics on val/test splits are artificially inflated because the model "
                        "has already memorized exact samples during training."
                    ),
                    recommended_next_step=(
                        "Keep the sample strictly in one split (typically train) and remove duplicates from val/test."
                    ),
                    sample_paths=sample_paths,
                )
            )

        # 2. Perceptual near-duplicate overlap across splits
        threshold = max(0, min(64, context.config.phash_max_distance))
        valid_split_imgs = [
            img for img in context.images if img.is_valid and img.phash and img.split != "unspecified"
        ]
        if len(valid_split_imgs) >= 2:
            hashes = np.array([int(img.phash, 16) for img in valid_split_imgs], dtype=np.uint64)
            visited_pairs: Set[tuple[str, str]] = set()
            adjacency: Dict[int, Set[int]] = defaultdict(set)

            for i in range(len(valid_split_imgs) - 1):
                if i % 256 == 0:
                    context.cancellation_token.raise_if_cancelled()
                img_i = valid_split_imgs[i]
                xored = np.bitwise_xor(hashes[i + 1 :], hashes[i])
                dists = _POPCOUNT_8[xored.view(np.uint8).reshape(-1, 8)].sum(axis=1)
                hits = np.nonzero(dists <= threshold)[0]
                for off in hits:
                    j = i + 1 + int(off)
                    img_j = valid_split_imgs[j]
                    if img_i.split == img_j.split:
                        continue
                    if img_i.sha256 and img_i.sha256 == img_j.sha256:
                        continue
                    pair_key = tuple(sorted((img_i.relative_path, img_j.relative_path)))
                    if pair_key in visited_pairs or pair_key in exact_leak_pairs:
                        continue
                    visited_pairs.add(pair_key)
                    adjacency[i].add(j)
                    adjacency[j].add(i)

            seen_nodes: Set[int] = set()
            for start_idx in sorted(adjacency.keys()):
                if start_idx in seen_nodes:
                    continue
                queue = [start_idx]
                comp_indices: List[int] = []
                while queue:
                    cur = queue.pop()
                    if cur in seen_nodes:
                        continue
                    seen_nodes.add(cur)
                    comp_indices.append(cur)
                    for nb in adjacency[cur]:
                        if nb not in seen_nodes:
                            queue.append(nb)

                comp_imgs = [valid_split_imgs[idx] for idx in sorted(comp_indices)]
                comp_splits = sorted({m.split for m in comp_imgs})
                if len(comp_splits) < 2:
                    continue

                anchor = comp_imgs[0]
                assert anchor.phash is not None
                max_dist = 0
                min_sim = 1.0
                members_data: List[DuplicateGroupMemberData] = []
                for m in comp_imgs:
                    dist = phash_hamming_distance(anchor.phash, m.phash or anchor.phash)
                    sim = round(1.0 - (dist / 64.0), 4)
                    max_dist = max(max_dist, dist)
                    min_sim = min(min_sim, sim)
                    members_data.append(
                        DuplicateGroupMemberData(
                            relative_path=m.relative_path,
                            split=m.split,
                            sha256=m.sha256,
                            phash=m.phash,
                            hamming_distance_to_anchor=dist,
                            similarity_to_anchor=sim,
                            file_size_bytes=m.file_size_bytes,
                            width=m.width,
                            height=m.height,
                        )
                    )

                leak_groups.append(
                    DuplicateGroupData(
                        group_type="near",
                        signature=f"leak:{anchor.phash}",
                        max_hamming_distance=max_dist,
                        min_similarity=min_sim,
                        splits_involved=comp_splits,
                        is_cross_split=True,
                        members=members_data,
                    )
                )

                sample_paths = [m.relative_path for m in comp_imgs]
                findings.append(
                    DetectorFinding(
                        issue_id=next_id(),
                        detector_name=self.name,
                        detector_version=self.version,
                        category=self.category,
                        severity=Severity.HIGH,
                        certainty=Certainty.HEURISTIC,
                        title=f"Potential cross-split near-duplicate overlap ({', '.join(comp_splits)})",
                        description=(
                            f"{len(comp_imgs)} visually similar images across {', '.join(comp_splits)} have "
                            f"pHash distance <= {threshold} (min similarity {min_sim * 100:.1f}%). "
                            "Near-duplicate similarity signals overlap risk but does not prove leakage in every case."
                        ),
                        file_path=sample_paths[0],
                        split=", ".join(comp_splits),
                        evidence={
                            "anchor_phash": anchor.phash,
                            "max_hamming_distance": max_dist,
                            "min_similarity": min_sim,
                            "threshold": threshold,
                            "splits": comp_splits,
                            "paths": sample_paths,
                        },
                        why_flagged=(
                            "Distinct image files in different dataset splits share highly similar perceptual hashes."
                        ),
                        possible_consequences=(
                            "Cropped, re-compressed, or augmented copies across splits cause optimistic validation scores; "
                            "however, sequential frames from static cameras may also look similar without true duplication."
                        ),
                        recommended_next_step=(
                            "Compare the grouped image previews side by side and group related scenes/bursts into the same split."
                        ),
                        sample_paths=sample_paths,
                    )
                )

        # 3. Repeated exact/normalized image identifiers (filename stems) across splits
        by_stem: Dict[str, List[ImageInspectionResult]] = defaultdict(list)
        for img in context.images:
            if img.split == "unspecified":
                continue
            by_stem[Path(img.relative_path).stem.lower()].append(img)

        for stem, imgs in sorted(by_stem.items()):
            splits = sorted({m.split for m in imgs})
            if len(splits) < 2:
                continue
            # Skip if already caught as exact byte-identical cross-split group
            unique_shas = {m.sha256 for m in imgs if m.sha256}
            if len(unique_shas) <= 1:
                continue
            sample_paths = [m.relative_path for m in imgs]
            findings.append(
                DetectorFinding(
                    issue_id=next_id(),
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.MEDIUM,
                    certainty=Certainty.REVIEW_RECOMMENDED,
                    title=f"Repeated image identifier '{stem}' across splits",
                    description=(
                        f"Filename stem '{stem}' appears in multiple splits ({', '.join(splits)}) "
                        "with different file hashes."
                    ),
                    file_path=sample_paths[0],
                    split=", ".join(splits),
                    evidence={
                        "stem": stem,
                        "splits": splits,
                        "paths": sample_paths,
                    },
                    why_flagged="Same image basename/identifier exists in multiple dataset splits.",
                    possible_consequences=(
                        "Could indicate processed/re-saved versions of the same source photo across splits, "
                        "or simply generic sequential naming like '001.jpg' per split folder."
                    ),
                    recommended_next_step="Verify whether filenames reflect shared source captures or independent sequential IDs.",
                    sample_paths=sample_paths,
                )
            )

        return DetectorResult(
            findings=findings,
            duplicate_groups=[],  # Near-duplicate & exact-duplicate detectors store DuplicateGroup rows
            summary={
                "splits_evaluated": sorted(splits_present),
                "cross_split_findings": len(findings),
                "cross_split_near_groups": len(leak_groups),
            },
        )

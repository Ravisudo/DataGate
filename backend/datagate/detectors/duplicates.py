"""Detectors 2 & 3: Exact SHA-256 duplicates and perceptual pHash near-duplicates."""

from collections import defaultdict
from typing import Dict, List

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

# Precomputed 8-bit population count lookup table for fast vectorized 64-bit Hamming distance
_POPCOUNT_8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def _hamming_vectorized(anchor: np.uint64, candidates: np.ndarray) -> np.ndarray:
    """Compute exact 64-bit Hamming distance between one anchor hash and N uint64 hashes."""
    xored = np.bitwise_xor(candidates, anchor)
    bytes_view = xored.view(np.uint8).reshape(-1, 8)
    return _POPCOUNT_8[bytes_view].sum(axis=1)


class ExactDuplicateDetector(BaseDetector):
    name = "exact_duplicates"
    version = "1.0.0"
    category = IssueCategory.DUPLICATES
    description = "Groups files with identical SHA-256 byte digests."

    def run(self, context: DetectorContext) -> DetectorResult:
        by_sha: Dict[str, List[ImageInspectionResult]] = defaultdict(list)
        for img in context.images:
            context.cancellation_token.raise_if_cancelled()
            if img.sha256:
                by_sha[img.sha256].append(img)

        groups: List[DuplicateGroupData] = []
        findings: List[DetectorFinding] = []
        counter = 0

        for sha, members in sorted(by_sha.items(), key=lambda kv: kv[1][0].relative_path):
            if len(members) < 2:
                continue
            counter += 1
            splits = sorted({m.split for m in members})
            is_cross_split = len([s for s in splits if s != "unspecified"]) > 1

            member_objs = [
                DuplicateGroupMemberData(
                    relative_path=m.relative_path,
                    split=m.split,
                    sha256=m.sha256,
                    phash=m.phash,
                    hamming_distance_to_anchor=0,
                    similarity_to_anchor=1.0,
                    file_size_bytes=m.file_size_bytes,
                    width=m.width,
                    height=m.height,
                )
                for m in members
            ]
            groups.append(
                DuplicateGroupData(
                    group_type="exact",
                    signature=sha,
                    max_hamming_distance=0,
                    min_similarity=1.0,
                    splits_involved=splits,
                    is_cross_split=is_cross_split,
                    members=member_objs,
                )
            )

            sample_paths = [m.relative_path for m in members]
            findings.append(
                DetectorFinding(
                    issue_id=f"DUP-EXACT-{counter:04d}",
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.HIGH,
                    certainty=Certainty.DETERMINISTIC,
                    title=f"Exact byte-identical duplicate group ({len(members)} files)",
                    description=(
                        f"{len(members)} images share identical SHA-256 digest "
                        f"{sha[:12]}... across splits: {', '.join(splits)}."
                    ),
                    file_path=sample_paths[0],
                    split=splits[0] if len(splits) == 1 else "multiple",
                    evidence={
                        "sha256": sha,
                        "count": len(members),
                        "splits": splits,
                        "is_cross_split": is_cross_split,
                        "file_size_bytes": members[0].file_size_bytes,
                    },
                    why_flagged="Cryptographic SHA-256 file hashes match identically.",
                    possible_consequences=(
                        "Exact duplicates overweight repeated images during training and inflate validation/test "
                        "accuracy if split boundaries are crossed."
                    ),
                    recommended_next_step=(
                        "Keep one canonical sample in the appropriate split and remove redundant copies after checking labels."
                    ),
                    sample_paths=sample_paths,
                )
            )

        return DetectorResult(
            findings=findings,
            duplicate_groups=groups,
            summary={
                "exact_duplicate_groups": len(groups),
                "exact_duplicate_files": sum(len(g.members) for g in groups),
            },
        )


class NearDuplicateDetector(BaseDetector):
    name = "near_duplicates"
    version = "1.0.0"
    category = IssueCategory.DUPLICATES
    description = (
        "Detects visually similar images via 64-bit 2D-DCT perceptual hashing (pHash). "
        "Heuristic signal: visually similar images are not guaranteed duplicates."
    )

    def run(self, context: DetectorContext) -> DetectorResult:
        threshold = max(0, min(64, context.config.phash_max_distance))

        # Collapse byte-identical files to one representative per SHA-256 so exact duplicates
        # are not double-counted as near-duplicates; members are expanded back if paired.
        sha_to_imgs: Dict[str, List[ImageInspectionResult]] = defaultdict(list)
        representatives: List[ImageInspectionResult] = []
        for img in context.images:
            if not img.is_valid or not img.phash:
                continue
            if img.sha256:
                if img.sha256 not in sha_to_imgs:
                    representatives.append(img)
                sha_to_imgs[img.sha256].append(img)
            else:
                representatives.append(img)

        n = len(representatives)
        if n < 2:
            return DetectorResult(
                findings=[],
                duplicate_groups=[],
                summary={"near_duplicate_groups": 0, "near_duplicate_files": 0, "threshold": threshold},
            )

        hashes_u64 = np.array([int(img.phash, 16) for img in representatives], dtype=np.uint64)
        uf = _UnionFind(n)

        # Pairwise vectorized distance scan (chunk-friendly and GIL-free in NumPy)
        for i in range(n - 1):
            if i % 256 == 0:
                context.cancellation_token.raise_if_cancelled()
            dists = _hamming_vectorized(hashes_u64[i], hashes_u64[i + 1 :])
            matched_offsets = np.nonzero(dists <= threshold)[0]
            for offset in matched_offsets:
                uf.union(i, i + 1 + int(offset))

        clusters: Dict[int, List[ImageInspectionResult]] = defaultdict(list)
        for idx, rep in enumerate(representatives):
            clusters[uf.find(idx)].append(rep)

        groups: List[DuplicateGroupData] = []
        findings: List[DetectorFinding] = []
        counter = 0

        for _, reps in sorted(clusters.items(), key=lambda kv: kv[1][0].relative_path):
            if len(reps) < 2:
                continue
            # Expand any exact SHA-256 siblings linked to the representatives
            expanded: List[ImageInspectionResult] = []
            for rep in reps:
                if rep.sha256 and rep.sha256 in sha_to_imgs:
                    expanded.extend(sha_to_imgs[rep.sha256])
                else:
                    expanded.append(rep)

            anchor = expanded[0]
            assert anchor.phash is not None
            member_objs: List[DuplicateGroupMemberData] = []
            max_dist = 0
            min_sim = 1.0
            for m in expanded:
                dist = phash_hamming_distance(anchor.phash, m.phash or anchor.phash)
                sim = round(1.0 - (dist / 64.0), 4)
                max_dist = max(max_dist, dist)
                min_sim = min(min_sim, sim)
                member_objs.append(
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

            counter += 1
            splits = sorted({m.split for m in expanded})
            is_cross_split = len([s for s in splits if s != "unspecified"]) > 1

            groups.append(
                DuplicateGroupData(
                    group_type="near",
                    signature=anchor.phash,
                    max_hamming_distance=max_dist,
                    min_similarity=min_sim,
                    splits_involved=splits,
                    is_cross_split=is_cross_split,
                    members=member_objs,
                )
            )

            sample_paths = [m.relative_path for m in expanded]
            findings.append(
                DetectorFinding(
                    issue_id=f"DUP-NEAR-{counter:04d}",
                    detector_name=self.name,
                    detector_version=self.version,
                    category=self.category,
                    severity=Severity.MEDIUM,
                    certainty=Certainty.HEURISTIC,
                    title=f"Potential near-duplicate visual group ({len(expanded)} images)",
                    description=(
                        f"{len(expanded)} distinct image files have perceptual hash (pHash) Hamming distance "
                        f"<= {threshold} (minimum similarity {min_sim * 100:.1f}%)."
                    ),
                    file_path=sample_paths[0],
                    split=splits[0] if len(splits) == 1 else "multiple",
                    evidence={
                        "anchor_phash": anchor.phash,
                        "max_hamming_distance": max_dist,
                        "min_similarity": min_sim,
                        "configured_threshold": threshold,
                        "count": len(expanded),
                        "splits": splits,
                        "is_cross_split": is_cross_split,
                    },
                    why_flagged=(
                        f"2D-DCT perceptual hashes differ by at most {max_dist} of 64 bits "
                        f"(threshold <= {threshold})."
                    ),
                    possible_consequences=(
                        "Re-encoded, resized, or slightly edited copies can introduce redundancy or leakage; "
                        "note that visually similar burst frames or background-similar scenes are not always duplicates."
                    ),
                    recommended_next_step=(
                        "Visually inspect the grouped previews to confirm whether images are true near-duplicates "
                        "or legitimately distinct samples."
                    ),
                    sample_paths=sample_paths,
                )
            )

        return DetectorResult(
            findings=findings,
            duplicate_groups=groups,
            summary={
                "near_duplicate_groups": len(groups),
                "near_duplicate_files": sum(len(g.members) for g in groups),
                "threshold": threshold,
            },
        )

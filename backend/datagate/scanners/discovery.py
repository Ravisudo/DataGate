"""Streaming local dataset directory walker with symlink safety and split inference."""

import os
from pathlib import Path
from typing import Dict, List, Set, Tuple

from datagate.core.progress import CancellationToken
from datagate.core.types import DiscoveredFile, ScanConfigData, SkippedFileRecord
from datagate.parsers.registry import SUPPORTED_IMAGE_EXTENSIONS
from datagate.security.paths import check_symlink_within_root

_KNOWN_ANNOTATION_OR_META_EXTS = {".txt", ".json", ".yaml", ".yml", ".names"}
_IGNORED_OS_FILES = {".ds_store", "thumbs.db", "desktop.ini"}


def _infer_split(rel_parts: Tuple[str, ...], split_folders: Dict[str, str]) -> str:
    lower_parts = [p.lower() for p in rel_parts[:-1]]
    custom_map = {v.lower(): k for k, v in split_folders.items() if v}
    aliases = {
        "train": "train",
        "training": "train",
        "val": "val",
        "valid": "val",
        "validation": "val",
        "test": "test",
        "testing": "test",
    }
    for part in lower_parts:
        if part in custom_map:
            return custom_map[part]
        if part in aliases:
            return aliases[part]
    return "unspecified"


def discover_dataset_files(
    root: Path,
    config: ScanConfigData,
    cancellation_token: CancellationToken,
) -> Tuple[List[DiscoveredFile], List[SkippedFileRecord]]:
    """Walk `root` without following symlinks and catalog supported images and skipped files."""
    discovered: List[DiscoveredFile] = []
    skipped: List[SkippedFileRecord] = []
    seen_case_insensitive_rels: Set[str] = set()

    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        cancellation_token.raise_if_cancelled()
        current_dir = Path(dirpath)

        # Prune hidden/system directories and unsafe symlinks deterministically
        safe_dirnames: List[str] = []
        for dname in sorted(dirnames):
            if dname.startswith(".") or dname == "__pycache__":
                continue
            dpath = current_dir / dname
            if dpath.is_symlink():
                err = check_symlink_within_root(dpath, root)
                if err:
                    rel_dir = dpath.relative_to(root).as_posix()
                    skipped.append(
                        SkippedFileRecord(
                            relative_path=rel_dir,
                            reason=f"Skipped unsafe directory symlink: {err}",
                            file_size_bytes=0,
                        )
                    )
                    continue
            safe_dirnames.append(dname)
        dirnames[:] = safe_dirnames

        for fname in sorted(filenames):
            cancellation_token.raise_if_cancelled()
            fpath = current_dir / fname
            rel_path = fpath.relative_to(root).as_posix()

            if fname.lower() in _IGNORED_OS_FILES or fname.startswith("._"):
                continue

            symlink_err = check_symlink_within_root(fpath, root)
            if symlink_err is not None:
                skipped.append(
                    SkippedFileRecord(
                        relative_path=rel_path,
                        reason=f"Skipped unsafe/unreadable path: {symlink_err}",
                        file_size_bytes=0,
                    )
                )
                continue

            try:
                stat_res = fpath.stat()
            except OSError as exc:
                skipped.append(
                    SkippedFileRecord(
                        relative_path=rel_path,
                        reason=f"Unable to stat file: {exc}",
                        file_size_bytes=0,
                    )
                )
                continue

            ext = fpath.suffix.lower()
            split = _infer_split(fpath.relative_to(root).parts, config.split_folders)
            rel_lower = rel_path.lower()
            is_dup_case = rel_lower in seen_case_insensitive_rels
            seen_case_insensitive_rels.add(rel_lower)

            if ext in SUPPORTED_IMAGE_EXTENSIONS:
                discovered.append(
                    DiscoveredFile(
                        absolute_path=fpath,
                        relative_path=rel_path,
                        extension=ext,
                        file_size_bytes=stat_res.st_size,
                        mtime_ns=stat_res.st_mtime_ns,
                        split=split,
                        is_supported_image=True,
                        is_symlink=fpath.is_symlink(),
                        symlink_error=(
                            "Case-colliding duplicate relative path" if is_dup_case else None
                        ),
                    )
                )
            elif ext in _KNOWN_ANNOTATION_OR_META_EXTS:
                # Annotation/config files are handled by dataset format parsers
                continue
            else:
                skipped.append(
                    SkippedFileRecord(
                        relative_path=rel_path,
                        reason=(
                            f"Unsupported file extension '{ext or '(none)'}'. "
                            "Release 1 supports .jpg, .jpeg, .png, and .webp images."
                        ),
                        file_size_bytes=stat_res.st_size,
                    )
                )

    return discovered, skipped

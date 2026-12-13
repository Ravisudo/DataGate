"""Filesystem path validation, traversal protection, symlink safety, and log sanitization."""

import os
import re
from pathlib import Path
from typing import Iterable, Optional

from datagate.core.exceptions import InvalidDatasetPathError, SecurityValidationError

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

# Guard against scanning entire OS roots accidentally.
_BLOCKED_WINDOWS_SYSTEM_DIRS = {
    "windows",
    "program files",
    "program files (x86)",
    "programdata",
    "$recycle.bin",
    "system volume information",
}


def sanitize_log_value(value: object, max_length: int = 300) -> str:
    """Strip CR/LF and ASCII control characters before logging user-controlled strings."""
    text = str(value)
    cleaned = _CONTROL_CHARS_RE.sub(" ", text).strip()
    if len(cleaned) > max_length:
        return cleaned[: max_length - 3] + "..."
    return cleaned


def sanitize_filename(name: str, fallback: str = "report") -> str:
    """Return a filesystem-safe basename without path separators or traversal tokens."""
    cleaned = _SAFE_FILENAME_RE.sub("_", (name or "").strip()).strip("._-")
    return cleaned[:80] if cleaned else fallback


def contains_traversal_segment(raw_path: str) -> bool:
    """Check whether a raw path string contains '..' traversal segments or NUL bytes."""
    if "\x00" in raw_path:
        return True
    parts = raw_path.replace("\\", "/").split("/")
    return any(part == ".." for part in parts)


def validate_dataset_root(path_str: str) -> Path:
    """Validate a user-selected local dataset directory safely.

    Rejects empty strings, NUL bytes, UNC network shares, drive roots, OS system folders,
    non-existent paths, files, and unreadable directories.
    """
    if not path_str or not isinstance(path_str, str):
        raise InvalidDatasetPathError("Dataset path must be a non-empty directory path.")

    trimmed = path_str.strip().strip('"').strip("'")
    if not trimmed:
        raise InvalidDatasetPathError("Dataset path must not be blank.")

    if "\x00" in trimmed or any(ord(c) < 32 for c in trimmed):
        raise SecurityValidationError("Dataset path contains invalid control characters.")

    if trimmed.startswith("\\\\") or trimmed.startswith("//"):
        raise SecurityValidationError(
            "Network UNC paths are disabled by default for local-first security. "
            "Please select a local directory."
        )

    candidate = Path(trimmed)
    try:
        resolved = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise InvalidDatasetPathError(f"Dataset directory does not exist: {trimmed}") from exc
    except OSError as exc:
        raise InvalidDatasetPathError(f"Unable to access dataset directory '{trimmed}': {exc}") from exc

    if not resolved.is_dir():
        raise InvalidDatasetPathError(f"Path is not a directory: {resolved}")

    # Disallow scanning filesystem root (e.g. C:\ or /) or core OS directories
    if resolved == resolved.anchor or str(resolved) == resolved.drive + os.sep:
        raise SecurityValidationError(
            f"Scanning a full drive or filesystem root ({resolved}) is not permitted."
        )

    parts_lower = [p.lower() for p in resolved.parts]
    if len(parts_lower) >= 2 and parts_lower[1] in _BLOCKED_WINDOWS_SYSTEM_DIRS:
        raise SecurityValidationError(
            f"Scanning system directory '{resolved}' is blocked for safety."
        )

    if not os.access(resolved, os.R_OK):
        raise InvalidDatasetPathError(f"Directory is not readable: {resolved}")

    return resolved


def check_symlink_within_root(path: Path, root: Path) -> Optional[str]:
    """Verify that neither `path` nor any intermediate symlink escapes `root`.

    Returns an error string if unsafe, or None if safe.
    """
    try:
        root_resolved = root.resolve(strict=True)
    except OSError as exc:
        return f"Dataset root became inaccessible: {exc}"

    try:
        # Inspect every ancestor between root and path for escaping symlinks
        rel_parts = path.relative_to(root).parts
    except ValueError:
        # Compare resolved paths if path was already resolved differently
        try:
            resolved = path.resolve(strict=True)
        except OSError as exc:
            return f"Cannot resolve file path: {exc}"
        if not resolved.is_relative_to(root_resolved):
            return "Path escapes the selected dataset directory."
        return None

    cursor = root
    for part in rel_parts:
        cursor = cursor / part
        if cursor.is_symlink():
            try:
                target = cursor.resolve(strict=True)
            except OSError as exc:
                return f"Broken or unreadable symbolic link ({exc})."
            if not target.is_relative_to(root_resolved):
                return "Symbolic link points outside the selected dataset directory."

    try:
        resolved_final = path.resolve(strict=True)
    except OSError as exc:
        return f"Unreadable file path: {exc}"

    if not resolved_final.is_relative_to(root_resolved):
        return "Resolved file path escapes the selected dataset directory."

    return None


def safe_resolve_within(root: Path, relative_path: str) -> Path:
    """Safely resolve a relative path inside `root`, rejecting traversal and symlink escapes."""
    if not relative_path or contains_traversal_segment(relative_path):
        raise SecurityValidationError("Invalid relative path: traversal segments are not allowed.")

    normalized = relative_path.replace("\\", "/").lstrip("/")
    if Path(normalized).is_absolute():
        raise SecurityValidationError("Absolute paths are not permitted inside relative references.")

    candidate = root / Path(*[p for p in normalized.split("/") if p and p != "."])
    err = check_symlink_within_root(candidate, root)
    if err:
        raise SecurityValidationError(err)

    return candidate.resolve(strict=True)


def is_within_any_root(candidate: Path, roots: Iterable[Path]) -> bool:
    """Return True if candidate resolves cleanly inside any allowed root directory."""
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return False
    for root in roots:
        try:
            root_resolved = root.resolve(strict=True)
        except OSError:
            continue
        if resolved.is_relative_to(root_resolved):
            return True
    return False

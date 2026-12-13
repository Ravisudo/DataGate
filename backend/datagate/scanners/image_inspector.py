"""Read-only, memory-conscious CPU image inspector (integrity, SHA-256, pHash, quality metrics)."""

import hashlib
from pathlib import Path
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

from datagate.core.types import DiscoveredFile, ImageInspectionResult

_HASH_CHUNK_SIZE = 64 * 1024
_MAX_ANALYSIS_DIM = 1024


def compute_sha256_streaming(file_path: Path) -> str:
    """Compute SHA-256 digest using bounded chunked reads so large files never spike RAM."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(_HASH_CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def compute_phash_from_gray(gray_u8: np.ndarray) -> str:
    """Compute deterministic 64-bit 2D-DCT perceptual hash (pHash) from a grayscale uint8 image."""
    resized = cv2.resize(gray_u8, (32, 32), interpolation=cv2.INTER_AREA)
    dct_coeffs = cv2.dct(np.float32(resized))
    low_freq = dct_coeffs[:8, :8].flatten()
    # Exclude DC component (index 0) when computing median threshold for lighting invariance
    ac_terms = low_freq[1:]
    median_val = float(np.median(ac_terms)) if ac_terms.size else 0.0
    bits = 0
    for idx, val in enumerate(low_freq):
        if float(val) > median_val:
            bits |= 1 << idx
    return f"{bits:016x}"


def phash_hamming_distance(hash_a: str, hash_b: str) -> int:
    """Compute Hamming distance between two 64-bit hex pHashes."""
    return (int(hash_a, 16) ^ int(hash_b, 16)).bit_count()


def inspect_image_file(
    discovered: DiscoveredFile,
    max_file_size_bytes: int,
    max_image_pixels: int,
    cached_hashes: Optional[Tuple[str, Optional[str]]] = None,
) -> ImageInspectionResult:
    """Safely inspect an image file in read-only mode without modifying original data."""
    fpath = discovered.absolute_path
    canonical = str(fpath.resolve())
    result = ImageInspectionResult(
        relative_path=discovered.relative_path,
        canonical_path=canonical,
        split=discovered.split,
        file_size_bytes=discovered.file_size_bytes,
        mtime_ns=discovered.mtime_ns,
        extension=discovered.extension,
    )

    if discovered.file_size_bytes == 0:
        result.is_corrupted = True
        result.is_valid = False
        result.corruption_reason = "Zero-byte empty image file (0 bytes)."
        return result

    try:
        sha256_hex = cached_hashes[0] if cached_hashes and cached_hashes[0] else compute_sha256_streaming(fpath)
        result.sha256 = sha256_hex
    except OSError as exc:
        result.is_corrupted = True
        result.is_valid = False
        result.corruption_reason = f"Failed to read file bytes: {exc}"
        return result

    if discovered.file_size_bytes > max_file_size_bytes:
        # Read header dimensions without decoding full raster into memory
        try:
            Image.MAX_IMAGE_PIXELS = max_image_pixels
            with Image.open(fpath) as header_img:
                w, h = header_img.size
                result.width = w
                result.height = h
                result.aspect_ratio = round(w / h, 4) if h else None
                result.format_name = header_img.format
                result.color_mode = header_img.mode
        except Exception:
            pass
        result.is_valid = False
        result.is_corrupted = False
        result.corruption_reason = (
            f"Image file size ({discovered.file_size_bytes / (1024 * 1024):.2f} MB) exceeds "
            f"configured safety limit ({max_file_size_bytes / (1024 * 1024):.0f} MB)."
        )
        return result

    try:
        Image.MAX_IMAGE_PIXELS = max_image_pixels
        with Image.open(fpath) as im:
            w, h = im.size
            if w <= 0 or h <= 0:
                result.is_corrupted = True
                result.is_valid = False
                result.corruption_reason = f"Invalid image dimensions: {w}x{h}."
                return result

            result.width = int(w)
            result.height = int(h)
            result.aspect_ratio = round(w / h, 4)
            result.format_name = im.format
            result.color_mode = im.mode

            # Decode pixel payload fully to catch truncated/corrupted bitstreams
            im.load()

            # Check grayscale status before converting to RGB for channel stats
            mode = im.mode
            rgb_im = im.convert("RGB")
            if max(w, h) > _MAX_ANALYSIS_DIM:
                rgb_im.thumbnail((_MAX_ANALYSIS_DIM, _MAX_ANALYSIS_DIM), Image.Resampling.BILINEAR)

            rgb_arr = np.asarray(rgb_im, dtype=np.uint8)
            if rgb_arr.ndim != 3 or rgb_arr.shape[2] < 3:
                result.is_corrupted = True
                result.is_valid = False
                result.corruption_reason = f"Unexpected decoded array shape: {rgb_arr.shape}."
                return result

            r_mean = float(np.mean(rgb_arr[:, :, 0]))
            g_mean = float(np.mean(rgb_arr[:, :, 1]))
            b_mean = float(np.mean(rgb_arr[:, :, 2]))
            result.mean_r = round(r_mean, 2)
            result.mean_g = round(g_mean, 2)
            result.mean_b = round(b_mean, 2)

            if mode in {"L", "1", "LA"}:
                result.is_grayscale = True
            else:
                channel_diff = np.maximum(
                    np.abs(rgb_arr[:, :, 0].astype(np.int16) - rgb_arr[:, :, 1].astype(np.int16)),
                    np.abs(rgb_arr[:, :, 1].astype(np.int16) - rgb_arr[:, :, 2].astype(np.int16)),
                )
                result.is_grayscale = bool(float(np.mean(channel_diff)) < 1.5)

            gray_u8 = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2GRAY)
            result.std_brightness = round(float(np.std(gray_u8)), 2)

            laplacian_var = float(cv2.Laplacian(gray_u8, cv2.CV_64F).var())
            result.blur_score = round(laplacian_var, 2)

            if cached_hashes and cached_hashes[1]:
                result.phash = cached_hashes[1]
            else:
                result.phash = compute_phash_from_gray(gray_u8)

            result.is_valid = True
            result.is_corrupted = False
            return result

    except Image.DecompressionBombError as exc:
        result.is_corrupted = True
        result.is_valid = False
        result.corruption_reason = f"Decompression bomb / excessive pixel dimensions blocked: {exc}"
        return result
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        result.is_corrupted = True
        result.is_valid = False
        result.corruption_reason = f"Corrupted or unreadable image bitstream: {exc}"
        return result

"""Cooperative thread-safe cancellation and live progress tracking."""

import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional

from datagate.core.enums import Severity
from datagate.core.exceptions import ScanCancelledError


class CancellationToken:
    """Thread-safe cancellation flag checked periodically by workers and detectors."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        if self._event.is_set():
            raise ScanCancelledError("Scan was cancelled by user request.")


@dataclass
class ProgressSnapshot:
    scan_id: str
    current_stage: str
    current_detector: str
    files_processed: int
    total_files: int
    progress_pct: float
    elapsed_seconds: float
    issues_found: int
    skipped_count: int
    severity_counts: Dict[str, int] = field(default_factory=dict)


ProgressCallback = Callable[[ProgressSnapshot], None]


class ProgressTracker:
    """Thread-safe progress accumulator with throttled callback notifications."""

    def __init__(
        self,
        scan_id: str,
        callback: Optional[ProgressCallback] = None,
        min_notify_interval_sec: float = 0.25,
    ) -> None:
        self.scan_id = scan_id
        self._callback = callback
        self._min_interval = min_notify_interval_sec
        self._lock = threading.Lock()
        self._started_at = time.monotonic()
        self._last_notified_at = 0.0

        self.current_stage = "initializing"
        self.current_detector = ""
        self.files_processed = 0
        self.total_files = 0
        self.issues_found = 0
        self.skipped_count = 0
        self.severity_counts: Dict[str, int] = {s.value: 0 for s in Severity}

    def set_stage(self, stage: str, detector: str = "", force: bool = True) -> None:
        with self._lock:
            self.current_stage = stage
            self.current_detector = detector
        self._maybe_notify(force=force)

    def set_total_files(self, total: int) -> None:
        with self._lock:
            self.total_files = max(0, total)
        self._maybe_notify(force=True)

    def increment_processed(self, count: int = 1) -> None:
        with self._lock:
            self.files_processed += count
        self._maybe_notify(force=False)

    def increment_skipped(self, count: int = 1) -> None:
        with self._lock:
            self.skipped_count += count
        self._maybe_notify(force=False)

    def record_issue(self, severity: Severity, count: int = 1) -> None:
        with self._lock:
            self.issues_found += count
            self.severity_counts[severity.value] = self.severity_counts.get(severity.value, 0) + count
        self._maybe_notify(force=False)

    def snapshot(self) -> ProgressSnapshot:
        with self._lock:
            elapsed = max(0.0, time.monotonic() - self._started_at)
            if self.total_files > 0:
                pct = min(100.0, round((self.files_processed / self.total_files) * 100.0, 2))
            else:
                pct = 0.0 if self.current_stage == "initializing" else 100.0
            return ProgressSnapshot(
                scan_id=self.scan_id,
                current_stage=self.current_stage,
                current_detector=self.current_detector,
                files_processed=self.files_processed,
                total_files=self.total_files,
                progress_pct=pct,
                elapsed_seconds=round(elapsed, 2),
                issues_found=self.issues_found,
                skipped_count=self.skipped_count,
                severity_counts=dict(self.severity_counts),
            )

    def _maybe_notify(self, force: bool = False) -> None:
        if not self._callback:
            return
        now = time.monotonic()
        with self._lock:
            if not force and (now - self._last_notified_at) < self._min_interval:
                return
            self._last_notified_at = now
        snap = self.snapshot()
        self._callback(snap)

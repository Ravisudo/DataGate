"""Typed domain exceptions for DataGate."""


class DataGateError(Exception):
    """Base exception for all DataGate operational errors."""


class InvalidDatasetPathError(DataGateError):
    """Raised when a user-provided dataset directory path is invalid or inaccessible."""


class SecurityValidationError(DataGateError):
    """Raised when path traversal, symlink escape, or unsafe file validation fails."""


class UnsupportedFormatError(DataGateError):
    """Raised when an unsupported dataset format or layout is requested."""


class ScanCancelledError(DataGateError):
    """Raised internally when a running scan receives a cooperative cancellation signal."""


class ScanNotFoundError(DataGateError):
    """Raised when a requested scan ID does not exist."""


class ReportGenerationError(DataGateError):
    """Raised when a requested report cannot be rendered or persisted."""

"""Detector registry exporting all built-in quality, duplicate, annotation, and leakage checks."""

from typing import Dict, List

from datagate.detectors.annotations import AnnotationAnomalyDetector, AnnotationValidationDetector
from datagate.detectors.base import BaseDetector, DetectorContext, DetectorResult
from datagate.detectors.distribution import ClassDistributionDetector
from datagate.detectors.duplicates import ExactDuplicateDetector, NearDuplicateDetector
from datagate.detectors.image_quality import ImageQualityDetector
from datagate.detectors.integrity import FileIntegrityDetector
from datagate.detectors.leakage import DatasetLeakageDetector

ALL_DETECTORS: List[BaseDetector] = [
    FileIntegrityDetector(),
    ExactDuplicateDetector(),
    NearDuplicateDetector(),
    ImageQualityDetector(),
    AnnotationValidationDetector(),
    AnnotationAnomalyDetector(),
    ClassDistributionDetector(),
    DatasetLeakageDetector(),
]

DETECTOR_BY_NAME: Dict[str, BaseDetector] = {d.name: d for d in ALL_DETECTORS}


def get_enabled_detectors(names: List[str]) -> List[BaseDetector]:
    if not names:
        return list(ALL_DETECTORS)
    selected: List[BaseDetector] = []
    for name in names:
        if name in DETECTOR_BY_NAME:
            selected.append(DETECTOR_BY_NAME[name])
    return selected


__all__ = [
    "ALL_DETECTORS",
    "AnnotationAnomalyDetector",
    "AnnotationValidationDetector",
    "BaseDetector",
    "ClassDistributionDetector",
    "DETECTOR_BY_NAME",
    "DatasetLeakageDetector",
    "DetectorContext",
    "DetectorResult",
    "ExactDuplicateDetector",
    "FileIntegrityDetector",
    "ImageQualityDetector",
    "NearDuplicateDetector",
    "get_enabled_detectors",
]

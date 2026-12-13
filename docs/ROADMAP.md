# DataGate Product Roadmap

## Release 1: Essential Local MVP (Current)

- [x] Local-first Windows 11 / CPU-only execution (`127.0.0.1` web UI + Python CLI sharing one core engine)
- [x] JPG/JPEG, PNG, and WEBP image inspection
- [x] YOLO object detection, COCO JSON object detection, and unlabelled image support
- [x] File integrity, exact SHA-256 duplicates, pHash near-duplicates, image quality heuristics, annotation validation & geometric anomalies, class distribution, and cross-split leakage detection
- [x] Live scan progress and cooperative cancellation
- [x] Dataset version comparison
- [x] Offline HTML, JSON, and CSV audit report exports
- [x] Extensible `DatasetFormatParser` and `BaseDetector` interfaces

## Release 2: Developer Integrations (Planned)

- [ ] GitHub repository integration & PR quality summary comments
- [ ] Official GitHub Actions workflow (`datagate-action`) for CI/CD quality gates
- [ ] Automated dataset version snapshots & git/DVC hash tracking
- [ ] Scheduled repeatable scans
- [ ] Segmentation polygon/mask and classification folder parsers

## Release 3: Commercial & Multimodal Expansion (Deferred)

- [ ] Audio, Video, Document OCR, and Multimodal dataset parsers
- [ ] Team collaboration workspace with review sign-offs and role-based access control
- [ ] Optional private cloud/VPC worker execution for large enterprise datasets
- [ ] Custom Python/YAML validation rule packs and enterprise governance retention
- [ ] Connectors for PyTorch, Ultralytics, Hugging Face Datasets, and cloud object storage (S3/GCS/Azure Blob)

# Tasks: Video Downloader Script

**Input**: Design documents from `/specs/001-product-spec-video/`
**Prerequisites**: plan.md (✓), research.md (✓), data-model.md (✓), contracts/ (✓)

## Execution Flow (main)
```
1. Load plan.md from feature directory ✓
   → Extract: Python 3.11, crawlee[playwright], yt-dlp, aiofiles, tqdm
   → Structure: Single project with src/ and tests/
2. Load optional design documents: ✓
   → data-model.md: 4 entities (CrawlSession, Page, VideoResource, ManifestEntry)
   → contracts/: CLI interface with 10 optional flags
   → research.md: Technology stack decisions and patterns
3. Generate tasks by category: ✓
   → Setup: Python project, dependencies, linting
   → Tests: CLI contract tests, integration scenarios, entity validation
   → Core: Entity models, crawler module, downloader module, manifest generator, CLI
   → Integration: Async coordination, error handling, progress reporting
   → Polish: Performance tests, cross-platform validation, documentation
4. Apply task rules: ✓
   → Different files = [P] for parallel execution
   → Tests before implementation (TDD enforced)
5. Number tasks sequentially (T001-T030) ✓
6. Generate dependency graph ✓
7. Create parallel execution examples ✓
8. Validate task completeness: ✓
   → CLI contract has tests ✓
   → All entities have model tasks ✓
   → All integration scenarios covered ✓
```

## Format: `[ID] [P?] Description`
- **[P]**: Can run in parallel (different files, no dependencies)
- Include exact file paths in descriptions

## Path Conventions
- **Single project**: `src/`, `tests/` at repository root
- Project structure: `src/video_downloader/` with modules
- Test structure: `tests/contract/`, `tests/integration/`, `tests/unit/`

## Phase 3.1: Setup
- [✓] T001 Create Python project structure with src/video_downloader/ and tests/ directories, setup.py with entry points
- [✓] T002 Initialize Python project with crawlee[playwright], yt-dlp, aiofiles, tqdm dependencies in setup.py
- [✓] T003 [P] Configure black, mypy, and pytest tools in pyproject.toml

## Phase 3.2: Tests First (TDD) ⚠️ MUST COMPLETE BEFORE 3.3
**CRITICAL: These tests MUST be written and MUST FAIL before ANY implementation**

### Contract Tests [P]
- [✓] T004 [P] CLI argument validation test in tests/contract/test_cli_arguments.py
- [✓] T005 [P] CLI exit code behavior test in tests/contract/test_cli_exit_codes.py
- [✓] T006 [P] CLI output format test in tests/contract/test_cli_output.py
- [✓] T007 [P] CLI error handling test in tests/contract/test_cli_error_handling.py

### Entity Model Tests [P]
- [✓] T008 [P] CrawlSession validation test in tests/contract/test_entity_models.py
- [✓] T009 [P] Page entity validation test in tests/contract/test_entity_models.py
- [✓] T010 [P] VideoResource validation test in tests/contract/test_entity_models.py
- [✓] T011 [P] ManifestEntry validation test in tests/contract/test_entity_models.py

### Integration Scenario Tests [P]
- [✓] T012 [P] Basic crawl workflow test in tests/integration/test_crawl_scenarios.py
- [✓] T013 [P] Error recovery workflow test in tests/integration/test_crawl_scenarios.py
- [✓] T014 [P] Concurrent download workflow test in tests/integration/test_crawl_scenarios.py
- [✓] T015 [P] Manifest generation workflow test in tests/integration/test_manifest_scenarios.py
- [✓] T016 [P] Duplicate handling workflow test in tests/integration/test_manifest_scenarios.py

## Phase 3.3: Core Implementation (ONLY after tests are failing)

### Entity Models [P]
- [✓] T017 [P] CrawlSession model with state transitions in src/video_downloader/entities.py
- [✓] T018 [P] Page entity with URL validation in src/video_downloader/entities.py
- [✓] T019 [P] VideoResource entity with download tracking in src/video_downloader/entities.py
- [✓] T020 [P] ManifestEntry entity with serialization in src/video_downloader/entities.py

### Core Modules
- [✓] T021 Crawler module with Crawlee integration in src/video_downloader/crawler.py
- [✓] T022 Downloader module with yt-dlp integration in src/video_downloader/downloader.py
- [✓] T023 Manifest generator with JSON/CSV output in src/video_downloader/manifest.py
- [✓] T024 CLI interface with argparse in src/video_downloader/cli.py

## Phase 3.4: Integration
- [✓] T025 Async coordination between crawler and downloader modules
- [✓] T026 Progress reporting with tqdm integration across all operations
- [✓] T027 Error handling and logging with structured JSON output
- [✓] T028 File system operations with aiofiles and disk space monitoring

## Phase 3.5: Polish
- [✓] T029 [P] Cross-platform compatibility tests in tests/integration/test_cross_platform.py
- [✓] T030 [P] Performance benchmarks for large crawl scenarios in tests/performance/test_benchmarks.py

## Dependencies
### Critical Dependencies (TDD)
- All Phase 3.2 tests (T004-T016) before any Phase 3.3 implementation (T017-T028)
- Entity tests (T008-T011) before entity implementation (T017-T020)
- Contract tests (T004-T007) before CLI implementation (T024)
- Integration tests (T012-T016) before integration work (T025-T028)

### Implementation Dependencies
- T017-T020 (models) must complete before T021-T023 (modules)
- T021-T023 (core modules) must complete before T024 (CLI)
- T024 (CLI) must complete before T025-T028 (integration)
- All core implementation before polish (T029-T030)

### Within-Phase Dependencies
- T001 (project structure) blocks T002-T003
- T021 (crawler) blocks T025 (coordination)
- T022 (downloader) blocks T025 (coordination)
- T023 (manifest) blocks T027 (logging integration)

## Parallel Execution Examples

### Phase 3.2: All Tests in Parallel
```
# Contract tests (different files, independent)
Task: "CLI argument validation test in tests/contract/test_cli_arguments.py"
Task: "CLI exit code behavior test in tests/contract/test_cli_exit_codes.py"
Task: "CLI output format test in tests/contract/test_cli_output.py"
Task: "CLI error handling test in tests/contract/test_cli_error_handling.py"

# Entity tests (different test files, independent)
Task: "CrawlSession validation test in tests/unit/test_crawl_session.py"
Task: "Page entity validation test in tests/unit/test_page.py"
Task: "VideoResource validation test in tests/unit/test_video_resource.py"
Task: "ManifestEntry validation test in tests/unit/test_manifest_entry.py"

# Integration tests (different scenarios, independent)
Task: "Complete crawl-and-download scenario test in tests/integration/test_full_workflow.py"
Task: "Multiple video formats discovery test in tests/integration/test_video_formats.py"
Task: "Link pattern filtering test in tests/integration/test_link_filtering.py"
Task: "Network error handling test in tests/integration/test_network_errors.py"
Task: "File system error handling test in tests/integration/test_filesystem_errors.py"
```

### Phase 3.3: Entity Models in Parallel
```
# All entity models share same file, so sequential implementation required
# But initial stubs can be created in parallel for testing
Task: "CrawlSession model with state transitions in src/video_downloader/models.py"
Task: "Page entity with URL validation in src/video_downloader/models.py"
Task: "VideoResource entity with download tracking in src/video_downloader/models.py"
Task: "ManifestEntry entity with serialization in src/video_downloader/models.py"
```

### Phase 3.5: Polish in Parallel
```
# Performance and compatibility tests (independent)
Task: "Cross-platform compatibility tests in tests/integration/test_cross_platform.py"
Task: "Performance benchmarks for large crawl scenarios in tests/performance/test_benchmarks.py"
```

## Testing Focus Areas
- **Real HTTP Server**: Integration tests use actual local HTTP server, not mocks
- **File System Operations**: Actual file creation/deletion in temporary directories
- **Browser Automation**: Playwright fixtures for JavaScript-rendered pages
- **Cross-Platform**: Windows, macOS, Linux compatibility validation
- **Performance**: Large crawl scenarios (50+ pages, 20+ videos)
- **Error Scenarios**: Network failures, disk full, permission denied, malformed URLs
- **Rate Limiting**: Respect robots.txt and configurable delays

## Task Generation Rules Applied
1. **From CLI Contract**: 4 contract test tasks covering arguments, exit codes, output, errors
2. **From Data Model**: 4 entity model tasks for each core entity + tests
3. **From User Stories**: 5 integration test tasks covering acceptance scenarios + edge cases
4. **From Technical Stack**: Setup tasks for Python + dependencies, modules for each technology
5. **TDD Ordering**: All tests written and failing before any implementation begins
6. **Parallel Marking**: Tests in different files marked [P], shared files sequential

## Validation Checklist ✓
- [✓] All CLI contract aspects have corresponding tests (T004-T007)
- [✓] All entities have model tasks (T008-T011 tests, T017-T020 implementation)
- [✓] All tests come before implementation (Phase 3.2 before 3.3)
- [✓] Parallel tasks truly independent (different files, no shared state)
- [✓] Each task specifies exact file path
- [✓] No task modifies same file as another [P] task (except models.py sequential)

## Notes
- Tests MUST fail before implementing (RED-GREEN-Refactor cycle)
- Commit after each completed task for granular history
- Integration tests require local HTTP server setup
- Cross-platform tests should run on CI/CD pipeline
- Entity models share models.py file, so implement sequentially within T017-T020
- CLI contract tests validate behavior described in contracts/cli-interface.md
- Performance tests should establish baseline metrics for future optimization
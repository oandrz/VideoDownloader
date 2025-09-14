# Implementation Plan: Video Downloader Script

**Branch**: `001-product-spec-video` | **Date**: 2025-09-13 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-product-spec-video/spec.md`

## Execution Flow (/plan command scope)
```
1. Load feature spec from Input path
   → If not found: ERROR "No feature spec at {path}"
2. Fill Technical Context (scan for NEEDS CLARIFICATION)
   → Detect Project Type from context (web=frontend+backend, mobile=app+api)
   → Set Structure Decision based on project type
3. Evaluate Constitution Check section below
   → If violations exist: Document in Complexity Tracking
   → If no justification possible: ERROR "Simplify approach first"
   → Update Progress Tracking: Initial Constitution Check
4. Execute Phase 0 → research.md
   → If NEEDS CLARIFICATION remain: ERROR "Resolve unknowns"
5. Execute Phase 1 → contracts, data-model.md, quickstart.md, agent-specific template file (e.g., `CLAUDE.md` for Claude Code, `.github/copilot-instructions.md` for GitHub Copilot, or `GEMINI.md` for Gemini CLI).
6. Re-evaluate Constitution Check section
   → If new violations: Refactor design, return to Phase 1
   → Update Progress Tracking: Post-Design Constitution Check
7. Plan Phase 2 → Describe task generation approach (DO NOT create tasks.md)
8. STOP - Ready for /tasks command
```

**IMPORTANT**: The /plan command STOPS at step 7. Phases 2-4 are executed by other commands:
- Phase 2: /tasks command creates tasks.md
- Phase 3-4: Implementation execution (manual or via tools)

## Summary
Create a Python CLI script that crawls websites starting from a URL, follows regex-matched links, discovers video resources, downloads them to a local directory, and generates a manifest. Uses crawlee for web crawling and yt-dlp for video extraction/downloading.

## Technical Context
**Language/Version**: Python 3.11 (minimum 3.9+)
**Primary Dependencies**: crawlee[playwright], yt-dlp, aiofiles, tqdm
**Storage**: Local destination directory (no database/persistent queue)
**Testing**: pytest for unit and integration tests, Playwright fixtures for browser tests
**Target Platform**: Cross-platform local workstation (Linux, macOS, Windows)
**Project Type**: single CLI script/package
**Performance Goals**: Default 4 concurrent downloads, reliable discovery/download of all reachable videos
**Constraints**: Local disk space detection, configurable rate limiting, graceful error handling, no resume capability
**Scale/Scope**: Single-run local usage, not optimized for large-scale distributed crawling

## Constitution Check
*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

**Simplicity**:
- Projects: [#] (max 3 - e.g., api, cli, tests)
- Using framework directly? (no wrapper classes)
- Single data model? (no DTOs unless serialization differs)
- Avoiding patterns? (no Repository/UoW without proven need)

**Architecture**:
- EVERY feature as library? (no direct app code)
- Libraries listed: [name + purpose for each]
- CLI per library: [commands with --help/--version/--format]
- Library docs: llms.txt format planned?

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? (test MUST fail first)
- Git commits show tests before implementation?
- Order: Contract→Integration→E2E→Unit strictly followed?
- Real dependencies used? (actual DBs, not mocks)
- Integration tests for: new libraries, contract changes, shared schemas?
- FORBIDDEN: Implementation before test, skipping RED phase

**Observability**:
- Structured logging included?
- Frontend logs → backend? (unified stream)
- Error context sufficient?

**Versioning**:
- Version number assigned? (MAJOR.MINOR.BUILD)
- BUILD increments on every change?
- Breaking changes handled? (parallel tests, migration plan)

## Project Structure

### Documentation (this feature)
```
specs/[###-feature]/
├── plan.md              # This file (/plan command output)
├── research.md          # Phase 0 output (/plan command)
├── data-model.md        # Phase 1 output (/plan command)
├── quickstart.md        # Phase 1 output (/plan command)
├── contracts/           # Phase 1 output (/plan command)
└── tasks.md             # Phase 2 output (/tasks command - NOT created by /plan)
```

### Source Code (repository root)
```
# Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure]
```

**Structure Decision**: Option 1 (Single project) - CLI tool with library structure

## Constitution Check Analysis

**Simplicity**:
- Projects: 1 (video-downloader CLI tool with library core) ✓
- Using framework directly? Yes - crawlee and yt-dlp used directly without wrappers ✓
- Single data model? Yes - core entities without DTOs ✓
- Avoiding patterns? Yes - no Repository/UoW, direct async operations ✓

**Architecture**:
- EVERY feature as library? Yes - core functionality in library, CLI wraps it ✓
- Libraries listed: video_downloader (crawling, downloading, manifest generation) ✓
- CLI per library: video-downloader command with --help/--version/--format ✓
- Library docs: CLAUDE.md format planned ✓

**Testing (NON-NEGOTIABLE)**:
- RED-GREEN-Refactor cycle enforced? Yes - tests written before implementation ✓
- Git commits show tests before implementation? Will be enforced in Phase 3 ✓
- Order: Contract→Integration→E2E→Unit strictly followed? Yes ✓
- Real dependencies used? Yes - actual HTTP server for integration tests ✓
- Integration tests for: new libraries, contract changes, shared schemas? Yes ✓
- FORBIDDEN: Implementation before test, skipping RED phase ✓

**Observability**:
- Structured logging included? Yes - JSON logging with context ✓
- Frontend logs → backend? N/A - single CLI application ✓
- Error context sufficient? Yes - full error context preserved ✓

**Versioning**:
- Version number assigned? Yes - MAJOR.MINOR.BUILD format ✓
- BUILD increments on every change? Will be enforced ✓
- Breaking changes handled? Yes - parallel tests, migration plan ✓

## Phase 0: Outline & Research ✓ COMPLETED
1. **Extract unknowns from Technical Context** above:
   - For each NEEDS CLARIFICATION → research task
   - For each dependency → best practices task
   - For each integration → patterns task

2. **Generate and dispatch research agents**:
   ```
   For each unknown in Technical Context:
     Task: "Research {unknown} for {feature context}"
   For each technology choice:
     Task: "Find best practices for {tech} in {domain}"
   ```

3. **Consolidate findings** in `research.md` using format:
   - Decision: [what was chosen]
   - Rationale: [why chosen]
   - Alternatives considered: [what else evaluated]

**Output**: ✓ research.md completed with all technology decisions resolved

## Phase 1: Design & Contracts ✓ COMPLETED
*Prerequisites: research.md complete*

1. **Extract entities from feature spec** → `data-model.md`:
   - Entity name, fields, relationships
   - Validation rules from requirements
   - State transitions if applicable

2. **Generate API contracts** from functional requirements:
   - For each user action → endpoint
   - Use standard REST/GraphQL patterns
   - Output OpenAPI/GraphQL schema to `/contracts/`

3. **Generate contract tests** from contracts:
   - One test file per endpoint
   - Assert request/response schemas
   - Tests must fail (no implementation yet)

4. **Extract test scenarios** from user stories:
   - Each story → integration test scenario
   - Quickstart test = story validation steps

5. **Update agent file incrementally** (O(1) operation):
   - Run `/scripts/bash/update-agent-context.sh claude` for your AI assistant
   - If exists: Add only NEW tech from current plan
   - Preserve manual additions between markers
   - Update recent changes (keep last 3)
   - Keep under 150 lines for token efficiency
   - Output to repository root

**Output**: ✓ data-model.md, /contracts/cli-interface.md, quickstart.md, CLAUDE.md completed

## Phase 2: Task Planning Approach ✓ PLANNED
*This section describes what the /tasks command will do - DO NOT execute during /plan*

**Task Generation Strategy**:
1. Load `/templates/tasks-template.md` as base structure
2. Generate contract tests from `/contracts/cli-interface.md`:
   - CLI argument validation tests
   - Exit code behavior tests
   - Output format tests
   - Error handling tests
3. Generate integration tests from user scenarios in spec.md:
   - Complete crawl-and-download scenarios
   - Edge case handling (network failures, disk space, etc.)
   - Manifest generation validation
4. Generate unit tests from data-model.md:
   - Entity validation tests
   - State transition tests
   - Serialization tests
5. Generate implementation tasks following TDD order:
   - Core entity classes (CrawlSession, Page, VideoResource, ManifestEntry)
   - Crawler module with Crawlee integration
   - Downloader module with yt-dlp integration
   - Manifest generator
   - CLI interface implementation

**Ordering Strategy**:
1. **Contract Tests First** - CLI behavior validation [P]
2. **Data Model Tests** - Entity validation and relationships [P]
3. **Data Model Implementation** - Make entity tests pass [P]
4. **Integration Tests** - End-to-end scenarios (depends on entities)
5. **Core Library Tests** - Individual module testing [P]
6. **Core Library Implementation** - Crawler, downloader, manifest modules
7. **CLI Tests** - Interface integration testing
8. **CLI Implementation** - Command-line interface wrapper
9. **Documentation Tests** - Quickstart validation
10. **Packaging & Distribution** - Setup.py, entry points, dependencies

**Dependencies**:
- Contract tests are independent [P]
- Entity tests are independent [P]
- Entity implementation depends on entity tests
- Integration tests depend on entities
- Library implementation depends on library tests + entities
- CLI depends on core library
- All tests must pass before corresponding implementation

**Estimated Output**: 28-32 numbered, ordered tasks in tasks.md

**Key Testing Focus**:
- Real HTTP server for integration tests (not mocked)
- Actual file system operations in integration tests
- Browser automation tests using Playwright test fixtures
- Cross-platform compatibility validation (Linux, macOS, Windows)
- Performance benchmarks for large crawl scenarios

**IMPORTANT**: This phase is executed by the /tasks command, NOT by /plan

## Phase 3+: Future Implementation
*These phases are beyond the scope of the /plan command*

**Phase 3**: Task execution (/tasks command creates tasks.md)  
**Phase 4**: Implementation (execute tasks.md following constitutional principles)  
**Phase 5**: Validation (run tests, execute quickstart.md, performance validation)

## Complexity Tracking
*Fill ONLY if Constitution Check has violations that must be justified*

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |


## Progress Tracking
*This checklist is updated during execution flow*

**Phase Status**:
- [x] Phase 0: Research complete (/plan command) - research.md created
- [x] Phase 1: Design complete (/plan command) - data-model.md, contracts/, quickstart.md, CLAUDE.md created
- [x] Phase 2: Task planning complete (/plan command - describe approach only)
- [ ] Phase 3: Tasks generated (/tasks command) - Ready for /tasks command
- [ ] Phase 4: Implementation complete
- [ ] Phase 5: Validation passed

**Gate Status**:
- [x] Initial Constitution Check: PASS - Single project, library-first, TDD enforced
- [x] Post-Design Constitution Check: PASS - Architecture maintains simplicity
- [x] All NEEDS CLARIFICATION resolved - Technical Context fully specified
- [x] Complexity deviations documented - No deviations, design adheres to constitution

**Artifacts Generated**:
- [x] `/specs/001-product-spec-video/research.md` - Technology decisions and rationale
- [x] `/specs/001-product-spec-video/data-model.md` - Core entities and relationships
- [x] `/specs/001-product-spec-video/contracts/cli-interface.md` - CLI contract specification
- [x] `/specs/001-product-spec-video/quickstart.md` - User guide and examples
- [x] `/CLAUDE.md` - Claude Code integration context

---
*Based on Constitution v2.1.1 - See `/memory/constitution.md`*
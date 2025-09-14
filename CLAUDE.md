# CLAUDE.md

This file provides guidance to Claude Code when working with the Video Downloader project.

## Project Overview

Video Downloader is a Python CLI tool that crawls websites to discover and download video content. The tool follows links matching user-specified regex patterns, extracts videos from discovered pages, and saves them locally with a detailed manifest.

## Architecture

### Core Components
- **CLI Interface** (`src/video_downloader/cli.py`): Command-line argument parsing and user interaction
- **Crawler Module** (`src/video_downloader/crawler.py`): Web crawling using Crawlee with Playwright
- **Downloader Module** (`src/video_downloader/downloader.py`): Video extraction and downloading using yt-dlp
- **Manifest Generator** (`src/video_downloader/manifest.py`): Output manifest generation and file management

### Key Dependencies
- **crawlee[playwright]**: Web crawling with JS rendering support
- **yt-dlp**: Robust video extraction from 1000+ sites
- **aiofiles**: Async file I/O for concurrent operations
- **tqdm**: Progress indication for user feedback

### Project Structure
```
src/video_downloader/
├── __init__.py
├── cli.py           # Command-line interface
├── crawler.py       # Web crawling logic
├── downloader.py    # Video download logic
└── manifest.py      # Manifest generation

tests/
├── contract/        # CLI contract tests
├── integration/     # End-to-end tests with test server
└── unit/           # Isolated component tests

specs/001-product-spec-video/
├── spec.md         # Feature specification
├── plan.md         # Implementation plan
├── research.md     # Technology decisions
├── data-model.md   # Data structures
├── quickstart.md   # User guide
└── contracts/      # Interface contracts
```

## Development Workflow

### Testing Strategy (TDD Required)
1. **Contract Tests**: CLI interface and behavior validation
2. **Integration Tests**: Full crawl-and-download scenarios with local test server
3. **Unit Tests**: Individual component testing with mocked dependencies

### Running Tests
```bash
# All tests
pytest

# Specific test categories
pytest tests/contract/      # CLI contract tests
pytest tests/integration/   # Integration tests
pytest tests/unit/         # Unit tests

# With coverage
pytest --cov=video_downloader
```

### Development Setup
```bash
# Install in development mode
pip install -e .

# Install browser binaries for Playwright
python -m playwright install

# Install development dependencies
pip install pytest pytest-asyncio black mypy tqdm
```

### Code Quality
```bash
# Format code
black src/ tests/

# Type checking
mypy src/

# Linting
pylint src/
```

## Key Implementation Patterns

### Async/Await Usage
- All crawling operations use async/await for non-blocking I/O
- Semaphore controls concurrent downloads (default: 4)
- Rate limiting implemented with `asyncio.sleep()`

### Error Handling
- Individual failures don't stop overall process
- Comprehensive error logging with context
- Graceful degradation for network issues
- Retry mechanisms with exponential backoff

### Configuration
- CLI arguments parsed with argparse (built-in)
- Sensible defaults for rate limiting and concurrency
- Configurable through command-line options

## Common Tasks

### Adding New Video Sources
1. Extend video detection patterns in `downloader.py`
2. Add corresponding tests in `tests/integration/`
3. Update supported formats documentation

### Improving Crawling Logic
1. Modify crawler patterns in `crawler.py`
2. Ensure robots.txt compliance is maintained
3. Add integration tests for new crawling scenarios

### Performance Optimization
1. Profile with `cProfile` for bottlenecks
2. Adjust concurrency limits based on testing
3. Monitor memory usage during large crawls

### Adding Output Formats
1. Extend manifest generation in `manifest.py`
2. Add format option to CLI interface
3. Include format-specific tests

## Debugging

### Common Issues
- **Browser binary missing**: Run `python -m playwright install`
- **Permission errors**: Check directory write permissions
- **Network timeouts**: Adjust `--timeout` and `--retries` options
- **Regex issues**: Test patterns at regex101.com first

### Debug Logging
```bash
# Enable verbose logging
video-downloader <url> <pattern> <dir> --verbose

# Python debug mode
PYTHONPATH=. python -m pdb src/video_downloader/cli.py <args>
```

### Testing with Local Content
```bash
# Start local test server (integration tests)
python -m http.server 8000 --directory tests/test_content/
```

## Recent Changes
- Initial project structure created
- Core crawling and download architecture designed
- CLI interface contract defined
- Data model and manifest format specified

## Performance Considerations
- Default 4 concurrent downloads (configurable)
- 1-2 second delay between requests (respectful crawling)
- Memory usage scales with discovered content
- Disk space checking before downloads begin

## Constraints
- Single-run execution (no resume capability)
- Local storage only (no cloud integration)
- Cross-platform compatibility required (Linux, macOS, Windows)
- Respectful crawling with robots.txt compliance

When implementing new features or fixing bugs, ensure all changes maintain compatibility with the CLI contract and follow the established async patterns. Always add corresponding tests following the TDD approach.
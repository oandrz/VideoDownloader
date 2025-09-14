# Research: Video Downloader Implementation

## Technology Decisions

### Web Crawling Framework: Crawlee vs Alternatives

**Decision**: Crawlee[playwright]
**Rationale**:
- Designed specifically for web crawling with built-in rate limiting and robots.txt respect
- Playwright integration handles JavaScript-rendered pages
- Automatic retry mechanisms and error handling
- Python implementation available with good documentation
- Built-in request queuing and deduplication

**Alternatives considered**:
- Scrapy: More complex setup, overkill for single-run usage
- requests + BeautifulSoup: Manual rate limiting, no JS rendering
- Selenium: Heavier resource usage, slower crawling

### Video Extraction: yt-dlp vs Alternatives

**Decision**: yt-dlp
**Rationale**:
- Supports 1000+ sites with video extraction capabilities
- Robust format detection (MP4, AVI, MOV, WebM, etc.)
- Built-in error handling and retry mechanisms
- Active development and maintenance
- Can extract metadata for manifest generation
- Handles various video hosting patterns

**Alternatives considered**:
- youtube-dl: Less actively maintained, fewer supported sites
- requests + direct video URL parsing: Limited format support, fragile
- ffmpeg + custom detection: Complex implementation, limited site support

### Async File Operations: aiofiles

**Decision**: aiofiles
**Rationale**:
- Non-blocking file I/O for concurrent downloads
- Integrates well with asyncio-based crawlee
- Essential for 4+ concurrent downloads without blocking

### Progress Indication: tqdm

**Decision**: tqdm
**Rationale**:
- Simple integration with download progress
- Works with concurrent operations
- Minimal overhead, widely adopted

### CLI Framework: argparse vs Click

**Decision**: argparse (built-in)
**Rationale**:
- Simple CLI with 3 arguments (URL, regex, directory)
- No need for complex subcommands or extensive validation
- Reduces dependencies for single-purpose tool

**Alternatives considered**:
- Click: More features than needed, additional dependency
- typer: Type hints beneficial but adds complexity

## Architecture Patterns

### Project Structure

**Decision**: Single package with CLI entry point
**Rationale**:
- Aligns with Constitution requirement for library-first design
- CLI wrapper around core library functionality
- Easy testing and reusability

```
src/
├── video_downloader/
│   ├── __init__.py
│   ├── crawler.py      # Core crawling logic using Crawlee
│   ├── downloader.py   # Video download logic using yt-dlp
│   ├── manifest.py     # Manifest generation and file handling
│   └── cli.py          # Command-line interface
```

### Concurrency Model

**Decision**: asyncio with semaphore-controlled concurrency
**Rationale**:
- Crawlee is async-first framework
- Natural fit for I/O-bound operations (networking, file writes)
- Semaphore controls concurrent downloads (default 4)
- Rate limiting integrates naturally with async delays

### Error Handling Strategy

**Decision**: Continue-on-error with detailed logging
**Rationale**:
- Individual video download failures shouldn't stop entire operation
- Manifest includes success/failure status for each video
- Structured logging for debugging issues
- Graceful degradation aligns with robustness requirements

### Duplicate Handling

**Decision**: Filename-based deduplication with numeric suffixes
**Rationale**:
- Simple implementation aligning with FR-009
- Preserves all discovered videos
- Clear naming convention (video_1.mp4, video_2.mp4)
- File-based detection avoids complex content hashing

## Testing Strategy

### Unit Testing Approach

**Decision**: pytest with mocked external dependencies
**Rationale**:
- Mock yt-dlp and crawlee for isolated testing
- Test core logic without network dependencies
- Fast execution for TDD cycle

### Integration Testing Approach

**Decision**: pytest with local test server
**Rationale**:
- Test actual crawling and downloading against controlled content
- Use Python's http.server for local test pages
- Include test videos in various formats
- Validate manifest generation and file handling

### Test Data Strategy

**Decision**: Embedded test HTML pages and small test videos
**Rationale**:
- Self-contained test suite
- Various link patterns for regex testing
- Multiple video formats for compatibility testing
- Consistent test environment across platforms

## Dependencies Analysis

### Core Dependencies
- **crawlee[playwright]**: 0.1.0+ (latest stable)
- **yt-dlp**: 2023.10.0+ (actively maintained)
- **aiofiles**: 23.0.0+ (async file I/O)
- **tqdm**: 4.65.0+ (progress bars)

### Development Dependencies
- **pytest**: 7.4.0+ (testing framework)
- **pytest-asyncio**: 0.21.0+ (async test support)
- **black**: 23.0.0+ (code formatting)
- **mypy**: 1.5.0+ (type checking)

### Platform Requirements
- **Python**: 3.9+ (required for modern async features)
- **Browser binaries**: Installed via `playwright install`
- **Disk space**: Variable based on target videos
- **Network**: Outbound HTTP/HTTPS access

## Performance Considerations

### Crawling Performance
- Default 1-2 second delays between requests (configurable)
- Concurrent page processing with single crawlee instance
- Memory usage scales with discovered page count
- robots.txt parsing adds minimal overhead

### Download Performance
- 4 concurrent downloads (configurable via semaphore)
- Progress indication per file and overall
- Disk space checking before downloads begin
- Automatic retry on transient failures

### Memory Usage
- Manifest stored in memory during execution
- Page metadata cached for link processing
- Video URLs queued for download processing
- Estimated 50-200MB for typical usage

## Risk Mitigation

### Network Failures
- Built-in retry mechanisms in crawlee and yt-dlp
- Configurable timeouts and retry counts
- Graceful degradation continues processing remaining videos

### Disk Space Issues
- Pre-flight disk space check before downloads
- Individual file size estimation where possible
- Partial download cleanup on space exhaustion

### Site Blocking/Rate Limiting
- Respects robots.txt by default
- Configurable delays between requests
- User-agent rotation (if needed)
- Exponential backoff on 429 responses

### Large File Handling
- Streaming downloads to avoid memory issues
- Progress indication for large files
- Disk space monitoring during downloads
- Cleanup of incomplete downloads on interruption
# CLI Interface Contract

## Command Line Interface

### Primary Command
```bash
video-downloader <start_url> <link_pattern> <destination_dir> [options]
```

### Required Arguments
- `start_url`: Starting URL for crawling (must be HTTP/HTTPS)
- `link_pattern`: Regular expression for matching links to follow
- `destination_dir`: Directory path where videos will be downloaded

### Optional Arguments
- `--concurrency N`: Number of concurrent downloads (default: 4)
- `--delay N`: Delay between requests in seconds (default: 1.0)
- `--timeout N`: Request timeout in seconds (default: 30)
- `--retries N`: Number of retry attempts for failed downloads (default: 3)
- `--format FORMAT`: Output manifest format (json|csv, default: json)
- `--verbose`: Enable detailed logging output
- `--quiet`: Suppress progress indicators
- `--dry-run`: Discover videos without downloading
- `--help`: Show help message and exit
- `--version`: Show version information and exit

## Input Validation

### URL Validation
- `start_url` must be valid HTTP or HTTPS URL
- URL must be accessible (return 2xx status code)
- URL scheme validation prevents file:// and other protocols

### Pattern Validation
- `link_pattern` must be valid regular expression
- Pattern compilation tested before crawling begins
- Empty pattern defaults to ".*" (match all links)

### Directory Validation
- `destination_dir` must be valid filesystem path
- Directory created if it doesn't exist
- Write permissions verified before starting
- Sufficient disk space checked (configurable threshold)

## Output Contract

### Standard Output (stdout)
```
Starting crawl from: https://example.com
Link pattern: .*\.html$
Destination: ./downloads
Concurrency: 4 downloads

Crawling pages... [████████████████████] 25/25 (100%)
Downloading videos... [████████████████████] 10/12 (83%)

Session completed:
- Pages crawled: 25
- Videos discovered: 12
- Videos downloaded: 10
- Failed downloads: 2
- Total time: 2m 15s

Manifest saved to: ./downloads/manifest.json
```

### Progress Indicators
- Page crawling progress bar with count
- Video download progress bar with success/failure counts
- Individual file download progress (when verbose)
- Estimated time remaining for long operations

### Standard Error (stderr)
```
ERROR: Invalid URL provided: not-a-url
WARNING: 2 videos failed to download
ERROR: Destination directory not writable: /protected/path
INFO: Skipping duplicate video: video1.mp4
```

### Exit Codes
- `0`: Success - all operations completed
- `1`: General error - invalid arguments or configuration
- `2`: Network error - unable to access start URL or critical failures
- `3`: File system error - directory access or disk space issues
- `4`: Validation error - invalid regex pattern or malformed URLs
- `130`: User interruption (Ctrl+C)

## File System Contract

### Downloaded Files
- Files saved with original names when possible
- Duplicate names resolved with numeric suffix: `video_1.mp4`, `video_2.mp4`
- File extensions preserved from original URLs or detected format
- Temporary files cleaned up on completion or interruption

### Manifest File
- Default filename: `manifest.json` in destination directory
- Contains complete session metadata and video list
- JSON format by default, CSV option available
- Created only after successful completion (partial results if interrupted)

### Log Files (when verbose)
- Optional detailed log file: `video-downloader.log`
- Contains debug information, error details, timing data
- Rotated or overwritten on each run

## Error Handling Contract

### Network Errors
- Individual page failures logged but don't stop crawling
- Video download failures logged but don't stop other downloads
- Exponential backoff for rate limiting responses
- Configurable retry attempts with increasing delays

### File System Errors
- Pre-flight checks prevent most file system issues
- Disk space monitoring during downloads
- Partial download cleanup on interruption
- Permission errors reported with specific paths

### User Interruption
- Graceful shutdown on SIGINT (Ctrl+C)
- Current downloads completed if possible
- Partial manifest generated with completed downloads
- Temporary files cleaned up

### Validation Errors
- Invalid arguments result in immediate exit with helpful messages
- Malformed regex patterns explained with examples
- URL accessibility verified before crawling begins
- Clear error messages with suggested corrections

## Library Interface Contract

### Core Library Class
```python
class VideoDownloader:
    def __init__(self, start_url: str, link_pattern: str, destination_dir: Path, **options):
        """Initialize downloader with configuration."""

    async def crawl_and_download(self) -> CrawlSession:
        """Execute complete crawl and download process."""

    async def discover_videos(self) -> list[VideoResource]:
        """Crawl pages and discover videos without downloading."""

    async def download_videos(self, videos: list[VideoResource]) -> list[ManifestEntry]:
        """Download provided videos and return manifest entries."""

    def generate_manifest(self, entries: list[ManifestEntry]) -> str:
        """Generate manifest in specified format."""
```

### Event Callbacks (Optional)
```python
def on_page_crawled(page: Page) -> None:
    """Called when a page is successfully crawled."""

def on_video_discovered(video: VideoResource) -> None:
    """Called when a video is discovered on a page."""

def on_download_progress(video: VideoResource, bytes_downloaded: int, total_bytes: int) -> None:
    """Called periodically during video download."""

def on_download_complete(entry: ManifestEntry) -> None:
    """Called when a video download completes (success or failure)."""
```

This contract ensures the CLI tool is predictable, testable, and provides clear feedback to users while maintaining a clean separation between the command-line interface and the core library functionality.
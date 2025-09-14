# Data Model: Video Downloader

## Core Entities

### CrawlSession
Represents a single execution of the video discovery and download process.

**Fields**:
- `start_url`: str - The initial URL to begin crawling from
- `link_pattern`: str - Regular expression for matching links to follow
- `destination_dir`: Path - Directory where videos will be downloaded
- `session_id`: str - Unique identifier for this crawl session
- `created_at`: datetime - When the crawl session started
- `completed_at`: datetime|None - When the crawl session finished
- `status`: CrawlStatus - Current status of the crawl session
- `total_pages`: int - Number of pages discovered and crawled
- `total_videos`: int - Number of videos discovered
- `downloaded_videos`: int - Number of videos successfully downloaded
- `failed_downloads`: int - Number of videos that failed to download

**State Transitions**:
```
INITIALIZING → CRAWLING → DOWNLOADING → COMPLETED
             ↓           ↓             ↓
            FAILED     FAILED        FAILED
```

**Validation Rules**:
- `start_url` must be a valid HTTP/HTTPS URL
- `link_pattern` must be a valid regular expression
- `destination_dir` must be a writable directory path
- `session_id` must be unique across concurrent sessions

### Page
Represents a web page that has been crawled during the session.

**Fields**:
- `url`: str - The URL of the page
- `parent_url`: str|None - URL of the page that linked to this page
- `discovered_at`: datetime - When this page was first discovered
- `crawled_at`: datetime|None - When this page was successfully crawled
- `status`: PageStatus - Current status of page processing
- `status_code`: int|None - HTTP status code received
- `error_message`: str|None - Error message if crawling failed
- `links_found`: list[str] - URLs discovered on this page
- `videos_found`: list[str] - Video URLs discovered on this page
- `content_type`: str|None - Content-Type header from response

**Validation Rules**:
- `url` must be a valid HTTP/HTTPS URL
- `parent_url` must be a valid URL if provided
- `status_code` must be a valid HTTP status code
- `links_found` and `videos_found` must contain valid URLs

### VideoResource
Represents a downloadable video file discovered during crawling.

**Fields**:
- `source_url`: str - Original URL where the video was found
- `page_url`: str - URL of the page containing the video
- `filename`: str - Generated filename for local storage
- `file_path`: Path - Full path where the video will be/is stored
- `file_size`: int|None - Size of the video file in bytes
- `format`: str|None - Video format/extension (mp4, avi, mov, webm)
- `discovered_at`: datetime - When the video was first discovered
- `download_started_at`: datetime|None - When download began
- `download_completed_at`: datetime|None - When download finished
- `status`: DownloadStatus - Current download status
- `error_message`: str|None - Error message if download failed
- `retry_count`: int - Number of download retry attempts
- `metadata`: dict - Additional metadata from yt-dlp

**Validation Rules**:
- `source_url` must be a valid HTTP/HTTPS URL
- `filename` must be a valid filename (no path separators)
- `file_size` must be positive if provided
- `retry_count` must be non-negative
- `format` must be a supported video format if provided

### ManifestEntry
Represents a record in the final download manifest.

**Fields**:
- `original_url`: str - Source URL of the video
- `local_path`: str - Relative path to downloaded file
- `filename`: str - Name of the downloaded file
- `file_size`: int - Size of downloaded file in bytes
- `download_timestamp`: datetime - When the download completed
- `page_source`: str - URL of page where video was found
- `format`: str - Video file format
- `success`: bool - Whether download was successful
- `error_reason`: str|None - Reason for failure if unsuccessful
- `duration`: float|None - Video duration in seconds (if available)
- `title`: str|None - Video title (if extracted)

**Validation Rules**:
- `original_url` must be a valid URL
- `local_path` must be a valid relative file path
- `file_size` must be positive for successful downloads
- `format` must be a supported video format
- `error_reason` required when `success` is False

## Enumerations

### CrawlStatus
- `INITIALIZING`: Session setup in progress
- `CRAWLING`: Discovering and processing pages
- `DOWNLOADING`: Downloading discovered videos
- `COMPLETED`: All operations finished successfully
- `FAILED`: Session terminated due to error
- `CANCELLED`: Session cancelled by user

### PageStatus
- `DISCOVERED`: Page URL found but not yet processed
- `CRAWLING`: Page currently being processed
- `COMPLETED`: Page successfully crawled
- `FAILED`: Page crawling failed
- `SKIPPED`: Page skipped (doesn't match pattern, robots.txt, etc.)

### DownloadStatus
- `PENDING`: Video discovered but download not started
- `DOWNLOADING`: Download in progress
- `COMPLETED`: Download finished successfully
- `FAILED`: Download failed (retries exhausted)
- `SKIPPED`: Download skipped (duplicate, format not supported, etc.)

## Relationships

### Session → Pages (1:N)
- Each `CrawlSession` discovers and processes multiple `Page` entities
- Pages maintain reference to their parent page for link tracking
- Session aggregates statistics from all associated pages

### Session → Videos (1:N)
- Each `CrawlSession` discovers and downloads multiple `VideoResource` entities
- Session tracks total counts and success/failure statistics
- Videos are associated with the session that discovered them

### Page → Videos (1:N)
- Each `Page` may contain multiple `VideoResource` entities
- Videos maintain reference to the page where they were discovered
- Page statistics include count of videos found

### Video → Manifest (1:1)
- Each `VideoResource` generates one `ManifestEntry` in the final output
- Manifest entry captures final state and metadata of the video
- Failed downloads still generate manifest entries with error details

## Data Flow

```
1. User Input → CrawlSession (initialized)
2. Start URL → Page (discovered)
3. Page Crawling → Links + Videos (discovered)
4. Links → New Pages (if matching regex)
5. Videos → VideoResources (queued for download)
6. Download Process → VideoResources (updated status)
7. Completion → ManifestEntries (generated)
8. Output → Manifest File + Downloaded Videos
```

## Storage Patterns

### In-Memory State
- Active `CrawlSession` with current statistics
- Queue of `Page` entities pending crawling
- Queue of `VideoResource` entities pending download
- Progress tracking for concurrent operations

### File System
- Downloaded video files in destination directory
- Manifest file (JSON format) containing all `ManifestEntry` records
- Log files for debugging and audit trail
- Temporary files during download (cleaned up on completion)

### No Persistent Storage
- No database or permanent state storage required
- All state exists only during single execution
- Restart requires beginning from initial URL
- Session state is not recoverable after interruption

## Serialization

### Manifest Output Format (JSON)
```json
{
  "session": {
    "session_id": "uuid-string",
    "start_url": "https://example.com",
    "link_pattern": ".*\\.html$",
    "created_at": "2025-01-15T10:30:00Z",
    "completed_at": "2025-01-15T11:45:00Z",
    "total_pages": 25,
    "total_videos": 12,
    "downloaded_videos": 10,
    "failed_downloads": 2
  },
  "videos": [
    {
      "original_url": "https://example.com/video1.mp4",
      "local_path": "videos/video1.mp4",
      "filename": "video1.mp4",
      "file_size": 15728640,
      "download_timestamp": "2025-01-15T11:30:00Z",
      "page_source": "https://example.com/page1.html",
      "format": "mp4",
      "success": true,
      "duration": 120.5,
      "title": "Sample Video"
    }
  ]
}
```

This manifest format provides complete traceability and supports both programmatic processing and human readability.
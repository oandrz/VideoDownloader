"""Entity models for video downloader.

Contains core data models: CrawlSession, Page, VideoResource, ManifestEntry.
Implements validation, state transitions, and serialization logic.
"""

import re
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Optional, Union
from enum import Enum
from dataclasses import dataclass, field


class PageStatus(Enum):
    """Status enumeration for Page entity."""
    DISCOVERED = "discovered"
    CRAWLING = "crawling"
    COMPLETED = "completed"
    ERROR = "error"


class DownloadStatus(Enum):
    """Status enumeration for VideoResource download."""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class CrawlSession:
    """
    Represents a crawl session with configuration and state tracking.

    Manages session lifecycle, URL validation, and parameter defaults.
    """

    session_id: str
    start_url: str
    link_pattern: str
    destination_dir: Path

    # Optional fields with defaults
    concurrency: int = 4
    delay: float = 1.0
    timeout: int = 30
    retries: int = 3
    format: str = "json"
    verbose: bool = False
    quiet: bool = False
    dry_run: bool = False

    # Metadata
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization validation and setup."""
        if self.created_at is None:
            self.created_at = datetime.now(timezone.utc)

        self.updated_at = datetime.now(timezone.utc)

        # Validate URL format
        if not self._is_valid_url(self.start_url):
            raise ValueError(f"Invalid URL: {self.start_url}")

        # Validate regex pattern
        try:
            re.compile(self.link_pattern)
        except re.error as e:
            raise ValueError(f"Invalid regex pattern '{self.link_pattern}': {e}")

        # Validate numeric parameters
        if self.concurrency < 1:
            raise ValueError("Concurrency must be at least 1")
        if self.delay < 0:
            raise ValueError("Delay cannot be negative")
        if self.timeout <= 0:
            raise ValueError("Timeout must be positive")
        if self.retries < 0:
            raise ValueError("Retries cannot be negative")

        # Validate format
        if self.format not in ["json", "csv"]:
            raise ValueError(f"Unsupported format: {self.format}")

        # Validate conflicting flags
        if self.verbose and self.quiet:
            raise ValueError("Cannot specify both --verbose and --quiet")

        # Ensure destination directory is Path object
        if isinstance(self.destination_dir, str):
            self.destination_dir = Path(self.destination_dir)

    def _is_valid_url(self, url: str) -> bool:
        """Validate URL format and scheme."""
        if not url:
            return False

        # Basic URL validation
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)

        return url_pattern.match(url) is not None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "session_id": self.session_id,
            "start_url": self.start_url,
            "link_pattern": self.link_pattern,
            "destination_dir": str(self.destination_dir),
            "concurrency": self.concurrency,
            "delay": self.delay,
            "timeout": self.timeout,
            "retries": self.retries,
            "format": self.format,
            "verbose": self.verbose,
            "quiet": self.quiet,
            "dry_run": self.dry_run,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CrawlSession":
        """Create instance from dictionary."""
        # Parse datetime fields
        if data.get("created_at"):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at"):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])

        # Convert destination_dir to Path
        if "destination_dir" in data:
            data["destination_dir"] = Path(data["destination_dir"])

        return cls(**data)


@dataclass
class Page:
    """
    Represents a web page discovered during crawling.

    Tracks page status, depth, video links, and error information.
    """

    url: str
    depth: int
    discovered_at: Optional[datetime] = None

    # Status tracking
    status: PageStatus = PageStatus.DISCOVERED
    video_links: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    crawled_at: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization setup."""
        if self.discovered_at is None:
            self.discovered_at = datetime.now(timezone.utc)

        # Validate URL
        if not self.url:
            raise ValueError("URL cannot be empty")

        # Validate depth
        if self.depth < 0:
            raise ValueError("Depth cannot be negative")

    def add_video_link(self, video_url: str) -> None:
        """Add a video link if not already present."""
        if video_url and video_url not in self.video_links:
            self.video_links.append(video_url)

    def set_status(self, status: PageStatus, error_message: Optional[str] = None) -> None:
        """Update page status and optional error message."""
        self.status = status
        if error_message:
            self.error_message = error_message
        if status in [PageStatus.COMPLETED, PageStatus.ERROR]:
            self.crawled_at = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "url": self.url,
            "depth": self.depth,
            "status": self.status.value,
            "video_links": self.video_links,
            "error_message": self.error_message,
            "discovered_at": self.discovered_at.isoformat() if self.discovered_at else None,
            "crawled_at": self.crawled_at.isoformat() if self.crawled_at else None,
        }


@dataclass
class VideoResource:
    """
    Represents a video resource discovered on a page.

    Tracks download status, metadata, and file information.
    """

    original_url: str
    source_page: str

    # Download tracking
    status: DownloadStatus = DownloadStatus.PENDING
    local_path: Optional[Path] = None
    progress: float = 0.0
    retry_count: int = 0

    # Metadata
    title: Optional[str] = None
    duration: Optional[int] = None  # seconds
    file_size: Optional[int] = None  # bytes
    format: Optional[str] = None

    # Timestamps
    discovered_at: Optional[datetime] = None
    download_started_at: Optional[datetime] = None
    download_completed_at: Optional[datetime] = None

    # Error tracking
    error_message: Optional[str] = None
    skip_reason: Optional[str] = None

    def __post_init__(self):
        """Post-initialization setup."""
        if self.discovered_at is None:
            self.discovered_at = datetime.now(timezone.utc)

        # Validate URLs
        if not self.original_url:
            raise ValueError("Original URL cannot be empty")
        if not self.source_page:
            raise ValueError("Source page cannot be empty")

        # Validate progress
        if not (0.0 <= self.progress <= 1.0):
            raise ValueError("Progress must be between 0.0 and 1.0")

    def generate_filename(self, counter: Optional[int] = None) -> str:
        """
        Generate safe filename from URL.

        Args:
            counter: Optional counter for duplicate resolution

        Returns:
            Safe filename string
        """
        # Determine file extension based on format if available
        if self.format and self.format != 'unknown':
            extension = self.format
        else:
            extension = 'mp4'  # Default to mp4

        # Prefer title if available, otherwise extract from URL
        if self.title:
            # Create filename from title
            safe_title = re.sub(r'[^\w\s-]', '', self.title).strip()
            safe_title = re.sub(r'[-\s]+', '-', safe_title)
            filename = f"{safe_title}.{extension}"
        else:
            # Extract filename from URL
            from urllib.parse import urlparse, unquote

            parsed = urlparse(self.original_url)
            filename = Path(unquote(parsed.path)).name

            if not filename or filename == "/":
                # Generate from URL hash
                url_hash = hashlib.sha256(self.original_url.encode()).hexdigest()[:8]
                filename = f"video_{url_hash}.{extension}"
            else:
                # Ensure the filename has the correct extension
                filename_path = Path(filename)
                if not filename_path.suffix or filename_path.suffix[1:] != extension:
                    filename = f"{filename_path.stem}.{extension}"

        # Ensure safe filename
        filename = re.sub(r'[^\w\s.-]', '', filename)
        filename = re.sub(r'[-\s]+', '-', filename)

        # Add counter suffix if provided
        if counter is not None and counter > 0:
            name_part, ext = filename.rsplit('.', 1) if '.' in filename else (filename, extension)
            filename = f"{name_part}_{counter}.{ext}"

        return filename

    def is_duplicate_of(self, other: "VideoResource") -> bool:
        """Check if this resource is a duplicate of another."""
        return self.original_url == other.original_url

    def resolve_filename_conflict(self, existing_files: List[str]) -> str:
        """Resolve filename conflicts by adding counter."""
        base_filename = self.generate_filename()

        if base_filename not in existing_files:
            return base_filename

        # Try with counter
        extension = self.format if self.format and self.format != 'unknown' else 'mp4'
        name_part, ext = base_filename.rsplit('.', 1) if '.' in base_filename else (base_filename, extension)

        counter = 1
        while counter < 1000:  # Reasonable limit
            candidate = f"{name_part}_{counter}.{ext}"
            if candidate not in existing_files:
                return candidate
            counter += 1

        # Fallback with UUID
        uuid_suffix = str(uuid.uuid4())[:8]
        return f"{name_part}_{uuid_suffix}.{ext}"

    def start_download(self) -> None:
        """Mark download as started."""
        self.status = DownloadStatus.DOWNLOADING
        self.download_started_at = datetime.now(timezone.utc)

    def complete_download(self, local_path: Path, file_size: Optional[int] = None) -> None:
        """Mark download as completed."""
        self.status = DownloadStatus.COMPLETED
        self.local_path = local_path
        self.progress = 1.0
        self.download_completed_at = datetime.now(timezone.utc)

        if file_size:
            self.file_size = file_size

    def fail_download(self, error_message: str) -> None:
        """Mark download as failed."""
        self.status = DownloadStatus.FAILED
        self.error_message = error_message
        self.retry_count += 1

    def skip_download(self, reason: str) -> None:
        """Mark download as skipped."""
        self.status = DownloadStatus.SKIPPED
        self.skip_reason = reason

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "original_url": self.original_url,
            "source_page": self.source_page,
            "status": self.status.value,
            "local_path": str(self.local_path) if self.local_path else None,
            "progress": self.progress,
            "retry_count": self.retry_count,
            "title": self.title,
            "duration": self.duration,
            "file_size": self.file_size,
            "format": self.format,
            "discovered_at": self.discovered_at.isoformat() if self.discovered_at else None,
            "download_started_at": self.download_started_at.isoformat() if self.download_started_at else None,
            "download_completed_at": self.download_completed_at.isoformat() if self.download_completed_at else None,
            "error_message": self.error_message,
            "skip_reason": self.skip_reason,
        }


@dataclass
class ManifestEntry:
    """
    Represents an entry in the download manifest.

    Contains final information about downloaded videos for manifest generation.
    """

    original_url: str
    local_path: Path
    source_page: str
    title: Optional[str] = None
    duration: Optional[int] = None
    file_size: Optional[int] = None
    format: Optional[str] = None
    download_timestamp: Optional[datetime] = None

    def __post_init__(self):
        """Post-initialization validation."""
        # Validate URLs
        if not self.original_url:
            raise ValueError("Original URL cannot be empty")
        if not self.source_page:
            raise ValueError("Source page cannot be empty")

        # Validate local path
        if not self.local_path:
            raise ValueError("Local path cannot be empty")

        # Ensure local_path is Path object
        if isinstance(self.local_path, str):
            self.local_path = Path(self.local_path)

        # Set timestamp if not provided
        if self.download_timestamp is None:
            self.download_timestamp = datetime.now(timezone.utc)

    @classmethod
    def from_video_resource(cls, video: VideoResource) -> "ManifestEntry":
        """Create ManifestEntry from completed VideoResource."""
        if video.status != DownloadStatus.COMPLETED:
            raise ValueError("VideoResource must be completed to create ManifestEntry")

        if not video.local_path:
            raise ValueError("VideoResource must have local_path to create ManifestEntry")

        return cls(
            original_url=video.original_url,
            local_path=video.local_path,
            source_page=video.source_page,
            title=video.title,
            duration=video.duration,
            file_size=video.file_size,
            format=video.format,
            download_timestamp=video.download_completed_at
        )

    def to_json(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "original_url": self.original_url,
            "local_path": str(self.local_path),
            "source_page": self.source_page,
            "title": self.title,
            "duration": self.duration,
            "file_size": self.file_size,
            "format": self.format,
            "download_timestamp": self.download_timestamp.isoformat() if self.download_timestamp else None,
        }

    def to_csv_row(self) -> List[str]:
        """Convert to CSV row format."""
        return [
            self.original_url,
            str(self.local_path),
            self.source_page,
            self.title or "",
            str(self.duration) if self.duration else "",
            str(self.file_size) if self.file_size else "",
            self.format or "",
            self.download_timestamp.isoformat() if self.download_timestamp else "",
        ]

    @classmethod
    def csv_header(cls) -> List[str]:
        """Get CSV header row."""
        return [
            "original_url",
            "local_path",
            "source_page",
            "title",
            "duration",
            "file_size",
            "format",
            "download_timestamp"
        ]


class Manifest:
    """
    Collection of ManifestEntry objects with export capabilities.

    Manages manifest generation in different formats.
    """

    def __init__(self):
        self.entries: List[ManifestEntry] = []

    def add_entry(self, entry: ManifestEntry) -> None:
        """Add entry to manifest."""
        self.entries.append(entry)

    def to_json(self) -> Dict[str, Any]:
        """Export manifest to JSON format."""
        return {
            "entries": [entry.to_json() for entry in self.entries],
            "count": len(self.entries),
            "generated_at": datetime.now(timezone.utc).isoformat()
        }

    def to_csv(self) -> str:
        """Export manifest to CSV format."""
        import csv
        import io

        output = io.StringIO()
        writer = csv.writer(output)

        # Write header
        if self.entries:
            writer.writerow(ManifestEntry.csv_header())

            # Write entries
            for entry in self.entries:
                writer.writerow(entry.to_csv_row())

        return output.getvalue()
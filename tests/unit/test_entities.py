"""Unit tests for entity models.

Tests the actual implementations of CrawlSession, Page, VideoResource, and ManifestEntry.
Validates functionality, validation rules, and business logic.
"""

import pytest
from datetime import datetime, timezone
from pathlib import Path
import tempfile

from video_downloader.entities import (
    CrawlSession, Page, VideoResource, ManifestEntry, Manifest,
    PageStatus, DownloadStatus
)


class TestCrawlSession:
    """Test CrawlSession entity implementation."""

    def test_crawl_session_creation_with_valid_data(self):
        """Test successful CrawlSession creation."""
        session = CrawlSession(
            session_id="test-session-123",
            start_url="https://example.com",
            link_pattern=".*\\.html$",
            destination_dir=Path("./downloads")
        )

        assert session.session_id == "test-session-123"
        assert session.start_url == "https://example.com"
        assert session.link_pattern == ".*\\.html$"
        assert session.destination_dir == Path("./downloads")
        assert session.concurrency == 4  # Default
        assert session.delay == 1.0      # Default
        assert session.timeout == 30     # Default
        assert session.retries == 3      # Default
        assert session.created_at is not None

    def test_crawl_session_optional_fields_override(self):
        """Test CrawlSession with overridden optional fields."""
        session = CrawlSession(
            session_id="test-session-123",
            start_url="https://example.com",
            link_pattern=".*",
            destination_dir=Path("./downloads"),
            concurrency=8,
            delay=2.5,
            timeout=60,
            retries=5,
            format="csv",
            verbose=True
        )

        assert session.concurrency == 8
        assert session.delay == 2.5
        assert session.timeout == 60
        assert session.retries == 5
        assert session.format == "csv"
        assert session.verbose is True

    def test_crawl_session_url_validation(self):
        """Test URL validation in CrawlSession."""
        # Valid URLs
        valid_urls = [
            "http://example.com",
            "https://example.com",
            "https://example.com/path",
            "https://example.com:8080/path?query=value",
            "http://localhost:3000"
        ]

        for url in valid_urls:
            session = CrawlSession(
                session_id="test",
                start_url=url,
                link_pattern=".*",
                destination_dir=Path("./downloads")
            )
            assert session.start_url == url

        # Invalid URLs
        invalid_urls = [
            "not-a-url",
            "file:///etc/passwd",
            "ftp://example.com",
            "javascript:alert(1)",
            "",
            "http://"
        ]

        for url in invalid_urls:
            with pytest.raises(ValueError, match="Invalid URL"):
                CrawlSession(
                    session_id="test",
                    start_url=url,
                    link_pattern=".*",
                    destination_dir=Path("./downloads")
                )

    def test_crawl_session_regex_validation(self):
        """Test regex pattern validation."""
        # Valid patterns
        valid_patterns = [
            ".*",
            ".*\\.html$",
            "(gallery|photo)",
            "page[0-9]+",
            "https://example\\.com/.*"
        ]

        for pattern in valid_patterns:
            session = CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=pattern,
                destination_dir=Path("./downloads")
            )
            assert session.link_pattern == pattern

        # Invalid patterns
        invalid_patterns = [
            "[",  # Unclosed bracket
            "(?P<invalid>",  # Unclosed group
            "*",  # Invalid quantifier
            "+"   # Invalid quantifier
        ]

        for pattern in invalid_patterns:
            with pytest.raises(ValueError, match="Invalid regex pattern"):
                CrawlSession(
                    session_id="test",
                    start_url="https://example.com",
                    link_pattern=pattern,
                    destination_dir=Path("./downloads")
                )

    def test_crawl_session_parameter_validation(self):
        """Test parameter validation rules."""
        # Test invalid concurrency
        with pytest.raises(ValueError, match="Concurrency must be at least 1"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                concurrency=0
            )

        # Test negative delay
        with pytest.raises(ValueError, match="Delay cannot be negative"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                delay=-1.0
            )

        # Test invalid timeout
        with pytest.raises(ValueError, match="Timeout must be positive"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                timeout=0
            )

        # Test negative retries
        with pytest.raises(ValueError, match="Retries cannot be negative"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                retries=-1
            )

        # Test invalid format
        with pytest.raises(ValueError, match="Unsupported format"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                format="xml"
            )

        # Test conflicting flags
        with pytest.raises(ValueError, match="Cannot specify both --verbose and --quiet"):
            CrawlSession(
                session_id="test",
                start_url="https://example.com",
                link_pattern=".*",
                destination_dir=Path("./downloads"),
                verbose=True,
                quiet=True
            )

    def test_crawl_session_serialization(self):
        """Test CrawlSession serialization and deserialization."""
        session = CrawlSession(
            session_id="test-session-123",
            start_url="https://example.com",
            link_pattern=".*\\.html$",
            destination_dir=Path("./downloads")
        )

        # Test to_dict
        data = session.to_dict()
        assert "session_id" in data
        assert "start_url" in data
        assert "link_pattern" in data
        assert data["session_id"] == "test-session-123"

        # Test from_dict
        restored_session = CrawlSession.from_dict(data)
        assert restored_session.session_id == session.session_id
        assert restored_session.start_url == session.start_url
        assert restored_session.destination_dir == session.destination_dir


class TestPage:
    """Test Page entity implementation."""

    def test_page_creation(self):
        """Test Page entity creation."""
        page = Page(
            url="https://example.com/page1.html",
            depth=1
        )

        assert page.url == "https://example.com/page1.html"
        assert page.depth == 1
        assert page.status == PageStatus.DISCOVERED
        assert page.discovered_at is not None
        assert len(page.video_links) == 0

    def test_page_validation(self):
        """Test Page validation rules."""
        # Empty URL
        with pytest.raises(ValueError, match="URL cannot be empty"):
            Page(url="", depth=1)

        # Negative depth
        with pytest.raises(ValueError, match="Depth cannot be negative"):
            Page(url="https://example.com", depth=-1)

    def test_page_status_transitions(self):
        """Test Page status transitions."""
        page = Page(url="https://example.com", depth=1)
        assert page.status == PageStatus.DISCOVERED

        page.set_status(PageStatus.CRAWLING)
        assert page.status == PageStatus.CRAWLING

        page.set_status(PageStatus.COMPLETED)
        assert page.status == PageStatus.COMPLETED
        assert page.crawled_at is not None

        page.set_status(PageStatus.ERROR, "Connection failed")
        assert page.status == PageStatus.ERROR
        assert page.error_message == "Connection failed"

    def test_page_video_links_management(self):
        """Test Page video links collection."""
        page = Page(url="https://example.com", depth=1)
        assert len(page.video_links) == 0

        # Add video links
        page.add_video_link("https://example.com/video1.mp4")
        page.add_video_link("https://example.com/video2.mp4")
        assert len(page.video_links) == 2

        # Try to add duplicate
        page.add_video_link("https://example.com/video1.mp4")
        assert len(page.video_links) == 2  # Should not add duplicate

    def test_page_serialization(self):
        """Test Page serialization."""
        page = Page(url="https://example.com", depth=1)
        page.add_video_link("https://example.com/video.mp4")
        page.set_status(PageStatus.COMPLETED)

        data = page.to_dict()
        assert data["url"] == "https://example.com"
        assert data["depth"] == 1
        assert data["status"] == "completed"
        assert len(data["video_links"]) == 1


class TestVideoResource:
    """Test VideoResource entity implementation."""

    def test_video_resource_creation(self):
        """Test VideoResource creation."""
        video = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page1.html"
        )

        assert video.original_url == "https://example.com/video.mp4"
        assert video.source_page == "https://example.com/page1.html"
        assert video.status == DownloadStatus.PENDING
        assert video.progress == 0.0
        assert video.discovered_at is not None

    def test_video_resource_validation(self):
        """Test VideoResource validation."""
        # Empty original URL
        with pytest.raises(ValueError, match="Original URL cannot be empty"):
            VideoResource(original_url="", source_page="https://example.com")

        # Empty source page
        with pytest.raises(ValueError, match="Source page cannot be empty"):
            VideoResource(original_url="https://example.com/video.mp4", source_page="")

        # Invalid progress
        with pytest.raises(ValueError, match="Progress must be between 0.0 and 1.0"):
            VideoResource(
                original_url="https://example.com/video.mp4",
                source_page="https://example.com",
                progress=1.5
            )

    def test_video_resource_filename_generation(self):
        """Test filename generation."""
        video = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page1.html"
        )

        filename = video.generate_filename()
        assert filename.endswith(".mp4")
        assert "/" not in filename  # Safe filename

        # Test with title
        video.title = "My Great Video!"
        filename_with_title = video.generate_filename()
        assert "My-Great-Video" in filename_with_title

        # Test with counter
        filename_with_counter = video.generate_filename(counter=2)
        assert "_2" in filename_with_counter

    def test_video_resource_duplicate_detection(self):
        """Test duplicate detection."""
        video1 = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page1.html"
        )
        video2 = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page2.html"  # Different source
        )
        video3 = VideoResource(
            original_url="https://different.com/video.mp4",
            source_page="https://example.com/page1.html"
        )

        assert video1.is_duplicate_of(video2)  # Same URL
        assert not video1.is_duplicate_of(video3)  # Different URL

    def test_video_resource_status_management(self):
        """Test download status management."""
        with tempfile.TemporaryDirectory() as tmpdir:
            video = VideoResource(
                original_url="https://example.com/video.mp4",
                source_page="https://example.com/page1.html"
            )

            # Start download
            video.start_download()
            assert video.status == DownloadStatus.DOWNLOADING
            assert video.download_started_at is not None

            # Complete download
            local_path = Path(tmpdir) / "video.mp4"
            local_path.write_text("test content")

            video.complete_download(local_path, file_size=12)
            assert video.status == DownloadStatus.COMPLETED
            assert video.local_path == local_path
            assert video.progress == 1.0
            assert video.file_size == 12
            assert video.download_completed_at is not None

        # Test failure
        video2 = VideoResource(
            original_url="https://example.com/video2.mp4",
            source_page="https://example.com/page1.html"
        )
        video2.fail_download("Network error")
        assert video2.status == DownloadStatus.FAILED
        assert video2.error_message == "Network error"
        assert video2.retry_count == 1

        # Test skip
        video3 = VideoResource(
            original_url="https://example.com/video3.mp4",
            source_page="https://example.com/page1.html"
        )
        video3.skip_download("Already exists")
        assert video3.status == DownloadStatus.SKIPPED
        assert video3.skip_reason == "Already exists"

    def test_video_resource_filename_conflict_resolution(self):
        """Test filename conflict resolution."""
        video = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page1.html"
        )

        existing_files = ["video.mp4", "video_1.mp4", "video_2.mp4"]
        resolved = video.resolve_filename_conflict(existing_files)

        assert resolved not in existing_files
        assert "video_3.mp4" == resolved


class TestManifestEntry:
    """Test ManifestEntry entity implementation."""

    def test_manifest_entry_creation(self):
        """Test ManifestEntry creation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            local_path = Path(tmpdir) / "video.mp4"

            entry = ManifestEntry(
                original_url="https://example.com/video.mp4",
                local_path=local_path,
                source_page="https://example.com/page1.html",
                title="Sample Video"
            )

            assert entry.original_url == "https://example.com/video.mp4"
            assert entry.local_path == local_path
            assert entry.source_page == "https://example.com/page1.html"
            assert entry.title == "Sample Video"
            assert entry.download_timestamp is not None

    def test_manifest_entry_validation(self):
        """Test ManifestEntry validation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            local_path = Path(tmpdir) / "video.mp4"

            # Empty URL
            with pytest.raises(ValueError, match="Original URL cannot be empty"):
                ManifestEntry(
                    original_url="",
                    local_path=local_path,
                    source_page="https://example.com"
                )

            # Empty source page
            with pytest.raises(ValueError, match="Source page cannot be empty"):
                ManifestEntry(
                    original_url="https://example.com/video.mp4",
                    local_path=local_path,
                    source_page=""
                )

            # Empty local path
            with pytest.raises(ValueError, match="Local path cannot be empty"):
                ManifestEntry(
                    original_url="https://example.com/video.mp4",
                    local_path=None,
                    source_page="https://example.com"
                )

    def test_manifest_entry_from_video_resource(self):
        """Test ManifestEntry creation from VideoResource."""
        with tempfile.TemporaryDirectory() as tmpdir:
            video = VideoResource(
                original_url="https://example.com/video.mp4",
                source_page="https://example.com/page1.html",
                title="Test Video"
            )

            local_path = Path(tmpdir) / "video.mp4"
            video.complete_download(local_path, file_size=1024)

            entry = ManifestEntry.from_video_resource(video)

            assert entry.original_url == video.original_url
            assert entry.local_path == video.local_path
            assert entry.source_page == video.source_page
            assert entry.title == video.title
            assert entry.file_size == video.file_size

        # Test with incomplete video
        incomplete_video = VideoResource(
            original_url="https://example.com/video.mp4",
            source_page="https://example.com/page1.html"
        )

        with pytest.raises(ValueError, match="VideoResource must be completed"):
            ManifestEntry.from_video_resource(incomplete_video)

    def test_manifest_entry_serialization(self):
        """Test ManifestEntry serialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            local_path = Path(tmpdir) / "video.mp4"

            entry = ManifestEntry(
                original_url="https://example.com/video.mp4",
                local_path=local_path,
                source_page="https://example.com/page1.html",
                title="Sample Video",
                duration=120,
                file_size=50 * 1024 * 1024
            )

            # JSON format
            json_data = entry.to_json()
            assert "original_url" in json_data
            assert json_data["title"] == "Sample Video"
            assert json_data["duration"] == 120

            # CSV format
            csv_row = entry.to_csv_row()
            assert len(csv_row) == 8  # Should have 8 fields
            assert csv_row[0] == "https://example.com/video.mp4"
            assert csv_row[3] == "Sample Video"

            # CSV header
            header = ManifestEntry.csv_header()
            assert "original_url" in header
            assert len(header) == 8


class TestManifest:
    """Test Manifest collection implementation."""

    def test_manifest_operations(self):
        """Test manifest collection operations."""
        manifest = Manifest()
        assert len(manifest.entries) == 0

        with tempfile.TemporaryDirectory() as tmpdir:
            # Add entries
            entry1 = ManifestEntry(
                original_url="https://example.com/video1.mp4",
                local_path=Path(tmpdir) / "video1.mp4",
                source_page="https://example.com/page1.html",
                title="Video 1"
            )

            entry2 = ManifestEntry(
                original_url="https://example.com/video2.mp4",
                local_path=Path(tmpdir) / "video2.mp4",
                source_page="https://example.com/page2.html",
                title="Video 2"
            )

            manifest.add_entry(entry1)
            manifest.add_entry(entry2)
            assert len(manifest.entries) == 2

            # JSON export
            json_manifest = manifest.to_json()
            assert "entries" in json_manifest
            assert json_manifest["count"] == 2
            assert len(json_manifest["entries"]) == 2

            # CSV export
            csv_manifest = manifest.to_csv()
            lines = csv_manifest.strip().split('\n')
            assert len(lines) == 3  # Header + 2 entries
            assert "original_url" in lines[0]  # Header
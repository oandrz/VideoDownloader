"""Manifest generator for video download results.

Generates manifest files in JSON and CSV formats containing information about
all discovered and downloaded videos.
"""

import json
import csv
import logging
import aiofiles
from typing import List, Dict, Any, Optional
from pathlib import Path
from datetime import datetime, timezone

from .entities import CrawlSession, VideoResource, ManifestEntry, Manifest, DownloadStatus


class ManifestGenerator:
    """
    Generator for creating manifest files from download results.

    Supports JSON and CSV output formats with session metadata and video details.
    """

    def __init__(self, session: CrawlSession):
        """
        Initialize manifest generator.

        Args:
            session: CrawlSession containing configuration and metadata
        """
        self.session = session
        self.logger = logging.getLogger(__name__)

    async def generate_manifest(self, video_resources: List[VideoResource]) -> Path:
        """
        Generate manifest file from video resources.

        Args:
            video_resources: List of VideoResource objects to include in manifest

        Returns:
            Path to generated manifest file
        """
        # Create manifest entries from video resources
        manifest_entries = []
        for video in video_resources:
            if video.status == DownloadStatus.COMPLETED and video.local_path:
                entry = ManifestEntry.from_video_resource(video)
                manifest_entries.append(entry)
            elif video.status in [DownloadStatus.FAILED, DownloadStatus.SKIPPED]:
                # Include failed/skipped videos with error information
                entry = ManifestEntry(
                    original_url=video.original_url,
                    local_path=video.local_path or Path(""),  # Empty path for failed downloads
                    source_page=video.source_page,
                    title=video.title,
                    duration=video.duration,
                    file_size=video.file_size,
                    format=video.format,
                    download_timestamp=video.download_completed_at
                )
                # Add error information as custom fields (we'll include this in JSON)
                entry.error_message = video.error_message or video.skip_reason
                entry.success = False
                manifest_entries.append(entry)

        # Generate manifest based on format
        if self.session.format.lower() == 'csv':
            return await self._generate_csv_manifest(manifest_entries)
        else:  # Default to JSON
            return await self._generate_json_manifest(manifest_entries)

    async def _generate_json_manifest(self, entries: List[ManifestEntry]) -> Path:
        """
        Generate JSON format manifest.

        Args:
            entries: List of ManifestEntry objects

        Returns:
            Path to generated JSON manifest file
        """
        manifest_path = self.session.destination_dir / "manifest.json"

        # Create manifest data structure
        manifest_data = {
            "session": self._get_session_metadata(),
            "videos": [],
            "summary": self._get_summary_statistics(entries)
        }

        # Add video entries
        for entry in entries:
            video_data = entry.to_json()

            # Add error information for failed downloads
            if hasattr(entry, 'error_message') and entry.error_message:
                video_data['error_message'] = entry.error_message
                video_data['success'] = getattr(entry, 'success', True)

            manifest_data["videos"].append(video_data)

        # Write manifest file
        try:
            async with aiofiles.open(manifest_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(manifest_data, indent=2, ensure_ascii=False))

            self.logger.info(f"Generated JSON manifest: {manifest_path}")
            return manifest_path

        except Exception as e:
            self.logger.error(f"Error generating JSON manifest: {e}")
            raise ManifestGeneratorError(f"Failed to generate JSON manifest: {e}")

    async def _generate_csv_manifest(self, entries: List[ManifestEntry]) -> Path:
        """
        Generate CSV format manifest.

        Args:
            entries: List of ManifestEntry objects

        Returns:
            Path to generated CSV manifest file
        """
        manifest_path = self.session.destination_dir / "manifest.csv"

        try:
            # Prepare CSV data
            fieldnames = ManifestEntry.csv_header() + ['success', 'error_message']

            async with aiofiles.open(manifest_path, 'w', newline='', encoding='utf-8') as f:
                # Write header
                header_line = ','.join(fieldnames) + '\n'
                await f.write(header_line)

                # Write entries
                for entry in entries:
                    row = entry.to_csv_row()

                    # Add success/error fields
                    success = 'true' if not hasattr(entry, 'success') or entry.success else 'false'
                    error_message = getattr(entry, 'error_message', '') or ''

                    row.extend([success, error_message])

                    # Escape CSV fields properly
                    escaped_row = []
                    for field in row:
                        field_str = str(field) if field is not None else ''
                        if ',' in field_str or '"' in field_str or '\n' in field_str:
                            field_str = '"' + field_str.replace('"', '""') + '"'
                        escaped_row.append(field_str)

                    line = ','.join(escaped_row) + '\n'
                    await f.write(line)

            self.logger.info(f"Generated CSV manifest: {manifest_path}")
            return manifest_path

        except Exception as e:
            self.logger.error(f"Error generating CSV manifest: {e}")
            raise ManifestGeneratorError(f"Failed to generate CSV manifest: {e}")

    def _get_session_metadata(self) -> Dict[str, Any]:
        """
        Get session metadata for manifest.

        Returns:
            Dictionary with session information
        """
        return {
            "session_id": self.session.session_id,
            "start_url": self.session.start_url,
            "link_pattern": self.session.link_pattern,
            "destination_dir": str(self.session.destination_dir),
            "concurrency": self.session.concurrency,
            "delay": self.session.delay,
            "timeout": self.session.timeout,
            "retries": self.session.retries,
            "created_at": self.session.created_at.isoformat() if self.session.created_at else None,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "dry_run": self.session.dry_run,
            "format": self.session.format
        }

    def _get_summary_statistics(self, entries: List[ManifestEntry]) -> Dict[str, Any]:
        """
        Get summary statistics from manifest entries.

        Args:
            entries: List of ManifestEntry objects

        Returns:
            Dictionary with summary statistics
        """
        total_videos = len(entries)
        successful_downloads = sum(1 for entry in entries if not hasattr(entry, 'success') or entry.success)
        failed_downloads = total_videos - successful_downloads

        total_file_size = sum(
            entry.file_size for entry in entries
            if entry.file_size and (not hasattr(entry, 'success') or entry.success)
        )

        total_duration = sum(
            entry.duration for entry in entries
            if entry.duration and (not hasattr(entry, 'success') or entry.success)
        )

        # Get format distribution
        formats = {}
        for entry in entries:
            if entry.format and (not hasattr(entry, 'success') or entry.success):
                formats[entry.format] = formats.get(entry.format, 0) + 1

        return {
            "total_videos": total_videos,
            "successful_downloads": successful_downloads,
            "failed_downloads": failed_downloads,
            "total_file_size_bytes": int(total_file_size) if total_file_size else 0,
            "total_duration_seconds": int(total_duration) if total_duration else 0,
            "formats": formats
        }

    async def update_manifest(self, additional_entries: List[ManifestEntry]) -> Path:
        """
        Update existing manifest with additional entries.

        Args:
            additional_entries: List of new ManifestEntry objects to add

        Returns:
            Path to updated manifest file
        """
        manifest_path = self.session.destination_dir / f"manifest.{self.session.format}"

        if not manifest_path.exists():
            # No existing manifest, create new one
            video_resources = [self._manifest_entry_to_video_resource(entry) for entry in additional_entries]
            return await self.generate_manifest(video_resources)

        try:
            if self.session.format.lower() == 'csv':
                return await self._update_csv_manifest(additional_entries, manifest_path)
            else:
                return await self._update_json_manifest(additional_entries, manifest_path)

        except Exception as e:
            self.logger.error(f"Error updating manifest: {e}")
            raise ManifestGeneratorError(f"Failed to update manifest: {e}")

    async def _update_json_manifest(self, additional_entries: List[ManifestEntry], manifest_path: Path) -> Path:
        """Update JSON manifest with additional entries."""
        # Read existing manifest
        async with aiofiles.open(manifest_path, 'r', encoding='utf-8') as f:
            content = await f.read()
            manifest_data = json.loads(content)

        # Add new entries
        for entry in additional_entries:
            video_data = entry.to_json()
            if hasattr(entry, 'error_message') and entry.error_message:
                video_data['error_message'] = entry.error_message
                video_data['success'] = getattr(entry, 'success', True)
            manifest_data["videos"].append(video_data)

        # Update summary
        all_entries = []
        for video_data in manifest_data["videos"]:
            # Convert back to ManifestEntry for statistics calculation
            entry = ManifestEntry(
                original_url=video_data["original_url"],
                local_path=Path(video_data["local_path"]),
                source_page=video_data["source_page"],
                title=video_data.get("title"),
                duration=video_data.get("duration"),
                file_size=video_data.get("file_size"),
                format=video_data.get("format"),
                download_timestamp=datetime.fromisoformat(video_data["download_timestamp"]) if video_data.get("download_timestamp") else None
            )
            if 'success' in video_data:
                entry.success = video_data['success']
            if 'error_message' in video_data:
                entry.error_message = video_data['error_message']
            all_entries.append(entry)

        manifest_data["summary"] = self._get_summary_statistics(all_entries)
        manifest_data["session"]["completed_at"] = datetime.now(timezone.utc).isoformat()

        # Write updated manifest
        async with aiofiles.open(manifest_path, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(manifest_data, indent=2, ensure_ascii=False))

        return manifest_path

    async def _update_csv_manifest(self, additional_entries: List[ManifestEntry], manifest_path: Path) -> Path:
        """Update CSV manifest with additional entries."""
        # For CSV, we'll append to the existing file
        try:
            async with aiofiles.open(manifest_path, 'a', encoding='utf-8') as f:
                for entry in additional_entries:
                    row = entry.to_csv_row()

                    # Add success/error fields
                    success = 'true' if not hasattr(entry, 'success') or entry.success else 'false'
                    error_message = getattr(entry, 'error_message', '') or ''
                    row.extend([success, error_message])

                    # Escape CSV fields properly
                    escaped_row = []
                    for field in row:
                        field_str = str(field) if field is not None else ''
                        if ',' in field_str or '"' in field_str or '\n' in field_str:
                            field_str = '"' + field_str.replace('"', '""') + '"'
                        escaped_row.append(field_str)

                    line = ','.join(escaped_row) + '\n'
                    await f.write(line)

            return manifest_path

        except Exception as e:
            self.logger.error(f"Error updating CSV manifest: {e}")
            raise

    def _manifest_entry_to_video_resource(self, entry: ManifestEntry) -> VideoResource:
        """Convert ManifestEntry back to VideoResource for processing."""
        video = VideoResource(
            original_url=entry.original_url,
            source_page=entry.source_page
        )
        video.local_path = entry.local_path
        video.title = entry.title
        video.duration = entry.duration
        video.file_size = entry.file_size
        video.format = entry.format
        video.download_completed_at = entry.download_timestamp

        # Set status based on success
        if hasattr(entry, 'success'):
            if entry.success:
                video.status = DownloadStatus.COMPLETED
            else:
                video.status = DownloadStatus.FAILED
                video.error_message = getattr(entry, 'error_message', '')
        else:
            video.status = DownloadStatus.COMPLETED

        return video

    async def validate_manifest(self, manifest_path: Optional[Path] = None) -> bool:
        """
        Validate manifest file format and content.

        Args:
            manifest_path: Path to manifest file (defaults to session manifest)

        Returns:
            True if manifest is valid, False otherwise
        """
        if manifest_path is None:
            manifest_path = self.session.destination_dir / f"manifest.{self.session.format}"

        if not manifest_path.exists():
            self.logger.error(f"Manifest file does not exist: {manifest_path}")
            return False

        try:
            if self.session.format.lower() == 'csv':
                return await self._validate_csv_manifest(manifest_path)
            else:
                return await self._validate_json_manifest(manifest_path)

        except Exception as e:
            self.logger.error(f"Error validating manifest: {e}")
            return False

    async def _validate_json_manifest(self, manifest_path: Path) -> bool:
        """Validate JSON manifest format."""
        try:
            async with aiofiles.open(manifest_path, 'r', encoding='utf-8') as f:
                content = await f.read()
                manifest_data = json.loads(content)

            # Check required fields
            required_fields = ["session", "videos", "summary"]
            for field in required_fields:
                if field not in manifest_data:
                    self.logger.error(f"Missing required field in JSON manifest: {field}")
                    return False

            # Validate session section
            session = manifest_data["session"]
            session_fields = ["session_id", "start_url", "link_pattern", "created_at"]
            for field in session_fields:
                if field not in session:
                    self.logger.error(f"Missing session field in JSON manifest: {field}")
                    return False

            self.logger.info("JSON manifest validation successful")
            return True

        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in manifest: {e}")
            return False

    async def _validate_csv_manifest(self, manifest_path: Path) -> bool:
        """Validate CSV manifest format."""
        try:
            async with aiofiles.open(manifest_path, 'r', encoding='utf-8') as f:
                content = await f.read()

            lines = content.strip().split('\n')
            if len(lines) < 1:
                self.logger.error("CSV manifest is empty")
                return False

            # Check header
            header = lines[0].split(',')
            expected_fields = ManifestEntry.csv_header()

            for field in expected_fields:
                if field not in header:
                    self.logger.error(f"Missing header field in CSV manifest: {field}")
                    return False

            self.logger.info("CSV manifest validation successful")
            return True

        except Exception as e:
            self.logger.error(f"Error reading CSV manifest: {e}")
            return False


class ManifestGeneratorError(Exception):
    """Base exception for manifest generator errors."""
    pass


class ManifestFormatError(ManifestGeneratorError):
    """Exception for manifest format errors."""
    pass


class ManifestFileError(ManifestGeneratorError):
    """Exception for manifest file I/O errors."""
    pass
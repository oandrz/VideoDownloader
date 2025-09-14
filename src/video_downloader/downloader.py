"""Video downloader module using yt-dlp for video extraction and download.

Implements concurrent video downloading with progress tracking, error handling,
and metadata extraction.
"""

import asyncio
import logging
import aiofiles
import json
from typing import List, Optional, Dict, Any, Callable
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

try:
    import yt_dlp
    YT_DLP_AVAILABLE = True
except ImportError:
    yt_dlp = None
    YT_DLP_AVAILABLE = False
    logging.warning("yt-dlp not available. Video downloads will be simulated.")

try:
    from tqdm.asyncio import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    tqdm = None
    TQDM_AVAILABLE = False
    logging.warning("tqdm not available. Progress bars will be disabled.")

from .entities import CrawlSession, VideoResource, DownloadStatus


class ProgressTracker:
    """Progress tracking utility for downloads."""

    def __init__(self, total_videos: int = 0):
        """
        Initialize progress tracker.

        Args:
            total_videos: Total number of videos to download
        """
        self.total_videos = total_videos
        self.completed_videos = 0
        self.failed_videos = 0
        self.skipped_videos = 0
        self.current_downloads: Dict[str, float] = {}

        # Progress bar
        self.pbar = None
        if TQDM_AVAILABLE and total_videos > 0:
            self.pbar = tqdm(
                total=total_videos,
                desc="Downloading videos",
                unit="video"
            )

    def start_download(self, video_url: str) -> None:
        """Mark download as started."""
        self.current_downloads[video_url] = 0.0

    def update_progress(self, video_url: str, progress: float) -> None:
        """Update progress for a specific video."""
        self.current_downloads[video_url] = progress

    def complete_download(self, video_url: str, success: bool = True) -> None:
        """Mark download as completed."""
        if video_url in self.current_downloads:
            del self.current_downloads[video_url]

        if success:
            self.completed_videos += 1
        else:
            self.failed_videos += 1

        if self.pbar:
            self.pbar.update(1)

    def skip_download(self, video_url: str) -> None:
        """Mark download as skipped."""
        self.skipped_videos += 1
        if self.pbar:
            self.pbar.update(1)

    def get_total_progress(self) -> float:
        """Get overall download progress (0.0 to 1.0)."""
        if self.total_videos == 0:
            return 1.0

        completed_progress = self.completed_videos + self.failed_videos + self.skipped_videos
        current_progress = sum(self.current_downloads.values())
        total_progress = (completed_progress + current_progress) / self.total_videos

        return min(1.0, total_progress)

    def close(self):
        """Close progress bar."""
        if self.pbar:
            self.pbar.close()


class VideoDownloader:
    """
    Video downloader with concurrent download support and progress tracking.

    Uses yt-dlp for video extraction and download from various sources.
    """

    def __init__(self, session: CrawlSession):
        """
        Initialize downloader with session configuration.

        Args:
            session: CrawlSession with download parameters
        """
        self.session = session
        self.logger = logging.getLogger(__name__)

        # Semaphore for controlling concurrent downloads
        self.download_semaphore = asyncio.Semaphore(session.concurrency)

        # Thread pool for yt-dlp operations (it's not async)
        self.thread_pool = ThreadPoolExecutor(max_workers=session.concurrency)

        # Statistics
        self.stats = {
            'attempted': 0,
            'completed': 0,
            'failed': 0,
            'skipped': 0,
        }

    def _create_yt_dlp_options(self, output_path: Path) -> Dict[str, Any]:
        """
        Create yt-dlp options based on session configuration.

        Args:
            output_path: Path for downloaded file

        Returns:
            Dictionary of yt-dlp options
        """
        # Use output path without extension - let yt-dlp add the appropriate extension
        output_template = str(output_path.with_suffix(''))

        options = {
            'outtmpl': f'{output_template}.%(ext)s',  # Let yt-dlp add correct extension
            'format': 'best[ext=mp4]/best',  # Prefer mp4, fallback to best available
            'writeinfojson': False,  # We'll extract metadata ourselves
            'writesubtitles': False,
            'writeautomaticsub': False,
            'writethumbnail': False,
            'no_warnings': self.session.quiet,
            'quiet': self.session.quiet,
            'extractaudio': False,
            'audioformat': None,
            'retries': self.session.retries,
            'socket_timeout': self.session.timeout,
        }

        # Progress hook
        options['progress_hooks'] = []

        return options

    def _find_downloaded_file(self, expected_path: Path, expected_ext: str) -> Optional[Path]:
        """
        Find the actual downloaded file, checking for various extensions.

        Args:
            expected_path: The path we expected to download to
            expected_ext: The expected file extension

        Returns:
            Path to the actual downloaded file, or None if not found
        """
        # Check if the expected path exists (with original extension)
        if expected_path.exists():
            return expected_path

        # Remove any existing extension and try with the expected extension
        base_path = expected_path.with_suffix('')
        expected_file = base_path.with_suffix(f'.{expected_ext}')
        if expected_file.exists():
            return expected_file

        # Try common video extensions
        common_extensions = ['mp4', 'webm', 'mkv', 'avi', 'mov', 'flv', 'm4v']
        for ext in common_extensions:
            candidate = base_path.with_suffix(f'.{ext}')
            if candidate.exists():
                return candidate

        # Look for any file with the same base name
        parent_dir = expected_path.parent
        base_name = expected_path.stem

        if parent_dir.exists():
            for file_path in parent_dir.glob(f'{base_name}.*'):
                if file_path.is_file():
                    return file_path

        return None

    async def download_video(self, video: VideoResource, progress_callback: Optional[Callable] = None) -> VideoResource:
        """
        Download a single video with progress tracking.

        Args:
            video: VideoResource to download
            progress_callback: Optional callback for progress updates

        Returns:
            Updated VideoResource with download results
        """
        async with self.download_semaphore:
            # Start download
            video.start_download()
            self.stats['attempted'] += 1

            if progress_callback:
                progress_callback('start', video.original_url, 0.0)

            try:
                # Generate filename
                filename = video.resolve_filename_conflict([])  # TODO: Check existing files
                output_path = self.session.destination_dir / filename

                # Ensure destination directory exists
                output_path.parent.mkdir(parents=True, exist_ok=True)

                if YT_DLP_AVAILABLE:
                    # Use yt-dlp for download
                    result = await self._download_with_ytdlp(video, output_path, progress_callback)
                else:
                    # Fallback download implementation
                    result = await self._download_fallback(video, output_path, progress_callback)

                if result:
                    # Update video with successful download info using actual path
                    actual_path = result.get('actual_path', output_path)
                    video.complete_download(actual_path, file_size=result.get('file_size'))
                    if 'title' in result:
                        video.title = result['title']
                    if 'duration' in result:
                        video.duration = result['duration']
                    if 'format' in result:
                        video.format = result['format']

                    self.stats['completed'] += 1

                    if progress_callback:
                        progress_callback('complete', video.original_url, 1.0)

                else:
                    video.fail_download("Download failed - no result returned")
                    self.stats['failed'] += 1

                    if progress_callback:
                        progress_callback('error', video.original_url, 0.0)

            except Exception as e:
                self.logger.error(f"Error downloading {video.original_url}: {e}")
                video.fail_download(str(e))
                self.stats['failed'] += 1

                if progress_callback:
                    progress_callback('error', video.original_url, 0.0)

            # Add delay between downloads
            if self.session.delay > 0:
                await asyncio.sleep(self.session.delay)

            return video

    async def _download_with_ytdlp(self, video: VideoResource, output_path: Path, progress_callback: Optional[Callable] = None) -> Optional[Dict[str, Any]]:
        """
        Download video using yt-dlp.

        Args:
            video: VideoResource to download
            output_path: Output file path
            progress_callback: Progress callback function

        Returns:
            Dictionary with download results or None if failed
        """
        options = self._create_yt_dlp_options(output_path)

        # Progress hook for yt-dlp
        def progress_hook(d):
            if progress_callback and d['status'] == 'downloading':
                if 'total_bytes' in d and d['total_bytes']:
                    progress = d.get('downloaded_bytes', 0) / d['total_bytes']
                    progress_callback('progress', video.original_url, progress)
                    video.progress = progress

        options['progress_hooks'].append(progress_hook)

        try:
            # Run yt-dlp in thread pool (it's synchronous)
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                self.thread_pool,
                self._run_ytdlp_download,
                video.original_url,
                options
            )

            if result:
                # Find the actual downloaded file (yt-dlp may have added extension)
                actual_file_path = self._find_downloaded_file(output_path, result.get('ext', 'mp4'))

                if actual_file_path and actual_file_path.exists():
                    # Get file size
                    file_size = actual_file_path.stat().st_size

                    return {
                        'success': True,
                        'file_size': file_size,
                        'title': result.get('title'),
                        'duration': result.get('duration'),
                        'format': result.get('ext', 'unknown'),
                        'actual_path': actual_file_path  # Include actual path for updating video
                    }

            return None

        except Exception as e:
            self.logger.error(f"yt-dlp download error for {video.original_url}: {e}")
            return None

    def _run_ytdlp_download(self, url: str, options: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Run yt-dlp download in thread pool.

        Args:
            url: Video URL to download
            options: yt-dlp options

        Returns:
            Download result info or None if failed
        """
        try:
            with yt_dlp.YoutubeDL(options) as ydl:
                # Extract info first
                info = ydl.extract_info(url, download=False)

                if not info:
                    return None

                # Download
                ydl.download([url])

                return info

        except Exception as e:
            self.logger.error(f"yt-dlp error: {e}")
            return None

    async def _download_fallback(self, video: VideoResource, output_path: Path, progress_callback: Optional[Callable] = None) -> Optional[Dict[str, Any]]:
        """
        Fallback download implementation using aiohttp.

        Args:
            video: VideoResource to download
            output_path: Output file path
            progress_callback: Progress callback function

        Returns:
            Dictionary with download results or None if failed
        """
        import aiohttp

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(video.original_url) as response:
                    if response.status == 200:
                        content_length = response.headers.get('content-length')
                        total_size = int(content_length) if content_length else None

                        async with aiofiles.open(output_path, 'wb') as f:
                            downloaded = 0
                            async for chunk in response.content.iter_chunked(8192):
                                await f.write(chunk)
                                downloaded += len(chunk)

                                if total_size and progress_callback:
                                    progress = downloaded / total_size
                                    progress_callback('progress', video.original_url, progress)
                                    video.progress = progress

                        file_size = output_path.stat().st_size

                        return {
                            'success': True,
                            'file_size': file_size,
                            'title': output_path.stem,
                            'duration': None,
                            'format': output_path.suffix[1:] if output_path.suffix else 'unknown'
                        }

        except Exception as e:
            self.logger.error(f"Fallback download error for {video.original_url}: {e}")

        return None

    async def download_videos_parallel(self, videos: List[VideoResource], progress_tracker: Optional[ProgressTracker] = None) -> List[VideoResource]:
        """
        Download multiple videos in parallel.

        Args:
            videos: List of VideoResource objects to download
            progress_tracker: Optional progress tracker

        Returns:
            List of VideoResource objects with updated download status
        """
        if not videos:
            return []

        # Initialize progress tracker if not provided
        if progress_tracker is None:
            progress_tracker = ProgressTracker(len(videos))

        # Progress callback
        def progress_callback(status: str, url: str, progress: float):
            if status == 'start':
                progress_tracker.start_download(url)
            elif status == 'progress':
                progress_tracker.update_progress(url, progress)
            elif status == 'complete':
                progress_tracker.complete_download(url, success=True)
            elif status == 'error':
                progress_tracker.complete_download(url, success=False)

        # Create download tasks
        tasks = [
            self.download_video(video, progress_callback)
            for video in videos
        ]

        try:
            # Wait for all downloads to complete
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            completed_videos = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    # Handle exception
                    self.logger.error(f"Download task failed: {result}")
                    videos[i].fail_download(str(result))
                    completed_videos.append(videos[i])
                else:
                    completed_videos.append(result)

            return completed_videos

        finally:
            progress_tracker.close()

    def skip_video(self, video: VideoResource, reason: str) -> VideoResource:
        """
        Skip video download with reason.

        Args:
            video: VideoResource to skip
            reason: Reason for skipping

        Returns:
            Updated VideoResource with skip status
        """
        video.skip_download(reason)
        self.stats['skipped'] += 1
        return video

    def get_download_statistics(self) -> Dict[str, Any]:
        """
        Get download statistics.

        Returns:
            Dictionary with download statistics
        """
        return self.stats.copy()

    async def cleanup_partial_downloads(self) -> None:
        """Clean up any partial download files."""
        try:
            # Look for .part files and other temporary files
            partial_patterns = ['*.part', '*.tmp', '*.temp']

            for pattern in partial_patterns:
                for partial_file in self.session.destination_dir.glob(pattern):
                    try:
                        partial_file.unlink()
                        self.logger.info(f"Cleaned up partial file: {partial_file}")
                    except Exception as e:
                        self.logger.error(f"Error cleaning up {partial_file}: {e}")

        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")

    def close(self):
        """Close downloader and cleanup resources."""
        if self.thread_pool:
            self.thread_pool.shutdown(wait=True)


class DownloaderError(Exception):
    """Base exception for downloader errors."""
    pass


class DownloaderConfigError(DownloaderError):
    """Exception for downloader configuration errors."""
    pass


class DownloaderNetworkError(DownloaderError):
    """Exception for network-related downloader errors."""
    pass


class DownloaderFileSystemError(DownloaderError):
    """Exception for file system related downloader errors."""
    pass
"""Async coordination module for orchestrating crawler and downloader operations.

Provides centralized coordination between web crawling and video downloading,
managing the complete workflow from discovery to download completion.
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any, Callable, AsyncGenerator
from pathlib import Path
from datetime import datetime, timezone
import signal
import sys

from .entities import CrawlSession, VideoResource, Page, DownloadStatus, PageStatus
from .crawler import WebCrawler
from .downloader import VideoDownloader, ProgressTracker
from .manifest import ManifestGenerator
from .progress import UnifiedProgressTracker, ProgressCallback
from .structured_logger import StructuredLogger, LogContext
from .filesystem import AsyncFileSystemManager, InsufficientDiskSpaceError


class WorkflowCoordinator:
    """
    Main coordinator for the complete crawl-and-download workflow.

    Orchestrates the interaction between crawler, downloader, and manifest generator
    with async coordination, progress tracking, and error handling.
    """

    def __init__(self, session: CrawlSession):
        """
        Initialize workflow coordinator.

        Args:
            session: CrawlSession with configuration parameters
        """
        self.session = session
        self.logger = logging.getLogger(__name__)
        self.structured_logger = StructuredLogger(__name__, session.session_id)
        self.filesystem_manager = AsyncFileSystemManager(session.session_id)

        # Component instances
        self.crawler: Optional[WebCrawler] = None
        self.downloader: Optional[VideoDownloader] = None
        self.manifest_generator: Optional[ManifestGenerator] = None

        # Workflow state
        self.discovered_videos: List[VideoResource] = []
        self.downloaded_videos: List[VideoResource] = []
        self.failed_videos: List[VideoResource] = []
        self.skipped_videos: List[VideoResource] = []

        # Progress tracking
        self.progress_tracker: Optional[ProgressTracker] = None
        self.unified_progress_tracker: Optional[UnifiedProgressTracker] = None
        self.workflow_callbacks: List[Callable] = []

        # Coordination state
        self.crawl_complete = asyncio.Event()
        self.download_complete = asyncio.Event()
        self.workflow_cancelled = asyncio.Event()

        # Statistics
        self.workflow_stats = {
            'crawl_start_time': None,
            'crawl_end_time': None,
            'download_start_time': None,
            'download_end_time': None,
            'total_pages_discovered': 0,
            'total_videos_discovered': 0,
            'total_videos_downloaded': 0,
            'total_errors': 0
        }

    def add_workflow_callback(self, callback: Callable[[str, Dict[str, Any]], None]) -> None:
        """
        Add callback for workflow events.

        Args:
            callback: Function called with (event_type, event_data)
        """
        self.workflow_callbacks.append(callback)

    def _notify_callbacks(self, event_type: str, event_data: Dict[str, Any]) -> None:
        """Notify all registered callbacks of workflow events."""
        for callback in self.workflow_callbacks:
            try:
                callback(event_type, event_data)
            except Exception as e:
                self.logger.error(f"Error in workflow callback: {e}")

    async def execute_workflow(self) -> Dict[str, Any]:
        """
        Execute the complete crawl-and-download workflow.

        Returns:
            Dictionary with workflow results and statistics
        """
        self.logger.info(f"Starting workflow for session: {self.session.session_id}")
        self.structured_logger.log_operation_start("workflow", self.session.session_id)
        self._notify_callbacks('workflow_start', {'session_id': self.session.session_id})

        # Initialize unified progress tracker
        self.unified_progress_tracker = UnifiedProgressTracker(
            quiet=self.session.quiet,
            use_tqdm=True
        )

        try:
            # Phase 1: Initialize components and check disk space
            await self._initialize_components()
            await self._check_initial_disk_space()

            # Phase 2: Execute crawling
            crawl_results = await self._execute_crawl_phase()

            # Phase 3: Execute downloads (if not dry run)
            download_results = await self._execute_download_phase()

            # Phase 4: Generate manifest
            manifest_path = await self._execute_manifest_phase()

            # Phase 5: Compile final results
            results = await self._compile_workflow_results(
                crawl_results, download_results, manifest_path
            )

            self._notify_callbacks('workflow_complete', results)
            self.logger.info("Workflow completed successfully")

            # Log structured session summary
            stats = results['statistics']
            self.structured_logger.log_session_summary(
                pages_crawled=stats['pages_discovered'],
                videos_discovered=stats['videos_discovered'],
                videos_downloaded=stats['videos_downloaded'],
                videos_failed=stats['videos_failed'],
                duration_ms=stats['total_duration_seconds'] * 1000 if stats['total_duration_seconds'] else 0
            )

            return results

        except asyncio.CancelledError:
            self.logger.info("Workflow cancelled by user")
            self.workflow_cancelled.set()
            raise

        except Exception as e:
            self.logger.error(f"Workflow failed: {e}")
            self.structured_logger.log_operation_error("workflow", self.session.session_id, str(e))
            self._notify_callbacks('workflow_error', {'error': str(e)})
            raise

        finally:
            await self._cleanup_resources()

    async def _initialize_components(self) -> None:
        """Initialize all workflow components."""
        self.logger.debug("Initializing workflow components")

        # Initialize crawler
        self.crawler = WebCrawler(self.session)

        # Initialize downloader
        self.downloader = VideoDownloader(self.session)

        # Initialize manifest generator
        self.manifest_generator = ManifestGenerator(self.session)

        self._notify_callbacks('components_initialized', {
            'crawler': bool(self.crawler),
            'downloader': bool(self.downloader),
            'manifest_generator': bool(self.manifest_generator)
        })

    async def _check_initial_disk_space(self) -> None:
        """Check initial disk space availability."""
        self.logger.debug("Checking disk space availability")

        try:
            # Check current disk space
            disk_info = await self.filesystem_manager.get_disk_space_info(
                self.session.destination_dir
            )

            # Log disk space status
            self.structured_logger.info(
                f"Initial disk space: {disk_info.free_gb:.2f}GB free "
                f"({disk_info.free_percentage:.1f}%) of {disk_info.total_gb:.2f}GB total",
                LogContext(
                    operation_type="disk_space_check",
                    file_path=str(self.session.destination_dir)
                )
            )

            # Warn if disk space is low (less than 10% free)
            if disk_info.free_percentage < 10.0:
                self.structured_logger.warning(
                    f"Low disk space: {disk_info.free_gb:.2f}GB "
                    f"({disk_info.free_percentage:.1f}%) remaining",
                    LogContext(
                        operation_type="disk_space_check",
                        file_path=str(self.session.destination_dir),
                        error_code="LOW_DISK_SPACE"
                    )
                )

            # Clean up any existing partial downloads
            await self.filesystem_manager.cleanup_partial_downloads(
                self.session.destination_dir
            )

        except Exception as e:
            self.logger.error(f"Error checking disk space: {e}")
            self.structured_logger.error(
                f"Disk space check failed: {e}",
                LogContext(
                    operation_type="disk_space_check",
                    file_path=str(self.session.destination_dir)
                ),
                exc_info=True
            )

    async def _execute_crawl_phase(self) -> Dict[str, Any]:
        """
        Execute the crawling phase.

        Returns:
            Dictionary with crawl results
        """
        self.logger.info("Starting crawl phase")
        self.workflow_stats['crawl_start_time'] = datetime.now(timezone.utc)

        self._notify_callbacks('crawl_start', {
            'start_url': self.session.start_url,
            'pattern': self.session.link_pattern
        })

        # Start crawl progress tracking
        crawl_operation_id = None
        if self.unified_progress_tracker:
            crawl_operation_id = self.unified_progress_tracker.start_operation(
                "crawl", "crawl", 1, "Crawling pages for videos"
            )

        try:
            # Execute crawling
            self.discovered_videos = await self.crawler.crawl()

            # Update crawl progress
            if crawl_operation_id:
                self.unified_progress_tracker.update_progress(crawl_operation_id, completed=1)

            # Get crawl statistics
            crawl_stats = self.crawler.get_crawl_statistics()
            self.workflow_stats['total_pages_discovered'] = crawl_stats['total_pages']
            self.workflow_stats['total_videos_discovered'] = len(self.discovered_videos)

            self.workflow_stats['crawl_end_time'] = datetime.now(timezone.utc)
            self.crawl_complete.set()

            results = {
                'discovered_videos': len(self.discovered_videos),
                'pages_crawled': crawl_stats['completed_pages'],
                'crawl_errors': crawl_stats['error_pages'],
                'crawl_duration': (
                    self.workflow_stats['crawl_end_time'] -
                    self.workflow_stats['crawl_start_time']
                ).total_seconds()
            }

            self._notify_callbacks('crawl_complete', results)
            self.logger.info(f"Crawl phase completed: {len(self.discovered_videos)} videos discovered")

            return results

        except Exception as e:
            self.logger.error(f"Crawl phase failed: {e}")
            self._notify_callbacks('crawl_error', {'error': str(e)})
            raise

    async def _execute_download_phase(self) -> Dict[str, Any]:
        """
        Execute the download phase.

        Returns:
            Dictionary with download results
        """
        if self.session.dry_run:
            self.logger.info("Skipping download phase (dry run mode)")

            # Mark all videos as skipped
            for video in self.discovered_videos:
                video.skip_download("dry-run mode")
                self.skipped_videos.append(video)

            return {
                'downloaded_videos': 0,
                'failed_videos': 0,
                'skipped_videos': len(self.discovered_videos),
                'download_duration': 0
            }

        if not self.discovered_videos:
            self.logger.info("No videos to download")
            return {
                'downloaded_videos': 0,
                'failed_videos': 0,
                'skipped_videos': 0,
                'download_duration': 0
            }

        self.logger.info(f"Starting download phase: {len(self.discovered_videos)} videos")
        self.workflow_stats['download_start_time'] = datetime.now(timezone.utc)

        # Initialize progress trackers
        self.progress_tracker = ProgressTracker(len(self.discovered_videos))

        download_operation_id = None
        if self.unified_progress_tracker:
            download_operation_id = self.unified_progress_tracker.start_operation(
                "download", "download", len(self.discovered_videos),
                f"Downloading {len(self.discovered_videos)} videos"
            )

        self._notify_callbacks('download_start', {
            'total_videos': len(self.discovered_videos),
            'concurrency': self.session.concurrency
        })

        try:
            # Start disk space monitoring task during downloads
            disk_monitor_task = asyncio.create_task(
                self.filesystem_manager.monitor_disk_space_during_downloads(
                    self.session.destination_dir,
                    check_interval=30.0,  # Check every 30 seconds
                    min_free_percentage=5.0  # Warn when less than 5% free
                )
            )

            try:
                # Create callback to bridge between progress tracker and unified tracker
                def unified_progress_callback(status: str, url: str, progress: float):
                    if download_operation_id and status in ['complete', 'error']:
                        completed = 1 if status == 'complete' else 0
                        failed = 1 if status == 'error' else 0
                        self.unified_progress_tracker.update_progress(
                            download_operation_id,
                            completed=completed,
                            failed=failed,
                            current_item=url
                        )

                # Execute downloads
                self.downloaded_videos = await self.downloader.download_videos_parallel(
                    self.discovered_videos,
                    self.progress_tracker
                )

            finally:
                # Cancel disk monitoring
                disk_monitor_task.cancel()
                try:
                    await disk_monitor_task
                except asyncio.CancelledError:
                    pass

            # Categorize results
            self._categorize_download_results()

            # Get download statistics
            download_stats = self.downloader.get_download_statistics()
            self.workflow_stats['total_videos_downloaded'] = download_stats['completed']
            self.workflow_stats['total_errors'] = download_stats['failed']

            self.workflow_stats['download_end_time'] = datetime.now(timezone.utc)
            self.download_complete.set()

            results = {
                'downloaded_videos': len([v for v in self.downloaded_videos if v.status == DownloadStatus.COMPLETED]),
                'failed_videos': len([v for v in self.downloaded_videos if v.status == DownloadStatus.FAILED]),
                'skipped_videos': len([v for v in self.downloaded_videos if v.status == DownloadStatus.SKIPPED]),
                'download_duration': (
                    self.workflow_stats['download_end_time'] -
                    self.workflow_stats['download_start_time']
                ).total_seconds()
            }

            self._notify_callbacks('download_complete', results)
            self.logger.info(f"Download phase completed: {results['downloaded_videos']} successful, {results['failed_videos']} failed")

            return results

        except Exception as e:
            self.logger.error(f"Download phase failed: {e}")
            self._notify_callbacks('download_error', {'error': str(e)})
            raise

        finally:
            if self.progress_tracker:
                self.progress_tracker.close()

    def _categorize_download_results(self) -> None:
        """Categorize downloaded videos by status."""
        self.failed_videos = [v for v in self.downloaded_videos if v.status == DownloadStatus.FAILED]
        self.skipped_videos = [v for v in self.downloaded_videos if v.status == DownloadStatus.SKIPPED]

    async def _execute_manifest_phase(self) -> Path:
        """
        Execute the manifest generation phase.

        Returns:
            Path to generated manifest file
        """
        self.logger.info("Starting manifest generation phase")

        # Start manifest progress tracking
        manifest_operation_id = None
        if self.unified_progress_tracker:
            manifest_operation_id = self.unified_progress_tracker.start_operation(
                "manifest", "manifest", 1, "Generating manifest file"
            )

        self._notify_callbacks('manifest_start', {
            'format': self.session.format,
            'total_videos': len(self.downloaded_videos if self.downloaded_videos else self.discovered_videos)
        })

        try:
            # Use downloaded videos if available, otherwise discovered videos
            videos_to_manifest = self.downloaded_videos if self.downloaded_videos else self.discovered_videos

            manifest_path = await self.manifest_generator.generate_manifest(videos_to_manifest)

            # Update manifest progress
            if manifest_operation_id:
                self.unified_progress_tracker.update_progress(manifest_operation_id, completed=1)

            self._notify_callbacks('manifest_complete', {
                'manifest_path': str(manifest_path),
                'format': self.session.format
            })

            self.logger.info(f"Manifest generated: {manifest_path}")
            return manifest_path

        except Exception as e:
            self.logger.error(f"Manifest generation failed: {e}")
            self._notify_callbacks('manifest_error', {'error': str(e)})
            raise

    async def _compile_workflow_results(self, crawl_results: Dict[str, Any],
                                      download_results: Dict[str, Any],
                                      manifest_path: Path) -> Dict[str, Any]:
        """
        Compile final workflow results.

        Args:
            crawl_results: Results from crawl phase
            download_results: Results from download phase
            manifest_path: Path to generated manifest

        Returns:
            Complete workflow results
        """
        total_duration = None
        if self.workflow_stats['crawl_start_time']:
            end_time = self.workflow_stats['download_end_time'] or self.workflow_stats['crawl_end_time']
            total_duration = (end_time - self.workflow_stats['crawl_start_time']).total_seconds()

        return {
            'session_id': self.session.session_id,
            'workflow_status': 'completed',
            'crawl_results': crawl_results,
            'download_results': download_results,
            'manifest_path': str(manifest_path),
            'statistics': {
                'total_duration_seconds': total_duration,
                'pages_discovered': crawl_results.get('pages_crawled', 0),
                'videos_discovered': crawl_results.get('discovered_videos', 0),
                'videos_downloaded': download_results.get('downloaded_videos', 0),
                'videos_failed': download_results.get('failed_videos', 0),
                'videos_skipped': download_results.get('skipped_videos', 0),
                'crawl_duration': crawl_results.get('crawl_duration', 0),
                'download_duration': download_results.get('download_duration', 0)
            },
            'dry_run': self.session.dry_run
        }

    async def _cleanup_resources(self) -> None:
        """Clean up workflow resources."""
        self.logger.debug("Cleaning up workflow resources")

        try:
            # Clean up any remaining partial downloads
            await self.filesystem_manager.cleanup_partial_downloads(
                self.session.destination_dir
            )

            if self.downloader:
                self.downloader.close()

            if self.progress_tracker:
                self.progress_tracker.close()

            if self.unified_progress_tracker:
                self.unified_progress_tracker.close()

        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")

    async def get_live_statistics(self) -> Dict[str, Any]:
        """
        Get real-time workflow statistics.

        Returns:
            Current workflow statistics
        """
        stats = self.workflow_stats.copy()

        if self.crawler:
            crawl_stats = self.crawler.get_crawl_statistics()
            stats.update({
                'current_pages': crawl_stats['total_pages'],
                'current_videos': crawl_stats['total_videos'],
                'crawl_errors': crawl_stats['error_pages']
            })

        if self.downloader:
            download_stats = self.downloader.get_download_statistics()
            stats.update({
                'downloads_attempted': download_stats['attempted'],
                'downloads_completed': download_stats['completed'],
                'downloads_failed': download_stats['failed'],
                'downloads_skipped': download_stats['skipped']
            })

        if self.progress_tracker:
            stats['download_progress'] = self.progress_tracker.get_total_progress()

        return stats

    async def cancel_workflow(self) -> None:
        """Cancel the workflow gracefully."""
        self.logger.info("Cancelling workflow")
        self.workflow_cancelled.set()

        # Cancel ongoing operations
        if self.crawler:
            # Note: WebCrawler doesn't have a cancel method, but individual operations should respect cancellation
            pass

        if self.downloader:
            # Note: VideoDownloader uses semaphores which should handle cancellation naturally
            pass

        self._notify_callbacks('workflow_cancelled', {})


class StreamingWorkflowCoordinator(WorkflowCoordinator):
    """
    Streaming version of workflow coordinator.

    Starts downloading videos as soon as they are discovered,
    providing better resource utilization and faster overall completion.
    """

    async def execute_streaming_workflow(self) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Execute workflow with streaming coordination.

        Yields progress updates as videos are discovered and downloaded.

        Yields:
            Progress updates with current state
        """
        self.logger.info("Starting streaming workflow")

        try:
            # Initialize components
            await self._initialize_components()
            yield {'phase': 'initialized', 'status': 'Components initialized'}

            # Start crawling and downloading concurrently
            crawl_task = asyncio.create_task(self._streaming_crawl())
            download_task = asyncio.create_task(self._streaming_download())

            # Monitor both tasks
            async for update in self._monitor_streaming_tasks(crawl_task, download_task):
                yield update

            # Generate manifest
            yield {'phase': 'manifest', 'status': 'Generating manifest'}
            manifest_path = await self._execute_manifest_phase()

            # Final results
            results = await self._compile_workflow_results(
                {'discovered_videos': len(self.discovered_videos)},
                {'downloaded_videos': len([v for v in self.downloaded_videos if v.status == DownloadStatus.COMPLETED])},
                manifest_path
            )

            yield {'phase': 'complete', 'status': 'Workflow completed', 'results': results}

        except asyncio.CancelledError:
            yield {'phase': 'cancelled', 'status': 'Workflow cancelled'}
            raise

        except Exception as e:
            yield {'phase': 'error', 'status': f'Workflow failed: {e}'}
            raise

    async def _streaming_crawl(self) -> None:
        """Crawl and add videos to queue as discovered."""
        # Simplified streaming crawl - would need to modify WebCrawler for true streaming
        await self._execute_crawl_phase()

    async def _streaming_download(self) -> None:
        """Download videos as they become available."""
        # Wait for at least some videos to be discovered
        while not self.discovered_videos and not self.crawl_complete.is_set():
            await asyncio.sleep(0.1)

        if self.discovered_videos and not self.session.dry_run:
            await self._execute_download_phase()

    async def _monitor_streaming_tasks(self, crawl_task: asyncio.Task,
                                     download_task: asyncio.Task) -> AsyncGenerator[Dict[str, Any], None]:
        """Monitor streaming tasks and yield progress updates."""
        while not crawl_task.done() or not download_task.done():
            # Yield current statistics
            stats = await self.get_live_statistics()
            yield {'phase': 'active', 'statistics': stats}

            await asyncio.sleep(1.0)  # Update every second

        # Ensure both tasks completed successfully
        await crawl_task
        await download_task


class WorkflowError(Exception):
    """Base exception for workflow coordination errors."""
    pass


class WorkflowCancelledError(WorkflowError):
    """Exception raised when workflow is cancelled."""
    pass


class WorkflowPhaseError(WorkflowError):
    """Exception raised when a workflow phase fails."""

    def __init__(self, phase: str, message: str):
        self.phase = phase
        super().__init__(f"Phase '{phase}' failed: {message}")
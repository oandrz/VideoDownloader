"""Enhanced progress reporting system with tqdm integration.

Provides unified progress tracking across all video downloader operations
including crawling, downloading, and manifest generation.
"""

import asyncio
import logging
import time
from typing import Optional, Dict, Any, Callable, List
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone

try:
    from tqdm.asyncio import tqdm as async_tqdm
    from tqdm import tqdm
    TQDM_AVAILABLE = True
except ImportError:
    async_tqdm = None
    tqdm = None
    TQDM_AVAILABLE = False
    logging.warning("tqdm not available. Progress bars will be disabled.")


@dataclass
class OperationProgress:
    """Progress tracking for a single operation."""
    operation_id: str
    operation_type: str  # crawl, download, manifest
    total_items: int
    completed_items: int = 0
    failed_items: int = 0
    skipped_items: int = 0
    start_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    end_time: Optional[datetime] = None
    current_item: Optional[str] = None
    error_message: Optional[str] = None

    @property
    def progress_percentage(self) -> float:
        """Calculate progress percentage."""
        if self.total_items == 0:
            return 100.0
        return (self.completed_items + self.failed_items + self.skipped_items) / self.total_items * 100

    @property
    def is_complete(self) -> bool:
        """Check if operation is complete."""
        return (self.completed_items + self.failed_items + self.skipped_items) >= self.total_items

    @property
    def duration_seconds(self) -> float:
        """Get operation duration in seconds."""
        end = self.end_time or datetime.now(timezone.utc)
        return (end - self.start_time).total_seconds()

    @property
    def items_per_second(self) -> float:
        """Calculate processing rate."""
        duration = self.duration_seconds
        if duration <= 0:
            return 0.0
        processed = self.completed_items + self.failed_items + self.skipped_items
        return processed / duration

    def complete_operation(self) -> None:
        """Mark operation as completed."""
        self.end_time = datetime.now(timezone.utc)


class UnifiedProgressTracker:
    """
    Unified progress tracking system for all video downloader operations.

    Provides consistent progress reporting across crawling, downloading,
    and manifest generation with tqdm integration when available.
    """

    def __init__(self, quiet: bool = False, use_tqdm: bool = True):
        """
        Initialize progress tracker.

        Args:
            quiet: Suppress all progress output
            use_tqdm: Use tqdm for progress bars when available
        """
        self.quiet = quiet
        self.use_tqdm = use_tqdm and TQDM_AVAILABLE and not quiet
        self.logger = logging.getLogger(__name__)

        # Operation tracking
        self.operations: Dict[str, OperationProgress] = {}
        self.progress_bars: Dict[str, Any] = {}  # tqdm progress bars
        self.callbacks: List[Callable[[str, OperationProgress], None]] = []

        # Overall statistics
        self.session_start_time = datetime.now(timezone.utc)
        self.total_operations = 0
        self.completed_operations = 0

        # Thread pool for async tqdm operations
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="progress")

    def add_callback(self, callback: Callable[[str, OperationProgress], None]) -> None:
        """Add progress callback for external monitoring."""
        self.callbacks.append(callback)

    def start_operation(self, operation_id: str, operation_type: str,
                       total_items: int, description: Optional[str] = None) -> str:
        """
        Start tracking a new operation.

        Args:
            operation_id: Unique identifier for the operation
            operation_type: Type of operation (crawl, download, manifest)
            total_items: Total number of items to process
            description: Human-readable description

        Returns:
            Operation ID for tracking
        """
        self.total_operations += 1

        # Create progress tracking
        progress = OperationProgress(
            operation_id=operation_id,
            operation_type=operation_type,
            total_items=total_items
        )
        self.operations[operation_id] = progress

        # Create progress bar if using tqdm
        if self.use_tqdm and total_items > 0:
            desc = description or f"{operation_type.title()} Progress"

            if operation_type == "download":
                # Special formatting for downloads
                progress_bar = tqdm(
                    total=total_items,
                    desc=desc,
                    unit="video",
                    bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]"
                )
            elif operation_type == "crawl":
                progress_bar = tqdm(
                    total=total_items,
                    desc=desc,
                    unit="page",
                    bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]"
                )
            else:
                progress_bar = tqdm(
                    total=total_items,
                    desc=desc,
                    unit="item"
                )

            self.progress_bars[operation_id] = progress_bar

        # Notify callbacks
        for callback in self.callbacks:
            callback("operation_start", progress)

        if not self.quiet:
            self.logger.info(f"Started {operation_type} operation: {operation_id} ({total_items} items)")

        return operation_id

    def update_progress(self, operation_id: str, completed: int = 0, failed: int = 0,
                       skipped: int = 0, current_item: Optional[str] = None) -> None:
        """
        Update progress for an operation.

        Args:
            operation_id: Operation to update
            completed: Number of newly completed items
            failed: Number of newly failed items
            skipped: Number of newly skipped items
            current_item: Current item being processed
        """
        if operation_id not in self.operations:
            self.logger.warning(f"Unknown operation: {operation_id}")
            return

        progress = self.operations[operation_id]

        # Update counters
        progress.completed_items += completed
        progress.failed_items += failed
        progress.skipped_items += skipped
        progress.current_item = current_item

        # Update progress bar
        if operation_id in self.progress_bars:
            progress_bar = self.progress_bars[operation_id]
            advance = completed + failed + skipped
            if advance > 0:
                progress_bar.update(advance)

            # Update description with current item if available
            if current_item and hasattr(progress_bar, 'set_postfix_str'):
                # Truncate long URLs for display
                display_item = current_item if len(current_item) <= 50 else current_item[:47] + "..."
                progress_bar.set_postfix_str(display_item)

        # Notify callbacks
        for callback in self.callbacks:
            callback("progress_update", progress)

        # Check if operation is complete
        if progress.is_complete and not progress.end_time:
            self.complete_operation(operation_id)

    def set_operation_total(self, operation_id: str, total_items: int) -> None:
        """
        Update the total number of items for an operation.

        Useful when the total count becomes available after operation starts.
        """
        if operation_id not in self.operations:
            return

        progress = self.operations[operation_id]
        progress.total_items = total_items

        # Update progress bar total
        if operation_id in self.progress_bars:
            progress_bar = self.progress_bars[operation_id]
            progress_bar.total = total_items
            progress_bar.refresh()

    def set_operation_error(self, operation_id: str, error_message: str) -> None:
        """Set error message for an operation."""
        if operation_id not in self.operations:
            return

        progress = self.operations[operation_id]
        progress.error_message = error_message

        # Update progress bar with error
        if operation_id in self.progress_bars:
            progress_bar = self.progress_bars[operation_id]
            progress_bar.set_description(f"ERROR: {progress_bar.desc}")

        # Notify callbacks
        for callback in self.callbacks:
            callback("operation_error", progress)

    def complete_operation(self, operation_id: str) -> None:
        """Mark an operation as completed."""
        if operation_id not in self.operations:
            return

        progress = self.operations[operation_id]
        progress.complete_operation()
        self.completed_operations += 1

        # Close progress bar
        if operation_id in self.progress_bars:
            progress_bar = self.progress_bars[operation_id]
            progress_bar.close()
            del self.progress_bars[operation_id]

        # Notify callbacks
        for callback in self.callbacks:
            callback("operation_complete", progress)

        if not self.quiet:
            stats = self.get_operation_statistics(operation_id)
            self.logger.info(
                f"Completed {progress.operation_type} operation: {operation_id} "
                f"({stats['success_rate']:.1f}% success, {stats['duration']:.1f}s)"
            )

    def get_operation_statistics(self, operation_id: str) -> Dict[str, Any]:
        """Get statistics for a specific operation."""
        if operation_id not in self.operations:
            return {}

        progress = self.operations[operation_id]
        total_processed = progress.completed_items + progress.failed_items + progress.skipped_items

        return {
            "operation_id": operation_id,
            "operation_type": progress.operation_type,
            "total_items": progress.total_items,
            "completed": progress.completed_items,
            "failed": progress.failed_items,
            "skipped": progress.skipped_items,
            "total_processed": total_processed,
            "success_rate": (progress.completed_items / max(1, total_processed)) * 100,
            "duration": progress.duration_seconds,
            "rate": progress.items_per_second,
            "is_complete": progress.is_complete
        }

    def get_overall_statistics(self) -> Dict[str, Any]:
        """Get overall session statistics."""
        session_duration = (datetime.now(timezone.utc) - self.session_start_time).total_seconds()

        # Aggregate statistics
        total_items = sum(op.total_items for op in self.operations.values())
        total_completed = sum(op.completed_items for op in self.operations.values())
        total_failed = sum(op.failed_items for op in self.operations.values())
        total_skipped = sum(op.skipped_items for op in self.operations.values())

        return {
            "session_duration": session_duration,
            "total_operations": self.total_operations,
            "completed_operations": self.completed_operations,
            "total_items": total_items,
            "total_completed": total_completed,
            "total_failed": total_failed,
            "total_skipped": total_skipped,
            "overall_success_rate": (total_completed / max(1, total_items)) * 100,
            "operations": {op_id: self.get_operation_statistics(op_id)
                          for op_id in self.operations.keys()}
        }

    async def monitor_operation_async(self, operation_id: str,
                                    check_interval: float = 0.5) -> OperationProgress:
        """
        Monitor an operation asynchronously until completion.

        Args:
            operation_id: Operation to monitor
            check_interval: Check interval in seconds

        Returns:
            Final operation progress
        """
        if operation_id not in self.operations:
            raise ValueError(f"Unknown operation: {operation_id}")

        while not self.operations[operation_id].is_complete:
            await asyncio.sleep(check_interval)

        return self.operations[operation_id]

    def close(self) -> None:
        """Close all progress bars and cleanup resources."""
        # Close any remaining progress bars
        for progress_bar in self.progress_bars.values():
            try:
                progress_bar.close()
            except Exception as e:
                self.logger.error(f"Error closing progress bar: {e}")

        self.progress_bars.clear()

        # Shutdown executor
        try:
            self.executor.shutdown(wait=False)
        except Exception as e:
            self.logger.error(f"Error shutting down progress executor: {e}")

        if not self.quiet:
            stats = self.get_overall_statistics()
            self.logger.info(f"Session completed: {stats['overall_success_rate']:.1f}% success rate")

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


class ProgressCallback:
    """Helper class for creating progress callbacks."""

    @staticmethod
    def create_download_callback(tracker: UnifiedProgressTracker,
                                operation_id: str) -> Callable[[str, str, float], None]:
        """
        Create a callback for download progress updates.

        Args:
            tracker: Progress tracker instance
            operation_id: Operation being tracked

        Returns:
            Callback function for download progress
        """
        def callback(status: str, url: str, progress: float):
            if status == 'start':
                tracker.update_progress(operation_id, current_item=url)
            elif status == 'progress':
                # Progress updates are handled by the progress bar internally
                pass
            elif status == 'complete':
                tracker.update_progress(operation_id, completed=1)
            elif status == 'error':
                tracker.update_progress(operation_id, failed=1)

        return callback

    @staticmethod
    def create_crawl_callback(tracker: UnifiedProgressTracker,
                             operation_id: str) -> Callable[[str, str], None]:
        """
        Create a callback for crawl progress updates.

        Args:
            tracker: Progress tracker instance
            operation_id: Operation being tracked

        Returns:
            Callback function for crawl progress
        """
        def callback(status: str, url: str):
            if status == 'start':
                tracker.update_progress(operation_id, current_item=url)
            elif status == 'complete':
                tracker.update_progress(operation_id, completed=1)
            elif status == 'error':
                tracker.update_progress(operation_id, failed=1)

        return callback


class ProgressError(Exception):
    """Base exception for progress tracking errors."""
    pass


class ProgressOperationError(ProgressError):
    """Exception for progress operation errors."""
    pass
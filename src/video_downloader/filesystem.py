"""File system utilities with async operations and disk space monitoring.

Provides async file system operations using aiofiles and disk space monitoring
capabilities for ensuring sufficient storage before downloads.
"""

import asyncio
import shutil
import os
import aiofiles
import aiofiles.os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
from dataclasses import dataclass
from datetime import datetime, timezone

from .structured_logger import StructuredLogger, LogContext


@dataclass
class DiskSpaceInfo:
    """Disk space information."""
    total_bytes: int
    used_bytes: int
    free_bytes: int
    free_percentage: float
    path: Path

    @property
    def total_gb(self) -> float:
        """Total space in GB."""
        return self.total_bytes / (1024**3)

    @property
    def used_gb(self) -> float:
        """Used space in GB."""
        return self.used_bytes / (1024**3)

    @property
    def free_gb(self) -> float:
        """Free space in GB."""
        return self.free_bytes / (1024**3)

    def has_space_for_bytes(self, required_bytes: int, buffer_percentage: float = 5.0) -> bool:
        """
        Check if there's sufficient space for required bytes with buffer.

        Args:
            required_bytes: Required space in bytes
            buffer_percentage: Safety buffer percentage (default 5%)

        Returns:
            True if sufficient space available
        """
        buffer_bytes = int(self.total_bytes * (buffer_percentage / 100))
        return self.free_bytes >= (required_bytes + buffer_bytes)


class AsyncFileSystemManager:
    """
    Async file system manager with disk space monitoring.

    Provides async file operations and disk space monitoring to ensure
    sufficient storage is available before downloads begin.
    """

    def __init__(self, session_id: Optional[str] = None):
        """
        Initialize file system manager.

        Args:
            session_id: Optional session ID for logging context
        """
        self.structured_logger = StructuredLogger(__name__, session_id)
        self.monitored_paths: Dict[Path, DiskSpaceInfo] = {}

    async def get_disk_space_info(self, path: Union[str, Path]) -> DiskSpaceInfo:
        """
        Get disk space information for a path.

        Args:
            path: Path to check disk space for

        Returns:
            DiskSpaceInfo with current disk usage
        """
        path_obj = Path(path).resolve()

        try:
            # Use shutil.disk_usage for cross-platform compatibility
            total, used, free = shutil.disk_usage(path_obj)

            free_percentage = (free / total) * 100 if total > 0 else 0

            disk_info = DiskSpaceInfo(
                total_bytes=total,
                used_bytes=used,
                free_bytes=free,
                free_percentage=free_percentage,
                path=path_obj
            )

            # Log disk space info
            context = LogContext(
                operation_type="disk_space_check",
                file_path=str(path_obj)
            )
            self.structured_logger.info(
                f"Disk space check: {disk_info.free_gb:.2f}GB free ({free_percentage:.1f}%)",
                context,
                extra={
                    'total_gb': disk_info.total_gb,
                    'used_gb': disk_info.used_gb,
                    'free_gb': disk_info.free_gb,
                    'free_percentage': free_percentage
                }
            )

            return disk_info

        except Exception as e:
            self.structured_logger.error(f"Failed to get disk space info for {path_obj}: {e}", exc_info=True)
            raise FileSystemError(f"Cannot determine disk space for {path_obj}: {e}")

    async def ensure_sufficient_space(self, directory: Union[str, Path],
                                    estimated_total_bytes: int,
                                    buffer_percentage: float = 5.0) -> DiskSpaceInfo:
        """
        Ensure sufficient disk space is available for downloads.

        Args:
            directory: Directory where files will be downloaded
            estimated_total_bytes: Estimated total download size in bytes
            buffer_percentage: Safety buffer percentage

        Returns:
            DiskSpaceInfo if sufficient space available

        Raises:
            InsufficientDiskSpaceError: If insufficient space available
        """
        disk_info = await self.get_disk_space_info(directory)

        if not disk_info.has_space_for_bytes(estimated_total_bytes, buffer_percentage):
            required_gb = estimated_total_bytes / (1024**3)
            buffer_gb = (disk_info.total_bytes * (buffer_percentage / 100)) / (1024**3)

            error_msg = (
                f"Insufficient disk space. Required: {required_gb:.2f}GB + "
                f"{buffer_gb:.2f}GB buffer = {required_gb + buffer_gb:.2f}GB total. "
                f"Available: {disk_info.free_gb:.2f}GB"
            )

            context = LogContext(
                operation_type="disk_space_check",
                file_path=str(directory),
                error_code="INSUFFICIENT_SPACE"
            )
            self.structured_logger.error(error_msg, context, extra={
                'required_bytes': estimated_total_bytes,
                'available_bytes': disk_info.free_bytes,
                'buffer_percentage': buffer_percentage
            })

            raise InsufficientDiskSpaceError(error_msg)

        self.structured_logger.info(
            f"Sufficient disk space confirmed: {disk_info.free_gb:.2f}GB available",
            LogContext(operation_type="disk_space_check", file_path=str(directory))
        )

        return disk_info

    async def create_directory_async(self, directory: Union[str, Path],
                                   parents: bool = True, exist_ok: bool = True) -> Path:
        """
        Create directory asynchronously.

        Args:
            directory: Directory path to create
            parents: Create parent directories if needed
            exist_ok: Don't raise error if directory exists

        Returns:
            Path to created directory
        """
        dir_path = Path(directory)

        try:
            await aiofiles.os.makedirs(dir_path, exist_ok=exist_ok)

            self.structured_logger.debug(
                f"Created directory: {dir_path}",
                LogContext(operation_type="directory_creation", file_path=str(dir_path))
            )

            return dir_path

        except Exception as e:
            self.structured_logger.error(
                f"Failed to create directory {dir_path}: {e}",
                LogContext(operation_type="directory_creation", file_path=str(dir_path)),
                exc_info=True
            )
            raise FileSystemError(f"Cannot create directory {dir_path}: {e}")

    async def file_exists_async(self, file_path: Union[str, Path]) -> bool:
        """
        Check if file exists asynchronously.

        Args:
            file_path: Path to check

        Returns:
            True if file exists
        """
        path_obj = Path(file_path)
        try:
            stat = await aiofiles.os.stat(path_obj)
            return stat is not None
        except (OSError, FileNotFoundError):
            return False

    async def get_file_size_async(self, file_path: Union[str, Path]) -> int:
        """
        Get file size asynchronously.

        Args:
            file_path: Path to file

        Returns:
            File size in bytes

        Raises:
            FileNotFoundError: If file doesn't exist
        """
        path_obj = Path(file_path)
        try:
            stat = await aiofiles.os.stat(path_obj)
            return stat.st_size
        except FileNotFoundError:
            raise FileNotFoundError(f"File not found: {path_obj}")

    async def remove_file_async(self, file_path: Union[str, Path]) -> None:
        """
        Remove file asynchronously.

        Args:
            file_path: Path to file to remove
        """
        path_obj = Path(file_path)
        try:
            await aiofiles.os.remove(path_obj)

            self.structured_logger.debug(
                f"Removed file: {path_obj}",
                LogContext(operation_type="file_removal", file_path=str(path_obj))
            )

        except FileNotFoundError:
            # File already doesn't exist - that's fine
            pass
        except Exception as e:
            self.structured_logger.error(
                f"Failed to remove file {path_obj}: {e}",
                LogContext(operation_type="file_removal", file_path=str(path_obj)),
                exc_info=True
            )
            raise FileSystemError(f"Cannot remove file {path_obj}: {e}")

    async def cleanup_partial_downloads(self, directory: Union[str, Path],
                                      patterns: Optional[List[str]] = None) -> List[Path]:
        """
        Clean up partial download files.

        Args:
            directory: Directory to scan for partial files
            patterns: File patterns to match (default: common partial file extensions)

        Returns:
            List of cleaned up file paths
        """
        if patterns is None:
            patterns = ['*.part', '*.tmp', '*.temp', '*.crdownload', '*.partial']

        dir_path = Path(directory)
        cleaned_files = []

        if not dir_path.exists():
            return cleaned_files

        try:
            for pattern in patterns:
                for file_path in dir_path.glob(pattern):
                    try:
                        await self.remove_file_async(file_path)
                        cleaned_files.append(file_path)

                        self.structured_logger.info(
                            f"Cleaned up partial file: {file_path}",
                            LogContext(operation_type="partial_cleanup", file_path=str(file_path))
                        )

                    except Exception as e:
                        self.structured_logger.warning(
                            f"Could not clean up {file_path}: {e}",
                            LogContext(operation_type="partial_cleanup", file_path=str(file_path))
                        )

            if cleaned_files:
                self.structured_logger.info(
                    f"Cleaned up {len(cleaned_files)} partial download files",
                    LogContext(operation_type="partial_cleanup", file_path=str(dir_path))
                )

            return cleaned_files

        except Exception as e:
            self.structured_logger.error(
                f"Error during partial file cleanup in {dir_path}: {e}",
                LogContext(operation_type="partial_cleanup", file_path=str(dir_path)),
                exc_info=True
            )
            raise FileSystemError(f"Cleanup failed in {dir_path}: {e}")

    async def get_directory_size_async(self, directory: Union[str, Path]) -> int:
        """
        Calculate total size of directory contents.

        Args:
            directory: Directory to calculate size for

        Returns:
            Total size in bytes
        """
        dir_path = Path(directory)
        total_size = 0

        if not dir_path.exists():
            return 0

        try:
            for file_path in dir_path.rglob('*'):
                if file_path.is_file():
                    try:
                        size = await self.get_file_size_async(file_path)
                        total_size += size
                    except (FileNotFoundError, PermissionError):
                        # Skip files we can't access
                        continue

            return total_size

        except Exception as e:
            self.structured_logger.error(
                f"Error calculating directory size for {dir_path}: {e}",
                LogContext(operation_type="directory_size", file_path=str(dir_path)),
                exc_info=True
            )
            raise FileSystemError(f"Cannot calculate size of {dir_path}: {e}")

    async def monitor_disk_space_during_downloads(self, directory: Union[str, Path],
                                                check_interval: float = 30.0,
                                                min_free_percentage: float = 5.0) -> None:
        """
        Monitor disk space during downloads and warn if space gets low.

        Args:
            directory: Directory to monitor
            check_interval: Check interval in seconds
            min_free_percentage: Minimum free space percentage before warning
        """
        dir_path = Path(directory)

        while True:
            try:
                disk_info = await self.get_disk_space_info(dir_path)

                if disk_info.free_percentage < min_free_percentage:
                    self.structured_logger.warning(
                        f"Low disk space warning: {disk_info.free_gb:.2f}GB ({disk_info.free_percentage:.1f}%) remaining",
                        LogContext(
                            operation_type="disk_space_monitor",
                            file_path=str(dir_path),
                            error_code="LOW_DISK_SPACE"
                        ),
                        extra={
                            'free_gb': disk_info.free_gb,
                            'free_percentage': disk_info.free_percentage,
                            'threshold_percentage': min_free_percentage
                        }
                    )

                await asyncio.sleep(check_interval)

            except asyncio.CancelledError:
                self.structured_logger.debug("Disk space monitoring cancelled")
                break
            except Exception as e:
                self.structured_logger.error(
                    f"Error in disk space monitoring: {e}",
                    LogContext(operation_type="disk_space_monitor", file_path=str(dir_path)),
                    exc_info=True
                )
                await asyncio.sleep(check_interval)


class FileSystemError(Exception):
    """Base exception for file system errors."""
    pass


class InsufficientDiskSpaceError(FileSystemError):
    """Exception raised when insufficient disk space is available."""
    pass


class FileOperationError(FileSystemError):
    """Exception raised for file operation failures."""
    pass
"""Structured JSON logging module for video downloader.

Provides structured JSON logging for better log analysis and monitoring.
Includes contextual information for all operations with proper error handling.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Union
from pathlib import Path
from dataclasses import dataclass, asdict
from enum import Enum


class LogLevel(Enum):
    """Log level enumeration."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class LogContext:
    """Structured logging context."""
    session_id: Optional[str] = None
    operation_type: Optional[str] = None
    operation_id: Optional[str] = None
    url: Optional[str] = None
    file_path: Optional[str] = None
    video_count: Optional[int] = None
    page_count: Optional[int] = None
    error_code: Optional[str] = None
    duration_ms: Optional[float] = None
    file_size_bytes: Optional[int] = None
    retry_count: Optional[int] = None


class StructuredJSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured JSON."""
        # Base log entry
        log_entry = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }

        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__ if record.exc_info[0] else None,
                'message': str(record.exc_info[1]) if record.exc_info[1] else None,
                'traceback': self.formatException(record.exc_info)
            }

        # Add structured context if available
        if hasattr(record, 'context') and record.context:
            if isinstance(record.context, LogContext):
                context_dict = {k: v for k, v in asdict(record.context).items() if v is not None}
                log_entry['context'] = context_dict
            elif isinstance(record.context, dict):
                log_entry['context'] = record.context

        # Add extra fields
        extra_fields = {}
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'levelname', 'levelno', 'pathname',
                          'filename', 'module', 'lineno', 'funcName', 'created',
                          'msecs', 'relativeCreated', 'thread', 'threadName',
                          'processName', 'process', 'message', 'exc_info',
                          'exc_text', 'stack_info', 'context']:
                extra_fields[key] = value

        if extra_fields:
            log_entry['extra'] = extra_fields

        return json.dumps(log_entry, ensure_ascii=False, separators=(',', ':'))


class StructuredLogger:
    """
    Structured JSON logger with contextual information.

    Provides methods for logging with structured context for better
    observability and debugging capabilities.
    """

    def __init__(self, name: str, session_id: Optional[str] = None):
        """
        Initialize structured logger.

        Args:
            name: Logger name
            session_id: Optional session ID for context
        """
        self.logger = logging.getLogger(name)
        self.session_id = session_id
        self._default_context = LogContext(session_id=session_id)

    def _log_with_context(self, level: LogLevel, message: str,
                         context: Optional[Union[LogContext, Dict[str, Any]]] = None,
                         **kwargs) -> None:
        """
        Log message with structured context.

        Args:
            level: Log level
            message: Log message
            context: Optional context information
            **kwargs: Additional fields
        """
        # Merge default context with provided context
        final_context = LogContext(session_id=self.session_id)

        if isinstance(context, LogContext):
            # Update with provided context
            for field_name, field_value in asdict(context).items():
                if field_value is not None:
                    setattr(final_context, field_name, field_value)
        elif isinstance(context, dict):
            final_context = context

        # Get logger level
        logger_level = getattr(logging, level.value)

        # Create log record with context
        if self.logger.isEnabledFor(logger_level):
            extra = {'context': final_context}
            extra.update(kwargs)
            self.logger.log(logger_level, message, extra=extra)

    def debug(self, message: str, context: Optional[Union[LogContext, Dict[str, Any]]] = None, **kwargs) -> None:
        """Log debug message with context."""
        self._log_with_context(LogLevel.DEBUG, message, context, **kwargs)

    def info(self, message: str, context: Optional[Union[LogContext, Dict[str, Any]]] = None, **kwargs) -> None:
        """Log info message with context."""
        self._log_with_context(LogLevel.INFO, message, context, **kwargs)

    def warning(self, message: str, context: Optional[Union[LogContext, Dict[str, Any]]] = None, **kwargs) -> None:
        """Log warning message with context."""
        self._log_with_context(LogLevel.WARNING, message, context, **kwargs)

    def error(self, message: str, context: Optional[Union[LogContext, Dict[str, Any]]] = None,
             exc_info: bool = False, **kwargs) -> None:
        """Log error message with context."""
        if exc_info:
            kwargs['exc_info'] = True
        self._log_with_context(LogLevel.ERROR, message, context, **kwargs)

    def critical(self, message: str, context: Optional[Union[LogContext, Dict[str, Any]]] = None,
                exc_info: bool = False, **kwargs) -> None:
        """Log critical message with context."""
        if exc_info:
            kwargs['exc_info'] = True
        self._log_with_context(LogLevel.CRITICAL, message, context, **kwargs)

    def log_operation_start(self, operation_type: str, operation_id: str, **kwargs) -> None:
        """Log the start of an operation."""
        context = LogContext(
            operation_type=operation_type,
            operation_id=operation_id,
            **kwargs
        )
        self.info(f"Starting {operation_type} operation", context)

    def log_operation_complete(self, operation_type: str, operation_id: str,
                              duration_ms: Optional[float] = None, **kwargs) -> None:
        """Log the completion of an operation."""
        context = LogContext(
            operation_type=operation_type,
            operation_id=operation_id,
            duration_ms=duration_ms,
            **kwargs
        )
        self.info(f"Completed {operation_type} operation", context)

    def log_operation_error(self, operation_type: str, operation_id: str, error: str,
                           error_code: Optional[str] = None, **kwargs) -> None:
        """Log an operation error."""
        context = LogContext(
            operation_type=operation_type,
            operation_id=operation_id,
            error_code=error_code,
            **kwargs
        )
        self.error(f"Error in {operation_type} operation: {error}", context, exc_info=True)

    def log_video_download_start(self, url: str, operation_id: str, file_path: Optional[str] = None) -> None:
        """Log the start of a video download."""
        context = LogContext(
            operation_type="video_download",
            operation_id=operation_id,
            url=url,
            file_path=file_path
        )
        self.info("Starting video download", context)

    def log_video_download_complete(self, url: str, operation_id: str, file_path: str,
                                   file_size_bytes: Optional[int] = None, duration_ms: Optional[float] = None) -> None:
        """Log successful video download completion."""
        context = LogContext(
            operation_type="video_download",
            operation_id=operation_id,
            url=url,
            file_path=file_path,
            file_size_bytes=file_size_bytes,
            duration_ms=duration_ms
        )
        self.info("Video download completed successfully", context)

    def log_video_download_error(self, url: str, operation_id: str, error: str,
                                error_code: Optional[str] = None, retry_count: Optional[int] = None) -> None:
        """Log video download error."""
        context = LogContext(
            operation_type="video_download",
            operation_id=operation_id,
            url=url,
            error_code=error_code,
            retry_count=retry_count
        )
        self.error(f"Video download failed: {error}", context)

    def log_crawl_page(self, url: str, operation_id: str, video_count: Optional[int] = None,
                      duration_ms: Optional[float] = None) -> None:
        """Log page crawling result."""
        context = LogContext(
            operation_type="page_crawl",
            operation_id=operation_id,
            url=url,
            video_count=video_count,
            duration_ms=duration_ms
        )
        self.info("Page crawled successfully", context)

    def log_crawl_error(self, url: str, operation_id: str, error: str, error_code: Optional[str] = None) -> None:
        """Log page crawling error."""
        context = LogContext(
            operation_type="page_crawl",
            operation_id=operation_id,
            url=url,
            error_code=error_code
        )
        self.error(f"Page crawl failed: {error}", context)

    def log_manifest_generation(self, file_path: str, video_count: int, format: str) -> None:
        """Log manifest generation."""
        context = LogContext(
            operation_type="manifest_generation",
            file_path=file_path,
            video_count=video_count
        )
        self.info(f"Generated {format} manifest with {video_count} videos", context)

    def log_session_summary(self, pages_crawled: int, videos_discovered: int,
                           videos_downloaded: int, videos_failed: int, duration_ms: float) -> None:
        """Log session summary statistics."""
        context = LogContext(
            operation_type="session_summary",
            page_count=pages_crawled,
            video_count=videos_discovered,
            duration_ms=duration_ms
        )
        self.info("Session completed", context, extra={
            'videos_downloaded': videos_downloaded,
            'videos_failed': videos_failed,
            'success_rate': (videos_downloaded / max(1, videos_discovered)) * 100
        })


def setup_structured_logging(log_file: Optional[Path] = None,
                            console_format: str = "structured",
                            level: str = "INFO",
                            session_id: Optional[str] = None) -> StructuredLogger:
    """
    Set up structured JSON logging.

    Args:
        log_file: Optional file path for log output
        console_format: Format for console output ("structured" or "human")
        level: Logging level
        session_id: Session ID for context

    Returns:
        Configured StructuredLogger instance
    """
    # Clear existing handlers
    root_logger = logging.getLogger()
    root_logger.handlers.clear()

    # Set level
    log_level = getattr(logging, level.upper())
    root_logger.setLevel(log_level)

    # Console handler
    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(log_level)

    if console_format == "structured":
        console_handler.setFormatter(StructuredJSONFormatter())
    else:
        # Human-readable format
        human_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(human_formatter)

    root_logger.addHandler(console_handler)

    # File handler if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(log_level)
        file_handler.setFormatter(StructuredJSONFormatter())
        root_logger.addHandler(file_handler)

    # Return structured logger
    return StructuredLogger("video_downloader", session_id)


class LoggingError(Exception):
    """Base exception for logging errors."""
    pass


class LoggingConfigError(LoggingError):
    """Exception for logging configuration errors."""
    pass
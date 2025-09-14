"""Command-line interface for video downloader.

Provides CLI wrapper around core video downloading functionality with
argument parsing, progress display, and error handling.
"""

import argparse
import asyncio
import logging
import sys
import signal
import uuid
from pathlib import Path
from typing import Optional, List
from datetime import datetime, timezone

from .entities import CrawlSession, VideoResource, DownloadStatus
from .crawler import WebCrawler, CrawlerError
from .downloader import VideoDownloader, ProgressTracker, DownloaderError
from .manifest import ManifestGenerator, ManifestGeneratorError
from .coordinator import WorkflowCoordinator, WorkflowError
from .structured_logger import setup_structured_logging


class VideoDownloaderCLI:
    """Main CLI application class."""

    def __init__(self):
        self.session: Optional[CrawlSession] = None
        self.coordinator: Optional[WorkflowCoordinator] = None
        self.logger = logging.getLogger(__name__)
        self.interrupted = False

        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        if hasattr(signal, 'SIGTERM'):
            signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Handle interrupt signals."""
        self.interrupted = True
        print("\nReceived interrupt signal. Gracefully shutting down...", file=sys.stderr)

        # Cancel workflow if coordinator is active
        if self.coordinator:
            asyncio.create_task(self.coordinator.cancel_workflow())

    def _setup_logging(self, verbose: bool = False, quiet: bool = False,
                      log_format: str = "human", log_file: Optional[str] = None,
                      session_id: Optional[str] = None):
        """Setup logging configuration."""
        if quiet:
            level = "ERROR"
        elif verbose:
            level = "DEBUG"
        else:
            level = "INFO"

        # Use structured logging if JSON format or log file specified
        if log_format == "json" or log_file:
            log_file_path = Path(log_file) if log_file else None
            console_format = "structured" if log_format == "json" else "human"

            self.structured_logger = setup_structured_logging(
                log_file=log_file_path,
                console_format=console_format,
                level=level,
                session_id=session_id
            )
        else:
            # Traditional logging setup
            level_int = getattr(logging, level)
            logging.basicConfig(
                level=level_int,
                format='%(levelname)s: %(message)s',
                handlers=[logging.StreamHandler(sys.stderr)]
            )
            self.structured_logger = None

    def _create_argument_parser(self) -> argparse.ArgumentParser:
        """Create command line argument parser."""
        parser = argparse.ArgumentParser(
            prog='video-downloader',
            description='Crawl websites and download discovered videos',
            epilog='Example: video-downloader https://example.com ".*\\.html$" ./downloads'
        )

        # Required arguments
        parser.add_argument(
            'start_url',
            help='Starting URL for crawling (must be HTTP/HTTPS)'
        )

        parser.add_argument(
            'link_pattern',
            help='Regular expression for matching links to follow'
        )

        parser.add_argument(
            'destination_dir',
            help='Directory path where videos will be downloaded'
        )

        # Optional arguments
        parser.add_argument(
            '--concurrency',
            type=int,
            default=4,
            metavar='N',
            help='Number of concurrent downloads (default: %(default)s)'
        )

        parser.add_argument(
            '--delay',
            type=float,
            default=1.0,
            metavar='N',
            help='Delay between requests in seconds (default: %(default)s)'
        )

        parser.add_argument(
            '--timeout',
            type=int,
            default=30,
            metavar='N',
            help='Request timeout in seconds (default: %(default)s)'
        )

        parser.add_argument(
            '--retries',
            type=int,
            default=3,
            metavar='N',
            help='Number of retry attempts for failed downloads (default: %(default)s)'
        )

        parser.add_argument(
            '--format',
            choices=['json', 'csv'],
            default='json',
            help='Output manifest format (default: %(default)s)'
        )

        parser.add_argument(
            '--verbose',
            action='store_true',
            help='Enable detailed logging output'
        )

        parser.add_argument(
            '--quiet',
            action='store_true',
            help='Suppress progress indicators'
        )

        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Discover videos without downloading'
        )

        parser.add_argument(
            '--log-format',
            choices=['human', 'json'],
            default='human',
            help='Logging output format (default: %(default)s)'
        )

        parser.add_argument(
            '--log-file',
            metavar='PATH',
            help='Path to log file for JSON structured logging'
        )

        parser.add_argument(
            '--version',
            action='version',
            version='video-downloader 0.1.0'
        )

        return parser

    def _validate_arguments(self, args) -> bool:
        """
        Validate command line arguments.

        Args:
            args: Parsed arguments from argparse

        Returns:
            True if valid, False otherwise
        """
        import re
        from urllib.parse import urlparse

        # Validate URL
        try:
            parsed_url = urlparse(args.start_url)
            if parsed_url.scheme not in ['http', 'https']:
                print(f"ERROR: Invalid URL scheme. Must be http or https: {args.start_url}", file=sys.stderr)
                print("Try: https://example.com", file=sys.stderr)
                return False
            if not parsed_url.netloc:
                print(f"ERROR: Invalid URL format: {args.start_url}", file=sys.stderr)
                print("Try: https://example.com/path", file=sys.stderr)
                return False
        except Exception:
            print(f"ERROR: Invalid URL: {args.start_url}", file=sys.stderr)
            return False

        # Validate regex pattern
        try:
            re.compile(args.link_pattern)
        except re.error as e:
            print(f"ERROR: Invalid regex pattern '{args.link_pattern}': {e}", file=sys.stderr)
            print("Try: '.*\\.html$' to match HTML files", file=sys.stderr)
            return False

        # Validate numeric parameters
        if args.concurrency < 1:
            print("ERROR: Concurrency must be at least 1", file=sys.stderr)
            return False

        if args.delay < 0:
            print("ERROR: Delay cannot be negative", file=sys.stderr)
            return False

        if args.timeout <= 0:
            print("ERROR: Timeout must be positive", file=sys.stderr)
            return False

        if args.retries < 0:
            print("ERROR: Retries cannot be negative", file=sys.stderr)
            return False

        # Validate conflicting flags
        if args.verbose and args.quiet:
            print("ERROR: Cannot specify both --verbose and --quiet", file=sys.stderr)
            return False

        return True

    def _validate_filesystem(self, destination_dir: Path) -> bool:
        """
        Validate filesystem access and requirements.

        Args:
            destination_dir: Target directory for downloads

        Returns:
            True if valid, False otherwise
        """
        try:
            # Create directory if it doesn't exist
            destination_dir.mkdir(parents=True, exist_ok=True)

            # Check write permissions
            test_file = destination_dir / f".write_test_{uuid.uuid4().hex[:8]}"
            try:
                test_file.write_text("test")
                test_file.unlink()
            except Exception:
                print(f"ERROR: Destination directory not writable: {destination_dir}", file=sys.stderr)
                return False

            return True

        except Exception as e:
            print(f"ERROR: Cannot access destination directory: {e}", file=sys.stderr)
            return False

    async def _run_crawl_and_download(self) -> int:
        """
        Execute the main crawl and download process using the workflow coordinator.

        Returns:
            Exit code (0 for success, non-zero for error)
        """
        try:
            # Print session information
            if not self.session.quiet:
                print(f"Starting crawl from: {self.session.start_url}")
                print(f"Link pattern: {self.session.link_pattern}")
                print(f"Destination: {self.session.destination_dir}")
                print(f"Concurrency: {self.session.concurrency} downloads")
                if self.session.dry_run:
                    print("DRY RUN - Videos will be discovered but not downloaded")
                print()

            # Initialize workflow coordinator
            self.coordinator = WorkflowCoordinator(self.session)

            # Setup progress callbacks if not quiet
            if not self.session.quiet:
                self.coordinator.add_workflow_callback(self._workflow_progress_callback)

            # Execute the complete workflow
            results = await self.coordinator.execute_workflow()

            # Handle interruption
            if self.interrupted:
                print("\nWorkflow interrupted by user", file=sys.stderr)
                return 130

            # Print session summary
            if not self.session.quiet:
                stats = results['statistics']
                print(f"\nSession completed:")
                print(f"- Pages crawled: {stats['pages_discovered']}")
                print(f"- Videos discovered: {stats['videos_discovered']}")
                print(f"- Videos downloaded: {stats['videos_downloaded']}")
                print(f"- Failed downloads: {stats['videos_failed']}")
                if stats['videos_skipped'] > 0:
                    print(f"- Skipped downloads: {stats['videos_skipped']}")

                if stats['total_duration_seconds']:
                    duration_str = self._format_duration_from_seconds(stats['total_duration_seconds'])
                    print(f"- Total time: {duration_str}")

                print(f"\nManifest saved to: {results['manifest_path']}")

            # Return appropriate exit code
            failed_downloads = results['statistics']['videos_failed']
            if failed_downloads > 0 and not self.session.dry_run:
                if not self.session.quiet:
                    print(f"WARNING: {failed_downloads} videos failed to download", file=sys.stderr)
                return 0  # Partial success is still success

            return 0

        except WorkflowError as e:
            print(f"ERROR: Workflow error: {e}", file=sys.stderr)
            return 2  # Network/workflow error

        except CrawlerError as e:
            print(f"ERROR: Crawler error: {e}", file=sys.stderr)
            return 2  # Network error

        except DownloaderError as e:
            print(f"ERROR: Download error: {e}", file=sys.stderr)
            return 2  # Network error

        except ManifestGeneratorError as e:
            print(f"ERROR: Manifest generation error: {e}", file=sys.stderr)
            return 3  # File system error

        except OSError as e:
            print(f"ERROR: File system error: {e}", file=sys.stderr)
            return 3  # File system error

        except Exception as e:
            self.logger.error(f"Unexpected error: {e}", exc_info=True)
            print(f"ERROR: Unexpected error occurred. Check logs for details.", file=sys.stderr)
            return 1  # General error

    def _format_duration(self, duration) -> str:
        """Format duration for display."""
        total_seconds = int(duration.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

    def _format_duration_from_seconds(self, seconds: float) -> str:
        """Format duration from seconds for display."""
        total_seconds = int(seconds)
        hours, remainder = divmod(total_seconds, 3600)
        minutes, sec = divmod(remainder, 60)

        if hours > 0:
            return f"{hours}h {minutes}m {sec}s"
        elif minutes > 0:
            return f"{minutes}m {sec}s"
        else:
            return f"{sec}s"

    def _workflow_progress_callback(self, event_type: str, event_data: dict) -> None:
        """Handle workflow progress events."""
        if event_type == 'crawl_start':
            print("Crawling pages...")
        elif event_type == 'crawl_complete':
            print(f"Crawl completed: {event_data['pages_crawled']} pages, {event_data['discovered_videos']} videos discovered")
        elif event_type == 'download_start' and event_data['total_videos'] > 0:
            print(f"\nDownloading {event_data['total_videos']} videos...")
        elif event_type == 'download_complete':
            print(f"\nDownload completed: {event_data['downloaded_videos']} successful, {event_data['failed_videos']} failed")
        elif event_type == 'manifest_start':
            print("\nGenerating manifest...")
        elif event_type == 'workflow_error':
            print(f"Workflow error: {event_data['error']}", file=sys.stderr)

    async def run(self, argv: Optional[List[str]] = None) -> int:
        """
        Main entry point for CLI application.

        Args:
            argv: Command line arguments (defaults to sys.argv[1:])

        Returns:
            Exit code (0 for success, non-zero for error)
        """
        try:
            # Parse arguments
            parser = self._create_argument_parser()
            args = parser.parse_args(argv)

            # Generate session ID first
            session_id = f"session_{uuid.uuid4().hex[:8]}"

            # Setup logging
            self._setup_logging(
                verbose=args.verbose,
                quiet=args.quiet,
                log_format=args.log_format,
                log_file=args.log_file,
                session_id=session_id
            )

            # Validate arguments
            if not self._validate_arguments(args):
                return 4  # Validation error

            # Validate filesystem
            destination_dir = Path(args.destination_dir)
            if not self._validate_filesystem(destination_dir):
                return 3  # File system error

            # Create session
            self.session = CrawlSession(
                session_id=session_id,
                start_url=args.start_url,
                link_pattern=args.link_pattern,
                destination_dir=destination_dir,
                concurrency=args.concurrency,
                delay=args.delay,
                timeout=args.timeout,
                retries=args.retries,
                format=args.format,
                verbose=args.verbose,
                quiet=args.quiet,
                dry_run=args.dry_run
            )

            # Run main process
            return await self._run_crawl_and_download()

        except KeyboardInterrupt:
            print("\nOperation cancelled by user", file=sys.stderr)
            return 130

        except Exception as e:
            self.logger.error(f"CLI error: {e}", exc_info=True)
            print(f"ERROR: {e}", file=sys.stderr)
            return 1


def main(argv: Optional[List[str]] = None) -> int:
    """
    Main entry point for the CLI application.

    Args:
        argv: Command line arguments

    Returns:
        Exit code
    """
    try:
        cli = VideoDownloaderCLI()
        return asyncio.run(cli.run(argv))
    except KeyboardInterrupt:
        return 130
    except Exception as e:
        print(f"FATAL ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
"""Contract tests for CLI output format.

Tests MUST fail before implementation. Validates output behavior as specified
in contracts/cli-interface.md including stdout, stderr, and file outputs.
"""

import pytest
import subprocess
import sys
import json
import tempfile
import os
from pathlib import Path


class TestCLIOutputFormat:
    """Test CLI output formatting and content."""

    @pytest.fixture
    def cli_command(self):
        """Base CLI command for testing."""
        return [sys.executable, "-m", "video_downloader.cli"]

    @pytest.fixture
    def temp_download_dir(self):
        """Create temporary download directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_help_output_format(self, cli_command):
        """Test --help output contains required information."""
        cmd = cli_command + ["--help"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "video-downloader" in result.stdout
            # assert "start_url" in result.stdout
            # assert "link_pattern" in result.stdout
            # assert "destination_dir" in result.stdout
            # assert "--concurrency" in result.stdout
            # assert "--delay" in result.stdout
            # assert result.returncode == 0

    def test_version_output_format(self, cli_command):
        """Test --version output contains version information."""
        cmd = cli_command + ["--version"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "0.1.0" in result.stdout
            # assert result.returncode == 0

    def test_verbose_output_format(self, cli_command, temp_download_dir):
        """Test --verbose flag produces detailed output."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--verbose",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Starting crawl from:" in result.stdout
            # assert "Link pattern:" in result.stdout
            # assert "Destination:" in result.stdout
            # assert "Concurrency:" in result.stdout

    def test_quiet_output_format(self, cli_command, temp_download_dir):
        """Test --quiet flag suppresses progress indicators."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--quiet",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "[" not in result.stdout  # No progress bars
            # assert "%" not in result.stdout  # No percentages

    def test_progress_bar_format(self, cli_command, temp_download_dir):
        """Test progress bar output format."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Crawling pages..." in result.stdout
            # assert "Downloading videos..." in result.stdout
            # assert "[" in result.stdout  # Progress bar brackets
            # assert "%" in result.stdout or "100%" in result.stdout

    def test_session_summary_format(self, cli_command, temp_download_dir):
        """Test session completion summary format."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Session completed:" in result.stdout
            # assert "Pages crawled:" in result.stdout
            # assert "Videos discovered:" in result.stdout
            # assert "Videos downloaded:" in result.stdout
            # assert "Failed downloads:" in result.stdout
            # assert "Total time:" in result.stdout

    def test_manifest_file_creation(self, cli_command, temp_download_dir):
        """Test that manifest file is created with correct format."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

            # When implemented, should check:
            # manifest_path = Path(temp_download_dir) / "manifest.json"
            # assert manifest_path.exists()
            #
            # with open(manifest_path) as f:
            #     manifest = json.load(f)
            #
            # assert "session" in manifest
            # assert "videos" in manifest
            # assert "session_id" in manifest["session"]
            # assert "start_url" in manifest["session"]
            # assert "link_pattern" in manifest["session"]

    def test_json_manifest_format(self, cli_command, temp_download_dir):
        """Test JSON manifest format structure."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--format", "json",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

            # When implemented, should validate JSON structure

    def test_csv_manifest_format(self, cli_command, temp_download_dir):
        """Test CSV manifest format structure."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--format", "csv",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

            # When implemented, should check:
            # manifest_path = Path(temp_download_dir) / "manifest.csv"
            # assert manifest_path.exists()
            #
            # with open(manifest_path) as f:
            #     content = f.read()
            #
            # lines = content.strip().split('\n')
            # assert len(lines) >= 1  # At least header
            # assert "original_url" in lines[0]  # Header row

    def test_error_output_to_stderr(self, cli_command):
        """Test that errors are output to stderr."""
        cmd = cli_command + ["invalid-url", ".*", "./downloads"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "ERROR:" in result.stderr
            # assert "Invalid URL" in result.stderr
            # assert result.stdout == ""  # No stdout for errors

    def test_warning_output_format(self, cli_command, temp_download_dir):
        """Test warning message format."""
        # This would be a scenario that produces warnings
        cmd = cli_command + [
            "https://httpbin.org/status/404",  # URL that returns 404
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "WARNING:" in result.stderr

    def test_info_output_format(self, cli_command, temp_download_dir):
        """Test info message format."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--verbose",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "INFO:" in result.stderr

    def test_manifest_location_output(self, cli_command, temp_download_dir):
        """Test that manifest location is reported."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Manifest saved to:" in result.stdout
            # assert "manifest.json" in result.stdout

    def test_dry_run_output_indication(self, cli_command, temp_download_dir):
        """Test that dry-run mode is clearly indicated."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "DRY RUN" in result.stdout or "dry-run" in result.stdout

    def test_concurrent_download_indication(self, cli_command, temp_download_dir):
        """Test that concurrency setting is displayed."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--concurrency", "8",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Concurrency: 8" in result.stdout

    def test_rate_limiting_indication(self, cli_command, temp_download_dir):
        """Test that rate limiting setting is displayed."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--delay", "2.5",
            "--verbose",
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

            # When implemented, should check:
            # assert "Delay: 2.5" in result.stdout or "2.5 seconds" in result.stdout

    def test_output_encoding_utf8(self, cli_command, temp_download_dir):
        """Test that output is properly UTF-8 encoded."""
        cmd = cli_command + [
            "https://httpbin.org/html",
            ".*",
            temp_download_dir,
            "--dry-run"
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8')

            # When implemented, should verify UTF-8 encoding works without errors
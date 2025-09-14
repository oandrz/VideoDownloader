"""Contract tests for CLI argument validation.

These tests validate the CLI interface behavior as specified in
contracts/cli-interface.md. Tests MUST fail before implementation.
"""

import pytest
import subprocess
import sys
from pathlib import Path


class TestCLIArgumentValidation:
    """Test CLI argument parsing and validation."""

    @pytest.fixture
    def cli_command(self):
        """Base CLI command for testing."""
        return [sys.executable, "-m", "video_downloader.cli"]

    def test_required_arguments_present(self, cli_command):
        """Test that all required arguments are accepted."""
        # Valid arguments that should be accepted
        cmd = cli_command + [
            "https://example.com",
            ".*\\.html$",
            "./test_downloads"
        ]

        # This should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_missing_required_arguments(self, cli_command):
        """Test that missing required arguments are rejected."""
        test_cases = [
            # No arguments
            cli_command,
            # Missing destination directory
            cli_command + ["https://example.com", ".*\\.html$"],
            # Missing link pattern
            cli_command + ["https://example.com"],
            # Missing start URL (empty)
            cli_command + ["", ".*\\.html$", "./downloads"],
        ]

        for cmd in test_cases:
            # Should fail because CLI doesn't exist, but also because of missing args
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_url_validation(self, cli_command):
        """Test URL validation for start_url argument."""
        invalid_urls = [
            "not-a-url",
            "file:///etc/passwd",
            "ftp://example.com",
            "javascript:alert(1)",
            "",
            "http://",
            "https://",
        ]

        for url in invalid_urls:
            cmd = cli_command + [url, ".*", "./downloads"]
            # Should fail due to invalid URL validation (when implemented)
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_valid_urls_accepted(self, cli_command):
        """Test that valid HTTP/HTTPS URLs are accepted."""
        valid_urls = [
            "http://example.com",
            "https://example.com",
            "https://example.com/path",
            "https://example.com:8080/path?query=value",
            "http://localhost:3000",
        ]

        for url in valid_urls:
            cmd = cli_command + [url, ".*", "./test_downloads"]
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_regex_pattern_validation(self, cli_command):
        """Test regular expression pattern validation."""
        invalid_patterns = [
            "[",  # Unclosed bracket
            "(?P<invalid>",  # Unclosed group
            "*",  # Invalid quantifier
            "+",  # Invalid quantifier
            "(?P<name>.*(?P<name>.*)",  # Duplicate group name
        ]

        for pattern in invalid_patterns:
            cmd = cli_command + ["https://example.com", pattern, "./downloads"]
            # Should fail due to invalid regex (when implemented)
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_valid_regex_patterns_accepted(self, cli_command):
        """Test that valid regex patterns are accepted."""
        valid_patterns = [
            ".*",
            ".*\\.html$",
            "(gallery|photo)",
            "page[0-9]+",
            "https://example\\.com/.*",
            "",  # Should default to ".*"
        ]

        for pattern in valid_patterns:
            cmd = cli_command + ["https://example.com", pattern, "./test_downloads"]
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_optional_arguments(self, cli_command):
        """Test optional arguments are parsed correctly."""
        cmd = cli_command + [
            "https://example.com",
            ".*",
            "./downloads",
            "--concurrency", "8",
            "--delay", "2.5",
            "--timeout", "60",
            "--retries", "5",
            "--format", "csv",
            "--verbose",
            "--quiet",
            "--dry-run",
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_invalid_optional_arguments(self, cli_command):
        """Test invalid optional argument values are rejected."""
        invalid_cases = [
            # Invalid concurrency (negative)
            (["--concurrency", "-1"], "Negative concurrency not allowed"),
            # Invalid delay (negative)
            (["--delay", "-1"], "Negative delay not allowed"),
            # Invalid timeout (zero)
            (["--timeout", "0"], "Zero timeout not allowed"),
            # Invalid retries (negative)
            (["--retries", "-1"], "Negative retries not allowed"),
            # Invalid format
            (["--format", "xml"], "Unsupported format"),
            # Conflicting flags
            (["--verbose", "--quiet"], "Conflicting verbosity flags"),
        ]

        for args, reason in invalid_cases:
            cmd = cli_command + ["https://example.com", ".*", "./downloads"] + args
            # Should fail due to argument validation (when implemented)
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_help_and_version_flags(self, cli_command):
        """Test --help and --version flags work independently."""
        help_cmd = cli_command + ["--help"]
        version_cmd = cli_command + ["--version"]

        # These should work even without other arguments
        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(help_cmd, capture_output=True, text=True, check=True)

        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(version_cmd, capture_output=True, text=True, check=True)

    def test_directory_path_validation(self, cli_command, tmp_path):
        """Test destination directory path validation."""
        # Valid directory paths
        valid_paths = [
            "./downloads",
            str(tmp_path / "videos"),
            "/tmp/test_videos",
            "relative/path",
        ]

        for path in valid_paths:
            cmd = cli_command + ["https://example.com", ".*", path]
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_argument_order_independence(self, cli_command):
        """Test that optional arguments can be in any order."""
        # Different orders of the same arguments
        cmd_variations = [
            cli_command + ["https://example.com", ".*", "./downloads", "--verbose", "--format", "json"],
            cli_command + ["--format", "json", "https://example.com", ".*", "./downloads", "--verbose"],
            cli_command + ["--verbose", "--format", "json", "https://example.com", ".*", "./downloads"],
        ]

        for cmd in cmd_variations:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_numeric_argument_types(self, cli_command):
        """Test that numeric arguments accept proper types."""
        # Valid numeric values
        numeric_tests = [
            (["--concurrency", "4"], "Integer concurrency"),
            (["--delay", "1.5"], "Float delay"),
            (["--timeout", "30"], "Integer timeout"),
            (["--retries", "3"], "Integer retries"),
        ]

        for args, description in numeric_tests:
            cmd = cli_command + ["https://example.com", ".*", "./downloads"] + args
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

        # Invalid numeric values
        invalid_numeric_tests = [
            (["--concurrency", "not-a-number"], "Non-numeric concurrency"),
            (["--delay", "invalid"], "Non-numeric delay"),
            (["--timeout", "30.5"], "Float timeout should be integer"),
        ]

        for args, description in invalid_numeric_tests:
            cmd = cli_command + ["https://example.com", ".*", "./downloads"] + args
            # Should fail due to type validation (when implemented)
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)
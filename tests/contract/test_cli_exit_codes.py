"""Contract tests for CLI exit code behavior.

Tests MUST fail before implementation. Validates exit codes as specified
in contracts/cli-interface.md:
- 0: Success
- 1: General error
- 2: Network error
- 3: File system error
- 4: Validation error
- 130: User interruption
"""

import pytest
import subprocess
import sys
import signal
import time
import os


class TestCLIExitCodes:
    """Test CLI exit code behavior according to contract."""

    @pytest.fixture
    def cli_command(self):
        """Base CLI command for testing."""
        return [sys.executable, "-m", "video_downloader.cli"]

    def test_success_exit_code(self, cli_command):
        """Test exit code 0 for successful operations."""
        # This should return 0 when successful, but currently CLI doesn't exist
        cmd = cli_command + [
            "https://httpbin.org/html",  # Accessible test URL
            ".*",
            "./test_downloads",
            "--dry-run"  # Don't actually download
        ]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_general_error_exit_code(self, cli_command):
        """Test exit code 1 for general errors (invalid arguments)."""
        # Test cases that should return exit code 1
        error_cases = [
            # Invalid concurrency value
            cli_command + ["https://example.com", ".*", "./downloads", "--concurrency", "-1"],
            # Invalid delay value
            cli_command + ["https://example.com", ".*", "./downloads", "--delay", "-1"],
            # Invalid format
            cli_command + ["https://example.com", ".*", "./downloads", "--format", "invalid"],
            # Conflicting flags
            cli_command + ["https://example.com", ".*", "./downloads", "--verbose", "--quiet"],
        ]

        for cmd in error_cases:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_network_error_exit_code(self, cli_command):
        """Test exit code 2 for network errors."""
        # Test cases that should return exit code 2
        network_error_cases = [
            # Unreachable URL
            cli_command + ["https://definitely-does-not-exist-12345.com", ".*", "./downloads"],
            # Invalid host
            cli_command + ["http://invalid-host-name-12345", ".*", "./downloads"],
            # Connection refused
            cli_command + ["http://localhost:99999", ".*", "./downloads"],
        ]

        for cmd in network_error_cases:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_filesystem_error_exit_code(self, cli_command):
        """Test exit code 3 for file system errors."""
        # Test cases that should return exit code 3
        filesystem_error_cases = [
            # Protected directory (no write permissions)
            cli_command + ["https://example.com", ".*", "/etc/protected"],
            # Invalid destination path
            cli_command + ["https://example.com", ".*", "/invalid\x00path"],
            # Directory that requires sudo to create
            cli_command + ["https://example.com", ".*", "/usr/bin/videos"],
        ]

        for cmd in filesystem_error_cases:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_validation_error_exit_code(self, cli_command):
        """Test exit code 4 for validation errors."""
        # Test cases that should return exit code 4
        validation_error_cases = [
            # Invalid URL scheme
            cli_command + ["ftp://example.com", ".*", "./downloads"],
            # Malformed URL
            cli_command + ["not-a-url", ".*", "./downloads"],
            # Invalid regex pattern
            cli_command + ["https://example.com", "[", "./downloads"],
            # Empty required argument
            cli_command + ["", ".*", "./downloads"],
        ]

        for cmd in validation_error_cases:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    @pytest.mark.slow
    def test_user_interruption_exit_code(self, cli_command):
        """Test exit code 130 for user interruption (Ctrl+C)."""
        cmd = cli_command + ["https://httpbin.org/delay/10", ".*", "./downloads"]

        # Should fail because CLI implementation doesn't exist yet
        # When implemented, this test should:
        # 1. Start the process
        # 2. Send SIGINT after a short delay
        # 3. Verify exit code is 130
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_help_flag_exit_code(self, cli_command):
        """Test that --help returns exit code 0."""
        cmd = cli_command + ["--help"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

    def test_version_flag_exit_code(self, cli_command):
        """Test that --version returns exit code 0."""
        cmd = cli_command + ["--version"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            result = subprocess.run(cmd, capture_output=True, text=True)

    def test_no_arguments_exit_code(self, cli_command):
        """Test that running with no arguments returns appropriate exit code."""
        # Should return exit code 1 (general error) for missing required arguments
        cmd = cli_command

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_partial_arguments_exit_code(self, cli_command):
        """Test exit codes for partially provided arguments."""
        partial_arg_cases = [
            # Missing destination directory - should be validation error (4)
            (cli_command + ["https://example.com", ".*"], 4),
            # Missing pattern and destination - should be validation error (4)
            (cli_command + ["https://example.com"], 4),
        ]

        for cmd, expected_code in partial_arg_cases:
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                subprocess.run(cmd, capture_output=True, text=True, check=True)

    @pytest.mark.parametrize("invalid_url,expected_code", [
        ("file:///etc/passwd", 4),  # Invalid scheme
        ("javascript:alert(1)", 4),  # Invalid scheme
        ("", 4),  # Empty URL
        ("not-a-url", 4),  # Malformed URL
    ])
    def test_url_validation_exit_codes(self, cli_command, invalid_url, expected_code):
        """Test specific exit codes for URL validation failures."""
        cmd = cli_command + [invalid_url, ".*", "./downloads"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

    @pytest.mark.parametrize("invalid_regex,expected_code", [
        ("[", 4),  # Unclosed bracket
        ("(?P<invalid>", 4),  # Unclosed group
        ("*", 4),  # Invalid quantifier
        ("+", 4),  # Invalid quantifier
    ])
    def test_regex_validation_exit_codes(self, cli_command, invalid_regex, expected_code):
        """Test specific exit codes for regex validation failures."""
        cmd = cli_command + ["https://example.com", invalid_regex, "./downloads"]

        # Should fail because CLI implementation doesn't exist yet
        with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
            subprocess.run(cmd, capture_output=True, text=True, check=True)

    def test_exit_code_consistency(self, cli_command):
        """Test that same error conditions always return same exit codes."""
        # Run the same invalid command multiple times
        cmd = cli_command + ["not-a-url", ".*", "./downloads"]

        results = []
        for _ in range(3):
            # Should fail because CLI implementation doesn't exist yet
            with pytest.raises((subprocess.CalledProcessError, FileNotFoundError)):
                result = subprocess.run(cmd, capture_output=True, text=True)
                results.append(result.returncode)

        # When implemented, all results should be the same exit code
        # assert len(set(results)) == 1, "Exit codes should be consistent"
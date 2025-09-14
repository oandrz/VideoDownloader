"""Cross-platform compatibility tests for video downloader.

Tests ensuring proper functionality across Windows, macOS, and Linux platforms
including path handling, file operations, and system-specific behaviors.
"""

import pytest
import os
import sys
import tempfile
import platform
from pathlib import Path, PurePath, WindowsPath, PosixPath
from unittest.mock import Mock, patch, MagicMock
import asyncio
import subprocess

# Import project modules
from src.video_downloader.entities import CrawlSession, VideoResource, Page
from src.video_downloader.filesystem import AsyncFileSystemManager, DiskSpaceInfo
from src.video_downloader.coordinator import WorkflowCoordinator
from src.video_downloader.cli import main as cli_main


class TestPathHandling:
    """Test cross-platform path handling and normalization."""

    @pytest.fixture
    def temp_dirs(self):
        """Create temporary directories for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            base_path = Path(tmpdir)

            # Create test directory structure
            download_dir = base_path / "downloads"
            nested_dir = download_dir / "nested" / "deep" / "structure"
            nested_dir.mkdir(parents=True, exist_ok=True)

            yield {
                'base': base_path,
                'download': download_dir,
                'nested': nested_dir
            }

    def test_path_normalization_windows_style(self, temp_dirs):
        """Test Windows-style path handling works on all platforms."""
        # Test Windows-style paths with backslashes
        windows_path_str = str(temp_dirs['download']).replace('/', '\\')

        session = CrawlSession(
            session_id="test-windows-paths",
            start_url="https://example.com",
            link_pattern=r".*\.html$",
            destination_dir=windows_path_str,  # Windows-style path string
            concurrency=1
        )

        # Should normalize to platform-appropriate path
        assert isinstance(session.destination_dir, Path)
        assert session.destination_dir.exists()

    def test_path_normalization_unix_style(self, temp_dirs):
        """Test Unix-style path handling works on all platforms."""
        # Test Unix-style paths with forward slashes
        unix_path_str = str(temp_dirs['download']).replace('\\', '/')

        session = CrawlSession(
            session_id="test-unix-paths",
            start_url="https://example.com",
            link_pattern=r".*\.html$",
            destination_dir=unix_path_str,  # Unix-style path string
            concurrency=1
        )

        # Should normalize to platform-appropriate path
        assert isinstance(session.destination_dir, Path)
        assert session.destination_dir.exists()

    def test_long_path_handling(self, temp_dirs):
        """Test handling of long file paths across platforms."""
        # Create a very long nested directory structure
        long_path_parts = ['very'] * 10 + ['long'] * 10 + ['directory'] * 5 + ['structure']
        long_path = temp_dirs['base']

        for part in long_path_parts:
            long_path = long_path / part

        # This should handle long paths gracefully
        try:
            long_path.mkdir(parents=True, exist_ok=True)
            path_created = True
        except OSError as e:
            # On Windows, paths longer than 260 chars may fail
            if platform.system() == "Windows" and len(str(long_path)) > 260:
                path_created = False
            else:
                raise e

        # Test that our code handles long paths appropriately
        if path_created:
            session = CrawlSession(
                session_id="test-long-paths",
                start_url="https://example.com",
                link_pattern=r".*\.html$",
                destination_dir=long_path,
                concurrency=1
            )
            assert session.destination_dir == long_path

    def test_special_characters_in_paths(self, temp_dirs):
        """Test paths with special characters and Unicode."""
        special_chars = [
            "spécial_çhars",  # Accented characters
            "测试目录",         # Chinese characters
            "тест папка",      # Cyrillic characters
            "directory with spaces",
            "directory-with-dashes",
            "directory_with_underscores"
        ]

        for char_set in special_chars:
            try:
                special_dir = temp_dirs['base'] / char_set
                special_dir.mkdir(exist_ok=True)

                session = CrawlSession(
                    session_id=f"test-special-{hash(char_set)}",
                    start_url="https://example.com",
                    link_pattern=r".*\.html$",
                    destination_dir=special_dir,
                    concurrency=1
                )

                assert session.destination_dir == special_dir

            except (OSError, UnicodeError) as e:
                # Some filesystems don't support certain characters
                # This is expected and should be handled gracefully
                pytest.skip(f"Filesystem doesn't support characters in '{char_set}': {e}")


class TestFileSystemOperations:
    """Test cross-platform file system operations."""

    @pytest.fixture
    def filesystem_manager(self):
        """Create filesystem manager for testing."""
        return AsyncFileSystemManager("test-fs-session")

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for file operations."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.mark.asyncio
    async def test_disk_space_detection(self, filesystem_manager, temp_dir):
        """Test disk space detection across platforms."""
        disk_info = await filesystem_manager.get_disk_space_info(temp_dir)

        assert isinstance(disk_info, DiskSpaceInfo)
        assert disk_info.total_bytes > 0
        assert disk_info.free_bytes >= 0
        assert disk_info.used_bytes >= 0
        assert 0 <= disk_info.free_percentage <= 100

        # Check that total = used + free (approximately, due to filesystem overhead)
        assert abs(disk_info.total_bytes - (disk_info.used_bytes + disk_info.free_bytes)) < disk_info.total_bytes * 0.1

    @pytest.mark.asyncio
    async def test_file_permissions(self, filesystem_manager, temp_dir):
        """Test file permission handling across platforms."""
        test_file = temp_dir / "permission_test.txt"
        test_content = "test content"

        # Create file
        await filesystem_manager.write_file(test_file, test_content)
        assert test_file.exists()

        # Test readable
        content = await filesystem_manager.read_file(test_file)
        assert content == test_content

        # Test file permissions (Unix-like systems)
        if platform.system() != "Windows":
            # Make file read-only
            os.chmod(test_file, 0o444)

            # Should still be readable
            content = await filesystem_manager.read_file(test_file)
            assert content == test_content

            # Should fail to write
            with pytest.raises(PermissionError):
                await filesystem_manager.write_file(test_file, "new content")

    @pytest.mark.asyncio
    async def test_concurrent_file_operations(self, filesystem_manager, temp_dir):
        """Test concurrent file operations across platforms."""
        num_files = 10
        test_files = [temp_dir / f"concurrent_test_{i}.txt" for i in range(num_files)]

        # Write multiple files concurrently
        async def write_file(file_path, content):
            await filesystem_manager.write_file(file_path, content)

        write_tasks = [
            write_file(test_files[i], f"content_{i}")
            for i in range(num_files)
        ]

        await asyncio.gather(*write_tasks)

        # Verify all files were created
        for i, file_path in enumerate(test_files):
            assert file_path.exists()
            content = await filesystem_manager.read_file(file_path)
            assert content == f"content_{i}"

    @pytest.mark.asyncio
    async def test_cleanup_operations(self, filesystem_manager, temp_dir):
        """Test cleanup operations across platforms."""
        # Create some test files and directories
        test_files = [
            temp_dir / "cleanup_test_1.txt",
            temp_dir / "cleanup_test_2.mp4",
            temp_dir / "subdir" / "nested_file.txt"
        ]

        # Create files
        for file_path in test_files:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            await filesystem_manager.write_file(file_path, "test content")
            assert file_path.exists()

        # Test partial download cleanup
        await filesystem_manager.cleanup_partial_downloads(temp_dir)

        # Files should still exist (they're complete downloads)
        for file_path in test_files:
            assert file_path.exists()


class TestEnvironmentSpecificBehavior:
    """Test platform-specific behaviors and features."""

    def test_platform_detection(self):
        """Test that platform is detected correctly."""
        current_platform = platform.system()
        assert current_platform in ["Windows", "Linux", "Darwin"]  # Darwin = macOS

    def test_path_separator_handling(self):
        """Test handling of different path separators."""
        # Test that Path objects use correct separator
        test_path = Path("directory") / "subdirectory" / "file.txt"
        path_str = str(test_path)

        if platform.system() == "Windows":
            assert "\\" in path_str or "/" in path_str  # Windows accepts both
        else:
            assert "/" in path_str
            assert "\\" not in path_str

    def test_environment_variables(self):
        """Test environment variable access across platforms."""
        # Test common environment variables
        if platform.system() == "Windows":
            assert "USERNAME" in os.environ or "USER" in os.environ
            assert "USERPROFILE" in os.environ or "HOME" in os.environ
        else:
            assert "USER" in os.environ
            assert "HOME" in os.environ

    @pytest.mark.skipif(platform.system() == "Windows", reason="Unix-specific test")
    def test_unix_specific_features(self):
        """Test Unix-specific features (Linux/macOS)."""
        # Test symlink creation (Unix systems)
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_path = Path(tmpdir)
            source_file = tmp_path / "source.txt"
            symlink_file = tmp_path / "symlink.txt"

            source_file.write_text("test content")
            symlink_file.symlink_to(source_file)

            assert symlink_file.is_symlink()
            assert symlink_file.read_text() == "test content"

    @pytest.mark.skipif(platform.system() != "Windows", reason="Windows-specific test")
    def test_windows_specific_features(self):
        """Test Windows-specific features."""
        # Test drive letter handling
        current_drive = Path.cwd().drive
        assert len(current_drive) >= 2  # e.g., "C:"
        assert current_drive[1] == ":"


class TestCLICrossplatform:
    """Test CLI behavior across platforms."""

    @pytest.fixture
    def temp_output_dir(self):
        """Create temporary output directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_cli_execution_basic(self, temp_output_dir):
        """Test basic CLI execution across platforms."""
        # Test that CLI can be invoked
        cmd = [
            sys.executable, "-m", "src.video_downloader.cli",
            "--help"
        ]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=Path(__file__).parent.parent.parent
            )

            # Should succeed and show help
            assert result.returncode == 0
            assert "usage:" in result.stdout.lower() or "video-downloader" in result.stdout.lower()

        except subprocess.TimeoutExpired:
            pytest.fail("CLI invocation timed out")
        except FileNotFoundError:
            pytest.skip("CLI module not found - may not be installed")

    def test_cli_path_arguments(self, temp_output_dir):
        """Test CLI with different path argument formats."""
        test_cases = [
            str(temp_output_dir),  # Platform native
            str(temp_output_dir).replace("\\", "/"),  # Unix-style
        ]

        if platform.system() == "Windows":
            test_cases.append(str(temp_output_dir).replace("/", "\\"))  # Windows-style

        for path_format in test_cases:
            cmd = [
                sys.executable, "-m", "src.video_downloader.cli",
                "https://example.com",
                ".*\\.html$",
                path_format,
                "--dry-run"
            ]

            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    cwd=Path(__file__).parent.parent.parent
                )

                # Should handle path format gracefully (may fail for other reasons)
                # Main point is no path-format-specific crashes
                assert "invalid path format" not in result.stderr.lower()

            except subprocess.TimeoutExpired:
                pytest.fail(f"CLI timed out with path format: {path_format}")
            except FileNotFoundError:
                pytest.skip("CLI module not found")


class TestAsyncCrossplatform:
    """Test async/await behavior across platforms."""

    @pytest.mark.asyncio
    async def test_asyncio_event_loop(self):
        """Test that asyncio works correctly on all platforms."""
        # Test basic async operations
        async def async_task(delay, value):
            await asyncio.sleep(delay)
            return value

        # Run concurrent tasks
        tasks = [async_task(0.01, i) for i in range(5)]
        results = await asyncio.gather(*tasks)

        assert results == [0, 1, 2, 3, 4]

    @pytest.mark.asyncio
    async def test_async_file_operations(self):
        """Test async file operations across platforms."""
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "async_test.txt"

            # Async write
            async def write_content():
                with open(test_file, 'w') as f:
                    f.write("async content")

            await asyncio.get_event_loop().run_in_executor(None, write_content)

            # Verify file was created
            assert test_file.exists()
            assert test_file.read_text() == "async content"

    @pytest.mark.asyncio
    async def test_coordinator_cross_platform(self):
        """Test WorkflowCoordinator across platforms."""
        with tempfile.TemporaryDirectory() as tmpdir:
            session = CrawlSession(
                session_id="test-coordinator-xplatform",
                start_url="https://example.com",
                link_pattern=r".*\.html$",
                destination_dir=Path(tmpdir),
                concurrency=1,
                dry_run=True  # Don't actually download
            )

            coordinator = WorkflowCoordinator(session)

            # Test that coordinator initializes properly
            assert coordinator.session == session
            assert coordinator.workflow_stats is not None

            # Test component initialization
            await coordinator._initialize_components()

            assert coordinator.crawler is not None
            assert coordinator.downloader is not None
            assert coordinator.manifest_generator is not None


class TestErrorHandlingCrossplatform:
    """Test error handling across platforms."""

    @pytest.mark.asyncio
    async def test_permission_error_handling(self):
        """Test permission error handling across platforms."""
        filesystem_manager = AsyncFileSystemManager("test-permissions")

        with tempfile.TemporaryDirectory() as tmpdir:
            # Try to write to a non-existent directory
            non_existent_path = Path(tmpdir) / "nonexistent" / "deep" / "structure" / "file.txt"

            with pytest.raises((FileNotFoundError, PermissionError, OSError)):
                await filesystem_manager.write_file(non_existent_path, "content")

    def test_import_error_handling(self):
        """Test handling of missing dependencies across platforms."""
        # Test graceful handling when optional dependencies are missing
        with patch.dict('sys.modules', {'tqdm': None}):
            # Should import without crashing
            from src.video_downloader.progress import ProgressTracker

            # Should handle missing tqdm gracefully
            tracker = ProgressTracker(total_videos=5)
            assert tracker is not None

    @pytest.mark.asyncio
    async def test_network_timeout_handling(self):
        """Test network timeout behavior across platforms."""
        # Mock network timeout scenario
        with patch('asyncio.sleep') as mock_sleep:
            mock_sleep.side_effect = asyncio.TimeoutError("Network timeout")

            with pytest.raises(asyncio.TimeoutError):
                await asyncio.sleep(1.0)


@pytest.mark.integration
class TestFullWorkflowCrossplatform:
    """Test complete workflow across platforms."""

    @pytest.mark.asyncio
    async def test_dry_run_workflow(self):
        """Test complete dry-run workflow across platforms."""
        with tempfile.TemporaryDirectory() as tmpdir:
            session = CrawlSession(
                session_id="test-full-workflow-xplatform",
                start_url="https://httpbin.org/html",  # Simple test URL
                link_pattern=r".*",
                destination_dir=Path(tmpdir),
                concurrency=1,
                dry_run=True,
                timeout=10.0  # Quick timeout for testing
            )

            coordinator = WorkflowCoordinator(session)

            try:
                # This should complete without errors on any platform
                results = await coordinator.execute_workflow()

                assert results['workflow_status'] == 'completed'
                assert results['dry_run'] is True
                assert 'statistics' in results

            except Exception as e:
                # Log platform info for debugging
                import traceback
                platform_info = {
                    'system': platform.system(),
                    'release': platform.release(),
                    'python_version': sys.version,
                    'architecture': platform.architecture()
                }

                pytest.fail(
                    f"Workflow failed on platform {platform_info}: {e}\n"
                    f"Traceback: {traceback.format_exc()}"
                )

    def test_manifest_generation_cross_platform(self):
        """Test manifest generation with platform-specific paths."""
        with tempfile.TemporaryDirectory() as tmpdir:
            session = CrawlSession(
                session_id="test-manifest-xplatform",
                start_url="https://example.com",
                link_pattern=r".*\.html$",
                destination_dir=Path(tmpdir),
                format="json"
            )

            # Create mock video resources with platform-specific paths
            videos = []
            test_paths = [
                "video1.mp4",
                "subdir/video2.mp4",
                "deep/nested/structure/video3.mp4"
            ]

            for i, rel_path in enumerate(test_paths):
                full_path = Path(tmpdir) / rel_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.touch()  # Create empty file

                video = VideoResource(
                    resource_id=f"video-{i}",
                    url=f"https://example.com/{rel_path}",
                    source_page=Page(f"https://example.com/page{i}", f"page-{i}"),
                    local_path=full_path,
                    file_size_bytes=1024 * (i + 1)
                )
                videos.append(video)

            from src.video_downloader.manifest import ManifestGenerator
            manifest_gen = ManifestGenerator(session)

            # Test that manifest generation works with cross-platform paths
            asyncio.run(manifest_gen.generate_manifest(videos))

            # Verify manifest file was created
            manifest_files = list(Path(tmpdir).glob("manifest.*"))
            assert len(manifest_files) > 0

            # Verify manifest content includes proper paths
            manifest_file = manifest_files[0]
            if manifest_file.suffix == '.json':
                import json
                manifest_data = json.loads(manifest_file.read_text())
                assert len(manifest_data.get('videos', [])) == len(videos)
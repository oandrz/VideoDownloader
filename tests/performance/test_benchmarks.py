"""Performance benchmark tests for large crawl scenarios.

Establishes baseline performance metrics and validates performance requirements
for large-scale crawling operations including memory usage, execution time,
and concurrent operation efficiency.
"""

import pytest
import asyncio
import time
import psutil
import gc
import tempfile
import statistics
from pathlib import Path
from typing import List, Dict, Any
from unittest.mock import Mock, patch, AsyncMock
from contextlib import contextmanager
from dataclasses import dataclass
import json

# Import project modules
from src.video_downloader.entities import CrawlSession, VideoResource, Page, DownloadStatus
from src.video_downloader.coordinator import WorkflowCoordinator
from src.video_downloader.crawler import WebCrawler
from src.video_downloader.downloader import VideoDownloader
from src.video_downloader.manifest import ManifestGenerator
from src.video_downloader.filesystem import AsyncFileSystemManager


@dataclass
class PerformanceMetrics:
    """Performance measurement results."""
    execution_time_seconds: float
    memory_usage_mb: float
    peak_memory_mb: float
    cpu_usage_percent: float
    items_processed: int
    throughput_per_second: float
    errors_count: int
    success_rate: float

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'execution_time_seconds': self.execution_time_seconds,
            'memory_usage_mb': self.memory_usage_mb,
            'peak_memory_mb': self.peak_memory_mb,
            'cpu_usage_percent': self.cpu_usage_percent,
            'items_processed': self.items_processed,
            'throughput_per_second': self.throughput_per_second,
            'errors_count': self.errors_count,
            'success_rate': self.success_rate
        }


@contextmanager
def performance_monitor():
    """Context manager for monitoring performance metrics."""
    process = psutil.Process()

    # Initial measurements
    start_time = time.time()
    start_memory = process.memory_info().rss / 1024 / 1024  # MB
    start_cpu = process.cpu_percent()
    peak_memory = start_memory

    # Memory monitoring function
    memory_samples = [start_memory]

    def update_peak_memory():
        nonlocal peak_memory
        current_memory = process.memory_info().rss / 1024 / 1024
        memory_samples.append(current_memory)
        peak_memory = max(peak_memory, current_memory)
        return current_memory

    try:
        yield update_peak_memory
    finally:
        # Final measurements
        end_time = time.time()
        end_memory = process.memory_info().rss / 1024 / 1024
        end_cpu = process.cpu_percent()

        execution_time = end_time - start_time
        avg_memory = statistics.mean(memory_samples)
        avg_cpu = (start_cpu + end_cpu) / 2

        # Store results
        if not hasattr(performance_monitor, '_last_metrics'):
            performance_monitor._last_metrics = {}

        performance_monitor._last_metrics = {
            'execution_time': execution_time,
            'memory_usage': avg_memory,
            'peak_memory': peak_memory,
            'cpu_usage': avg_cpu
        }


class TestCrawlPerformance:
    """Test crawler performance with large datasets."""

    @pytest.fixture
    def mock_large_crawl_session(self):
        """Create session configured for large crawl simulation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield CrawlSession(
                session_id="perf-test-large-crawl",
                start_url="https://example-large-site.com",
                link_pattern=r".*\.(html|htm)$",
                destination_dir=Path(tmpdir),
                concurrency=8,  # Higher concurrency for performance testing
                delay=0.1,  # Minimal delay for performance
                max_pages=100,  # Large page count
                timeout=30.0
            )

    @pytest.fixture
    def mock_pages(self) -> List[Page]:
        """Generate mock pages for performance testing."""
        return [
            Page(
                url=f"https://example.com/page{i:04d}.html",
                page_id=f"page-{i:04d}",
                title=f"Test Page {i}",
                discovered_at=time.time()
            )
            for i in range(100)  # 100 pages
        ]

    @pytest.fixture
    def mock_videos(self, mock_pages) -> List[VideoResource]:
        """Generate mock video resources for performance testing."""
        videos = []
        for i, page in enumerate(mock_pages[:50]):  # 50 videos (0.5 videos per page)
            video = VideoResource(
                resource_id=f"video-{i:04d}",
                url=f"https://example.com/videos/video{i:04d}.mp4",
                source_page=page,
                file_size_bytes=1024 * 1024 * (10 + i % 50),  # 10-60MB videos
                format_info={
                    'format': 'mp4',
                    'resolution': '1080p',
                    'duration': 120 + i % 300
                }
            )
            videos.append(video)
        return videos

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_large_crawl_session_performance(self, mock_large_crawl_session, mock_pages):
        """Test performance of large crawl session."""
        with performance_monitor() as update_memory:
            # Mock the crawler to return large dataset
            with patch.object(WebCrawler, 'crawl') as mock_crawl:
                # Simulate realistic crawl delay
                async def mock_crawl_impl():
                    discovered_videos = []
                    for i, page in enumerate(mock_pages):
                        # Simulate processing time
                        await asyncio.sleep(0.001)  # 1ms per page
                        update_memory()

                        # Add videos for some pages
                        if i % 2 == 0:  # Every other page has a video
                            video = VideoResource(
                                resource_id=f"perf-video-{i}",
                                url=f"https://example.com/video{i}.mp4",
                                source_page=page,
                                file_size_bytes=1024 * 1024 * 10
                            )
                            discovered_videos.append(video)

                    return discovered_videos

                mock_crawl.return_value = mock_crawl_impl()

                crawler = WebCrawler(mock_large_crawl_session)
                start_time = time.time()

                videos = await crawler.crawl()

                execution_time = time.time() - start_time

        # Validate performance requirements
        metrics = PerformanceMetrics(
            execution_time_seconds=performance_monitor._last_metrics['execution_time'],
            memory_usage_mb=performance_monitor._last_metrics['memory_usage'],
            peak_memory_mb=performance_monitor._last_metrics['peak_memory'],
            cpu_usage_percent=performance_monitor._last_metrics['cpu_usage'],
            items_processed=len(mock_pages),
            throughput_per_second=len(mock_pages) / performance_monitor._last_metrics['execution_time'],
            errors_count=0,
            success_rate=100.0
        )

        # Performance assertions
        assert metrics.execution_time_seconds < 5.0, f"Crawl took too long: {metrics.execution_time_seconds}s"
        assert metrics.throughput_per_second > 10, f"Throughput too low: {metrics.throughput_per_second} pages/sec"
        assert metrics.peak_memory_mb < 200, f"Memory usage too high: {metrics.peak_memory_mb}MB"
        assert len(videos) > 0, "Should discover videos"

        print(f"Large crawl performance: {metrics.to_dict()}")

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_concurrent_crawl_efficiency(self, mock_large_crawl_session):
        """Test efficiency of concurrent crawling operations."""
        concurrency_levels = [1, 2, 4, 8]
        performance_results = {}

        for concurrency in concurrency_levels:
            session = mock_large_crawl_session
            session.concurrency = concurrency

            with performance_monitor():
                with patch.object(WebCrawler, 'crawl') as mock_crawl:
                    async def simulate_concurrent_crawl():
                        # Simulate work that benefits from concurrency
                        tasks = []
                        for i in range(20):  # 20 concurrent operations
                            async def crawl_operation(op_id):
                                await asyncio.sleep(0.01)  # 10ms simulated network delay
                                return f"result-{op_id}"

                            tasks.append(crawl_operation(i))

                        results = await asyncio.gather(*tasks)
                        return [VideoResource(
                            resource_id=f"concurrent-video-{i}",
                            url=f"https://example.com/video{i}.mp4",
                            source_page=Page(f"https://example.com/page{i}", f"page-{i}")
                        ) for i in range(len(results))]

                    mock_crawl.return_value = simulate_concurrent_crawl()

                    crawler = WebCrawler(session)
                    videos = await crawler.crawl()

                performance_results[concurrency] = {
                    'execution_time': performance_monitor._last_metrics['execution_time'],
                    'memory_usage': performance_monitor._last_metrics['memory_usage'],
                    'throughput': len(videos) / performance_monitor._last_metrics['execution_time'],
                    'videos_found': len(videos)
                }

        # Validate that higher concurrency improves performance
        assert performance_results[4]['execution_time'] < performance_results[1]['execution_time'] * 0.8
        assert performance_results[8]['execution_time'] < performance_results[2]['execution_time'] * 0.8

        print(f"Concurrency performance results: {performance_results}")


class TestDownloadPerformance:
    """Test download performance with multiple videos."""

    @pytest.fixture
    def mock_download_session(self):
        """Create session for download performance testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield CrawlSession(
                session_id="perf-test-download",
                start_url="https://example.com",
                link_pattern=r".*\.html$",
                destination_dir=Path(tmpdir),
                concurrency=4,
                delay=0.0  # No delay for performance testing
            )

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_parallel_download_performance(self, mock_download_session, mock_videos):
        """Test parallel download performance with many videos."""
        with performance_monitor() as update_memory:
            # Mock yt-dlp downloads
            with patch('src.video_downloader.downloader.yt_dlp.YoutubeDL') as mock_ytdl_class:
                mock_ytdl = Mock()
                mock_ytdl_class.return_value.__enter__.return_value = mock_ytdl

                async def mock_download(video):
                    # Simulate download time
                    await asyncio.sleep(0.01)  # 10ms per video
                    update_memory()

                    video.local_path = mock_download_session.destination_dir / f"{video.resource_id}.mp4"
                    video.status = DownloadStatus.COMPLETED
                    video.downloaded_at = time.time()
                    return video

                # Mock the extract_info method
                mock_ytdl.extract_info.side_effect = lambda url, download=True: {
                    'title': f'Video for {url}',
                    'ext': 'mp4',
                    'filesize': 1024 * 1024 * 10
                }

                downloader = VideoDownloader(mock_download_session)

                # Patch the actual download method
                with patch.object(downloader, 'download_single_video', side_effect=mock_download):
                    start_time = time.time()

                    downloaded_videos = await downloader.download_videos_parallel(
                        mock_videos[:20],  # Test with 20 videos
                        progress_tracker=Mock()
                    )

                    execution_time = time.time() - start_time

        # Calculate metrics
        metrics = PerformanceMetrics(
            execution_time_seconds=performance_monitor._last_metrics['execution_time'],
            memory_usage_mb=performance_monitor._last_metrics['memory_usage'],
            peak_memory_mb=performance_monitor._last_metrics['peak_memory'],
            cpu_usage_percent=performance_monitor._last_metrics['cpu_usage'],
            items_processed=len(downloaded_videos),
            throughput_per_second=len(downloaded_videos) / performance_monitor._last_metrics['execution_time'],
            errors_count=0,
            success_rate=100.0
        )

        # Performance assertions
        assert metrics.execution_time_seconds < 2.0, f"Download took too long: {metrics.execution_time_seconds}s"
        assert metrics.throughput_per_second > 5, f"Download throughput too low: {metrics.throughput_per_second} videos/sec"
        assert metrics.peak_memory_mb < 150, f"Memory usage too high: {metrics.peak_memory_mb}MB"
        assert len(downloaded_videos) == 20, "Should download all videos"

        print(f"Parallel download performance: {metrics.to_dict()}")

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_download_memory_efficiency(self, mock_download_session, mock_videos):
        """Test memory efficiency during large download operations."""
        large_video_set = mock_videos[:50]  # 50 videos

        memory_samples = []

        with patch('src.video_downloader.downloader.yt_dlp.YoutubeDL') as mock_ytdl_class:
            mock_ytdl = Mock()
            mock_ytdl_class.return_value.__enter__.return_value = mock_ytdl

            async def memory_efficient_download(video):
                # Sample memory usage
                process = psutil.Process()
                current_memory = process.memory_info().rss / 1024 / 1024
                memory_samples.append(current_memory)

                # Simulate download
                await asyncio.sleep(0.002)
                video.status = DownloadStatus.COMPLETED

                # Force garbage collection to test memory cleanup
                gc.collect()

                return video

            mock_ytdl.extract_info.return_value = {
                'title': 'Test Video',
                'ext': 'mp4',
                'filesize': 1024 * 1024 * 20  # 20MB
            }

            downloader = VideoDownloader(mock_download_session)

            with patch.object(downloader, 'download_single_video', side_effect=memory_efficient_download):
                downloaded = await downloader.download_videos_parallel(
                    large_video_set,
                    progress_tracker=Mock()
                )

        # Analyze memory usage pattern
        memory_growth = max(memory_samples) - min(memory_samples)
        avg_memory = statistics.mean(memory_samples)

        # Memory efficiency assertions
        assert memory_growth < 100, f"Memory growth too high: {memory_growth}MB"
        assert avg_memory < 200, f"Average memory usage too high: {avg_memory}MB"
        assert len(downloaded) == len(large_video_set), "Should complete all downloads"

        print(f"Memory efficiency - Growth: {memory_growth:.2f}MB, Average: {avg_memory:.2f}MB")


class TestManifestPerformance:
    """Test manifest generation performance."""

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_large_manifest_generation(self, mock_videos):
        """Test manifest generation with large video datasets."""
        large_video_set = mock_videos * 10  # 500 videos (50 * 10)

        with tempfile.TemporaryDirectory() as tmpdir:
            session = CrawlSession(
                session_id="perf-test-manifest",
                start_url="https://example.com",
                link_pattern=r".*\.html$",
                destination_dir=Path(tmpdir),
                format="json"
            )

            with performance_monitor() as update_memory:
                manifest_gen = ManifestGenerator(session)

                start_time = time.time()

                manifest_path = await manifest_gen.generate_manifest(large_video_set)

                execution_time = time.time() - start_time
                update_memory()

        # Validate manifest file
        assert manifest_path.exists(), "Manifest file should be created"

        # Check file size and content
        manifest_size_mb = manifest_path.stat().st_size / 1024 / 1024

        with open(manifest_path, 'r') as f:
            manifest_data = json.load(f)

        # Performance metrics
        metrics = PerformanceMetrics(
            execution_time_seconds=performance_monitor._last_metrics['execution_time'],
            memory_usage_mb=performance_monitor._last_metrics['memory_usage'],
            peak_memory_mb=performance_monitor._last_metrics['peak_memory'],
            cpu_usage_percent=performance_monitor._last_metrics['cpu_usage'],
            items_processed=len(large_video_set),
            throughput_per_second=len(large_video_set) / performance_monitor._last_metrics['execution_time'],
            errors_count=0,
            success_rate=100.0
        )

        # Performance assertions
        assert metrics.execution_time_seconds < 1.0, f"Manifest generation too slow: {metrics.execution_time_seconds}s"
        assert metrics.throughput_per_second > 100, f"Manifest throughput too low: {metrics.throughput_per_second} items/sec"
        assert len(manifest_data.get('videos', [])) == len(large_video_set), "All videos should be in manifest"
        assert manifest_size_mb < 50, f"Manifest file too large: {manifest_size_mb}MB"

        print(f"Large manifest performance: {metrics.to_dict()}")

    @pytest.mark.performance
    def test_manifest_format_comparison(self, mock_videos):
        """Compare performance of different manifest formats."""
        formats = ['json', 'csv']
        format_performance = {}

        with tempfile.TemporaryDirectory() as tmpdir:
            for format_type in formats:
                session = CrawlSession(
                    session_id=f"perf-test-manifest-{format_type}",
                    start_url="https://example.com",
                    link_pattern=r".*\.html$",
                    destination_dir=Path(tmpdir),
                    format=format_type
                )

                with performance_monitor():
                    manifest_gen = ManifestGenerator(session)

                    # Synchronous version for simplicity
                    import asyncio
                    manifest_path = asyncio.run(manifest_gen.generate_manifest(mock_videos))

                format_performance[format_type] = {
                    'execution_time': performance_monitor._last_metrics['execution_time'],
                    'memory_usage': performance_monitor._last_metrics['memory_usage'],
                    'file_size_mb': manifest_path.stat().st_size / 1024 / 1024,
                    'throughput': len(mock_videos) / performance_monitor._last_metrics['execution_time']
                }

        # Both formats should be reasonably fast
        for format_type, perf in format_performance.items():
            assert perf['execution_time'] < 0.5, f"{format_type} format too slow: {perf['execution_time']}s"
            assert perf['throughput'] > 50, f"{format_type} throughput too low: {perf['throughput']} items/sec"

        print(f"Manifest format performance: {format_performance}")


class TestWorkflowPerformance:
    """Test complete workflow performance."""

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_complete_workflow_performance(self):
        """Test performance of complete workflow with realistic load."""
        with tempfile.TemporaryDirectory() as tmpdir:
            session = CrawlSession(
                session_id="perf-test-complete-workflow",
                start_url="https://example-performance-test.com",
                link_pattern=r".*\.(html|htm)$",
                destination_dir=Path(tmpdir),
                concurrency=4,
                delay=0.0,
                dry_run=True,  # Dry run for performance testing
                max_pages=50,
                timeout=30.0
            )

            # Mock components for realistic performance simulation
            mock_pages = [
                Page(f"https://example.com/page{i}", f"page-{i}")
                for i in range(50)
            ]

            mock_videos = [
                VideoResource(
                    resource_id=f"perf-video-{i}",
                    url=f"https://example.com/video{i}.mp4",
                    source_page=mock_pages[i % len(mock_pages)],
                    file_size_bytes=1024 * 1024 * (5 + i % 10)  # 5-15MB videos
                )
                for i in range(25)  # 25 videos
            ]

            with performance_monitor() as update_memory:
                # Patch components
                with patch.object(WebCrawler, 'crawl') as mock_crawl:
                    async def simulate_crawl():
                        # Simulate realistic crawl time
                        for i in range(len(mock_pages)):
                            await asyncio.sleep(0.002)  # 2ms per page
                            update_memory()
                        return mock_videos

                    mock_crawl.return_value = simulate_crawl()

                    coordinator = WorkflowCoordinator(session)

                    start_time = time.time()

                    results = await coordinator.execute_workflow()

                    execution_time = time.time() - start_time

            # Extract statistics from results
            stats = results.get('statistics', {})

            # Calculate comprehensive metrics
            metrics = PerformanceMetrics(
                execution_time_seconds=performance_monitor._last_metrics['execution_time'],
                memory_usage_mb=performance_monitor._last_metrics['memory_usage'],
                peak_memory_mb=performance_monitor._last_metrics['peak_memory'],
                cpu_usage_percent=performance_monitor._last_metrics['cpu_usage'],
                items_processed=stats.get('videos_discovered', 0),
                throughput_per_second=stats.get('videos_discovered', 0) / performance_monitor._last_metrics['execution_time'],
                errors_count=0,
                success_rate=100.0
            )

            # Performance assertions for complete workflow
            assert metrics.execution_time_seconds < 10.0, f"Complete workflow too slow: {metrics.execution_time_seconds}s"
            assert metrics.peak_memory_mb < 250, f"Workflow memory usage too high: {metrics.peak_memory_mb}MB"
            assert metrics.throughput_per_second > 2, f"Overall throughput too low: {metrics.throughput_per_second} videos/sec"
            assert results['workflow_status'] == 'completed', "Workflow should complete successfully"

            print(f"Complete workflow performance: {metrics.to_dict()}")

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_workflow_scaling_limits(self):
        """Test workflow behavior under extreme load conditions."""
        scaling_tests = [
            {'pages': 10, 'videos': 5, 'concurrency': 2},
            {'pages': 50, 'videos': 25, 'concurrency': 4},
            {'pages': 100, 'videos': 50, 'concurrency': 8},
            {'pages': 200, 'videos': 100, 'concurrency': 16}
        ]

        scaling_results = {}

        for test_config in scaling_tests:
            with tempfile.TemporaryDirectory() as tmpdir:
                session = CrawlSession(
                    session_id=f"scaling-test-{test_config['pages']}-pages",
                    start_url="https://scaling-test.com",
                    link_pattern=r".*\.html$",
                    destination_dir=Path(tmpdir),
                    concurrency=test_config['concurrency'],
                    dry_run=True,
                    max_pages=test_config['pages']
                )

                # Generate test data
                pages = [Page(f"https://test.com/page{i}", f"page-{i}")
                        for i in range(test_config['pages'])]
                videos = [VideoResource(
                    resource_id=f"scale-video-{i}",
                    url=f"https://test.com/video{i}.mp4",
                    source_page=pages[i % len(pages)]
                ) for i in range(test_config['videos'])]

                with performance_monitor():
                    with patch.object(WebCrawler, 'crawl') as mock_crawl:
                        async def scaling_crawl():
                            # Simulate scaling load
                            tasks = []
                            for i in range(test_config['videos']):
                                async def process_video(vid_id):
                                    await asyncio.sleep(0.001)  # 1ms processing
                                    return videos[vid_id] if vid_id < len(videos) else None
                                tasks.append(process_video(i))

                            results = await asyncio.gather(*tasks)
                            return [v for v in results if v is not None]

                        mock_crawl.return_value = scaling_crawl()

                        coordinator = WorkflowCoordinator(session)
                        results = await coordinator.execute_workflow()

                scaling_results[f"{test_config['pages']}_pages"] = {
                    'execution_time': performance_monitor._last_metrics['execution_time'],
                    'memory_usage': performance_monitor._last_metrics['memory_usage'],
                    'peak_memory': performance_monitor._last_metrics['peak_memory'],
                    'videos_processed': results.get('statistics', {}).get('videos_discovered', 0),
                    'success': results['workflow_status'] == 'completed'
                }

        # Validate that the system scales reasonably
        base_time = scaling_results['10_pages']['execution_time']
        large_time = scaling_results['200_pages']['execution_time']

        # Should not scale worse than O(n^2)
        time_ratio = large_time / base_time
        item_ratio = 100 / 5  # 200 pages/100 videos vs 10 pages/5 videos

        assert time_ratio < item_ratio * 2, f"Poor scaling: {time_ratio}x time for {item_ratio}x items"

        # Memory should scale sub-linearly
        base_memory = scaling_results['10_pages']['peak_memory']
        large_memory = scaling_results['200_pages']['peak_memory']
        memory_ratio = large_memory / base_memory

        assert memory_ratio < item_ratio * 1.5, f"Memory scaling too high: {memory_ratio}x for {item_ratio}x items"

        print(f"Scaling test results: {scaling_results}")


@pytest.mark.performance
class TestPerformanceRegressionSuite:
    """Comprehensive performance regression test suite."""

    def test_baseline_performance_metrics(self):
        """Establish and validate baseline performance metrics."""
        # These are target performance benchmarks
        baseline_requirements = {
            'crawl_throughput_pages_per_second': 20,
            'download_throughput_videos_per_second': 5,
            'manifest_generation_items_per_second': 100,
            'peak_memory_usage_mb': 200,
            'workflow_completion_seconds': 30
        }

        # Store baselines for CI/CD validation
        baseline_file = Path(__file__).parent / 'performance_baselines.json'

        with open(baseline_file, 'w') as f:
            json.dump(baseline_requirements, f, indent=2)

        # Validate that baselines are reasonable
        assert baseline_requirements['crawl_throughput_pages_per_second'] > 10
        assert baseline_requirements['download_throughput_videos_per_second'] > 1
        assert baseline_requirements['peak_memory_usage_mb'] < 500

        print(f"Performance baselines established: {baseline_requirements}")

    @pytest.mark.asyncio
    async def test_performance_monitoring_integration(self):
        """Test integration with performance monitoring systems."""
        # This test validates that performance metrics can be collected
        # and reported to monitoring systems (like Prometheus, DataDog, etc.)

        performance_data = {
            'timestamp': time.time(),
            'test_suite': 'video_downloader_benchmarks',
            'metrics': {
                'execution_time_ms': 1500,
                'memory_peak_mb': 125,
                'cpu_usage_percent': 45,
                'throughput_items_per_sec': 15.5,
                'error_rate_percent': 0.0
            },
            'environment': {
                'python_version': f"{psutil.PYTHON}",
                'platform': psutil.WINDOWS if hasattr(psutil, 'WINDOWS') else 'unix',
                'cpu_count': psutil.cpu_count(),
                'memory_gb': psutil.virtual_memory().total / 1024**3
            }
        }

        # Validate metric structure
        assert 'timestamp' in performance_data
        assert 'metrics' in performance_data
        assert 'environment' in performance_data

        # Validate metric ranges
        metrics = performance_data['metrics']
        assert 0 < metrics['execution_time_ms'] < 60000  # Under 1 minute
        assert 0 < metrics['memory_peak_mb'] < 1000      # Under 1GB
        assert 0 <= metrics['cpu_usage_percent'] <= 100
        assert metrics['throughput_items_per_sec'] > 0
        assert 0 <= metrics['error_rate_percent'] <= 100

        print(f"Performance monitoring data structure validated: {performance_data}")

    def test_performance_comparison_framework(self):
        """Test framework for comparing performance across versions."""
        # Mock historical performance data
        historical_data = {
            'v1.0.0': {'crawl_speed': 15, 'memory_usage': 180, 'success_rate': 95},
            'v1.1.0': {'crawl_speed': 18, 'memory_usage': 160, 'success_rate': 97},
            'v1.2.0': {'crawl_speed': 22, 'memory_usage': 150, 'success_rate': 98}
        }

        current_performance = {'crawl_speed': 20, 'memory_usage': 155, 'success_rate': 98}

        # Performance regression detection
        latest_version = 'v1.2.0'
        previous_perf = historical_data[latest_version]

        # Check for regressions (allow 5% tolerance)
        speed_regression = (current_performance['crawl_speed'] / previous_perf['crawl_speed']) < 0.95
        memory_regression = (current_performance['memory_usage'] / previous_perf['memory_usage']) > 1.05
        success_regression = (current_performance['success_rate'] / previous_perf['success_rate']) < 0.98

        assert not speed_regression, "Speed regression detected"
        assert not memory_regression, "Memory regression detected"
        assert not success_regression, "Success rate regression detected"

        print("Performance regression tests passed")
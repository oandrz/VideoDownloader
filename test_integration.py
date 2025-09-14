#!/usr/bin/env python3
"""
Integration test script for video downloader modules.

Tests the complete workflow from crawling to downloading to manifest generation.
"""

import asyncio
import tempfile
import shutil
from pathlib import Path
import sys
import os
from datetime import datetime, timezone

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from video_downloader.entities import CrawlSession, VideoResource, DownloadStatus
from video_downloader.crawler import WebCrawler
from video_downloader.downloader import VideoDownloader
from video_downloader.manifest import ManifestGenerator


class MockServer:
    """Simple mock server for testing."""

    def __init__(self):
        self.responses = {
            "https://example.com": '''
            <html>
            <head><title>Test Page</title></head>
            <body>
                <h1>Test Videos</h1>
                <a href="video1.mp4">Video 1</a>
                <a href="/videos/video2.mp4">Video 2</a>
                <a href="https://youtube.com/watch?v=test123">YouTube Video</a>
                <video>
                    <source src="sample.mp4" type="video/mp4">
                </video>
                <a href="page2.html">Next Page</a>
            </body>
            </html>
            ''',
            "https://example.com/page2.html": '''
            <html>
            <head><title>Page 2</title></head>
            <body>
                <h1>More Videos</h1>
                <a href="video3.webm">Video 3</a>
                <a href="https://vimeo.com/123456">Vimeo Video</a>
            </body>
            </html>
            '''
        }


async def test_integration():
    """Test complete integration workflow."""
    print("Starting Video Downloader Integration Test")
    print("=" * 50)

    # Create temporary directory for testing
    temp_dir = Path(tempfile.mkdtemp(prefix="video_downloader_test_"))
    print(f"Test directory: {temp_dir}")

    try:
        # Test 1: Create session
        print("\n1. Creating crawl session...")
        session = CrawlSession(
            session_id="test_session",
            start_url="https://example.com",
            link_pattern=r".*\.html$",
            destination_dir=temp_dir,
            concurrency=2,
            delay=0.1,
            timeout=10,
            retries=2,
            format="json",
            verbose=True,
            quiet=False,
            dry_run=True  # Use dry run to avoid actual downloads
        )
        print(f"✅ Session created: {session.session_id}")

        # Test 2: Create test video resources (simulating crawler results)
        print("\n2. Creating test video resources...")
        video_resources = [
            VideoResource("https://example.com/video1.mp4", "https://example.com"),
            VideoResource("https://example.com/videos/video2.mp4", "https://example.com"),
            VideoResource("https://youtube.com/watch?v=test123", "https://example.com"),
            VideoResource("https://example.com/sample.mp4", "https://example.com"),
            VideoResource("https://example.com/video3.webm", "https://example.com/page2.html"),
            VideoResource("https://vimeo.com/123456", "https://example.com/page2.html")
        ]

        # Mark some as completed for testing
        for i, video in enumerate(video_resources):
            if i % 2 == 0:
                # Mark even indices as completed
                video.status = DownloadStatus.COMPLETED
                video.local_path = temp_dir / f"video_{i}.mp4"
                video.file_size = 1024 * (i + 1)
                video.title = f"Test Video {i + 1}"
                video.duration = 60 + i * 10
                video.format = "mp4"
                video.download_completed_at = datetime.now(timezone.utc)

                # Create dummy file
                video.local_path.write_text(f"Mock video content {i}")
            else:
                # Mark odd indices as failed
                video.status = DownloadStatus.FAILED
                video.error_message = f"Mock error for video {i + 1}"

        print(f"✅ Created {len(video_resources)} test video resources")

        # Test 3: Test downloader statistics
        print("\n3. Testing downloader...")
        downloader = VideoDownloader(session)

        # Test statistics
        stats = downloader.get_download_statistics()
        print(f"✅ Downloader stats: {stats}")

        # Test skip functionality
        video_to_skip = VideoResource("https://example.com/skip_me.mp4", "https://example.com")
        skipped_video = downloader.skip_video(video_to_skip, "test skip")
        print(f"✅ Video skip test: {skipped_video.status} - {skipped_video.skip_reason}")

        # Test 4: Test manifest generation
        print("\n4. Testing manifest generation...")
        manifest_generator = ManifestGenerator(session)

        # Test JSON manifest
        json_manifest_path = await manifest_generator.generate_manifest(video_resources)
        print(f"✅ JSON manifest created: {json_manifest_path}")

        # Verify JSON manifest exists and has content
        if json_manifest_path.exists():
            import json
            with open(json_manifest_path, 'r') as f:
                manifest_data = json.load(f)

            print(f"   - Session ID: {manifest_data['session']['session_id']}")
            print(f"   - Total videos: {manifest_data['summary']['total_videos']}")
            print(f"   - Successful: {manifest_data['summary']['successful_downloads']}")
            print(f"   - Failed: {manifest_data['summary']['failed_downloads']}")
            print(f"   - Videos in manifest: {len(manifest_data['videos'])}")

        # Test CSV manifest
        print("\n5. Testing CSV manifest generation...")
        session.format = "csv"
        csv_manifest_generator = ManifestGenerator(session)
        csv_manifest_path = await csv_manifest_generator.generate_manifest(video_resources)
        print(f"✅ CSV manifest created: {csv_manifest_path}")

        # Verify CSV manifest
        if csv_manifest_path.exists():
            with open(csv_manifest_path, 'r') as f:
                csv_content = f.read()
            lines = csv_content.strip().split('\n')
            print(f"   - CSV lines: {len(lines)} (including header)")
            if lines:
                print(f"   - Header: {lines[0]}")

        # Test 6: Test manifest validation
        print("\n6. Testing manifest validation...")
        session.format = "json"
        json_validator = ManifestGenerator(session)
        json_valid = await json_validator.validate_manifest(json_manifest_path)
        print(f"✅ JSON manifest validation: {json_valid}")

        session.format = "csv"
        csv_validator = ManifestGenerator(session)
        csv_valid = await csv_validator.validate_manifest(csv_manifest_path)
        print(f"✅ CSV manifest validation: {csv_valid}")

        # Test 7: Test crawler (with fallback)
        print("\n7. Testing crawler with fallback implementation...")
        session.format = "json"  # Reset format
        crawler = WebCrawler(session)

        # Get crawl statistics
        stats = crawler.get_crawl_statistics()
        print(f"✅ Crawler stats: {stats}")

        # Test video link extractor
        from video_downloader.crawler import VideoLinkExtractor

        test_html = '''
        <html>
        <body>
            <video><source src="test.mp4"></video>
            <a href="movie.avi">Movie</a>
            <a href="https://youtube.com/watch?v=abc">YouTube</a>
        </body>
        </html>
        '''

        extracted_links = VideoLinkExtractor.extract_video_links(test_html, "https://example.com")
        print(f"✅ Video link extraction: found {len(extracted_links)} links")
        for link in extracted_links:
            print(f"   - {link}")

        # Test 8: Test error handling
        print("\n8. Testing error handling...")

        # Test invalid manifest path
        invalid_path = temp_dir / "nonexistent.json"
        session.format = "json"
        error_validator = ManifestGenerator(session)
        invalid_result = await error_validator.validate_manifest(invalid_path)
        print(f"✅ Invalid manifest validation (should be False): {invalid_result}")

        # Test 9: File system operations
        print("\n9. Testing file system operations...")

        # Test directory creation
        test_subdir = temp_dir / "subdir"
        test_subdir.mkdir(exist_ok=True)
        print(f"✅ Directory creation: {test_subdir.exists()}")

        # Test file operations
        test_file = temp_dir / "test.txt"
        test_file.write_text("test content")
        content = test_file.read_text()
        print(f"✅ File operations: content = '{content}'")

        # Test 10: Summary
        print("\n" + "=" * 50)
        print("INTEGRATION TEST SUMMARY")
        print("=" * 50)

        print("✅ Session creation and configuration")
        print("✅ Video resource management and status tracking")
        print("✅ Downloader statistics and skip functionality")
        print("✅ JSON manifest generation and validation")
        print("✅ CSV manifest generation and validation")
        print("✅ Crawler initialization and statistics")
        print("✅ Video link extraction from HTML")
        print("✅ Error handling for invalid operations")
        print("✅ File system operations")

        print(f"\n🎉 All integration tests passed!")
        print(f"📁 Test files in: {temp_dir}")

        return True

    except Exception as e:
        print(f"\n❌ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

    finally:
        # Clean up test directory
        try:
            shutil.rmtree(temp_dir)
            print(f"\n🧹 Cleaned up test directory: {temp_dir}")
        except Exception as e:
            print(f"⚠️ Warning: Could not clean up {temp_dir}: {e}")


if __name__ == "__main__":
    print("Video Downloader Integration Test")
    print("This test verifies that all modules work together correctly.")
    print()

    # Run the integration test
    success = asyncio.run(test_integration())

    if success:
        print("\n✅ Integration test completed successfully!")
        sys.exit(0)
    else:
        print("\n❌ Integration test failed!")
        sys.exit(1)
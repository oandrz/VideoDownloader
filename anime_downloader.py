#!/usr/bin/env python3
"""
Anime downloader script using yt-dlp for anime streaming sites.

This is a specialized version for handling anime streaming sites that require
specific extraction logic and can bypass some protection mechanisms.
"""

import asyncio
import sys
from pathlib import Path
from typing import Optional

try:
    import yt_dlp
    from src.video_downloader.structured_logger import setup_structured_logging
    from src.video_downloader.filesystem import AsyncFileSystemManager
except ImportError as e:
    print(f"Error importing modules: {e}")
    print("Please install required dependencies with: pip install yt-dlp")
    sys.exit(1)


class AnimeDownloader:
    """Specialized downloader for anime streaming sites."""

    def __init__(self, output_dir: str = "./anime_downloads"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        # Setup structured logging
        self.logger = setup_structured_logging(
            console_format="human",
            level="INFO"
        )

        # Setup file system manager
        self.fs_manager = AsyncFileSystemManager()

    def create_yt_dlp_options(self) -> dict:
        """Create yt-dlp options for anime downloads."""
        return {
            'outtmpl': str(self.output_dir / '%(title)s.%(ext)s'),
            'format': 'best[ext=mp4]/best',
            'writeinfojson': True,  # Save metadata
            'writesubtitles': True,  # Download subtitles if available
            'writeautomaticsub': False,
            'ignoreerrors': True,
            'no_warnings': False,
            'extractaudio': False,
            'retries': 3,
            'socket_timeout': 30,
            # Add cookies and user agent to help bypass some protections
            'cookiefile': None,  # You can specify a cookie file path here
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            # Add headers that might help
            'http_headers': {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
        }

    async def download_anime(self, url: str, title: Optional[str] = None) -> bool:
        """
        Download anime from URL.

        Args:
            url: Anime streaming URL
            title: Optional title for the download

        Returns:
            True if successful, False otherwise
        """
        print(f"🎬 Attempting to download from: {url}")

        # Check disk space
        try:
            disk_info = await self.fs_manager.get_disk_space_info(self.output_dir)
            print(f"💾 Available disk space: {disk_info.free_gb:.2f} GB")

            if disk_info.free_percentage < 10:
                print("⚠️  Warning: Low disk space!")

        except Exception as e:
            print(f"⚠️  Could not check disk space: {e}")

        # Create yt-dlp options
        ydl_opts = self.create_yt_dlp_options()

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # First, try to extract info
                print("🔍 Extracting video information...")
                try:
                    info = ydl.extract_info(url, download=False)
                    if info:
                        print(f"📺 Found: {info.get('title', 'Unknown title')}")
                        print(f"⏱️  Duration: {info.get('duration', 'Unknown')} seconds")
                        print(f"🎥 Format: {info.get('ext', 'Unknown')}")

                        # Check if we have enough space (rough estimate)
                        if 'filesize' in info and info['filesize']:
                            required_gb = info['filesize'] / (1024**3)
                            if disk_info.free_gb < required_gb * 1.1:  # 10% buffer
                                print(f"❌ Insufficient disk space! Need ~{required_gb:.2f} GB")
                                return False

                        # Proceed with download
                        print("⬇️  Starting download...")
                        ydl.download([url])
                        print("✅ Download completed!")
                        return True
                    else:
                        print("❌ Could not extract video information")
                        return False

                except yt_dlp.DownloadError as e:
                    print(f"❌ Download error: {e}")
                    return False

        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            return False


async def main():
    """Main function."""
    if len(sys.argv) < 2:
        print("Usage: python anime_downloader.py <anime_url> [output_dir]")
        print("Example: python anime_downloader.py 'https://example-anime-site.com/watch/episode1' ./downloads")
        return

    url = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else "./anime_downloads"

    downloader = AnimeDownloader(output_dir)

    print("🚀 Anime Downloader Starting...")
    success = await downloader.download_anime(url)

    if success:
        print("🎉 Download successful!")
    else:
        print("😞 Download failed!")
        print("\n💡 Tips for anime sites:")
        print("1. Some sites require cookies - try logging in with a browser first")
        print("2. Sites with DDoS protection may not work with automated tools")
        print("3. Try different user agents or wait some time between attempts")
        print("4. Consider using browser extensions or manual download methods")


if __name__ == "__main__":
    asyncio.run(main())
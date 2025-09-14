"""Video Downloader - Web crawling and video downloading tool."""

__version__ = "0.1.0"
__author__ = "Video Downloader Team"
__description__ = "A tool for crawling websites and downloading discovered videos"

from .entities import CrawlSession, Page, VideoResource, ManifestEntry

__all__ = [
    "CrawlSession",
    "Page",
    "VideoResource",
    "ManifestEntry",
]
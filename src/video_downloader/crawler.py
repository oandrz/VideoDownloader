"""Web crawler module using Crawlee for page discovery and video link extraction.

Implements web crawling functionality to discover pages matching link patterns
and extract video URLs from discovered pages.
"""

import re
import asyncio
import logging
from typing import List, Set, Optional, Dict, Any
from urllib.parse import urljoin, urlparse
from pathlib import Path

try:
    from crawlee import PlaywrightCrawler
    from crawlee.router import Router
    from crawlee._utils.requests import Request
    from crawlee.basic_crawler import BasicCrawlerOptions
    from crawlee.http_clients.playwright import PlaywrightHttpClient
except ImportError as e:
    # Fallback for environments where crawlee is not available
    PlaywrightCrawler = None
    Router = None
    Request = None
    BasicCrawlerOptions = None
    PlaywrightHttpClient = None
    logging.warning(f"Crawlee not available: {e}. Using fallback implementation.")

from .entities import CrawlSession, Page, VideoResource, PageStatus


class VideoLinkExtractor:
    """Utility class for extracting video links from HTML content."""

    # Common video file extensions
    VIDEO_EXTENSIONS = {
        '.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mkv',
        '.m4v', '.3gp', '.ogv', '.ts', '.m3u8'
    }

    # Video hosting domains
    VIDEO_DOMAINS = {
        'youtube.com', 'youtu.be', 'vimeo.com', 'dailymotion.com',
        'twitch.tv', 'streamable.com', 'wistia.com', 'brightcove.com',
        'jwplatform.com', 'kaltura.com'
    }

    @staticmethod
    def extract_video_links(content: str, base_url: str) -> List[str]:
        """
        Extract video links from HTML content.

        Args:
            content: HTML content to analyze
            base_url: Base URL for resolving relative links

        Returns:
            List of video URLs found in the content
        """
        video_links = set()

        # Extract from src and href attributes
        link_patterns = [
            r'src=["\']([^"\']+)["\']',
            r'href=["\']([^"\']+)["\']',
            r'data-src=["\']([^"\']+)["\']',
            r'data-video=["\']([^"\']+)["\']',
        ]

        for pattern in link_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                absolute_url = urljoin(base_url, match)
                if VideoLinkExtractor._is_video_url(absolute_url):
                    video_links.add(absolute_url)

        # Extract from video tags
        video_tag_pattern = r'<video[^>]*>.*?</video>'
        video_tags = re.findall(video_tag_pattern, content, re.IGNORECASE | re.DOTALL)

        for video_tag in video_tags:
            # Extract source URLs from video tags
            source_patterns = [
                r'<source[^>]+src=["\']([^"\']+)["\']',
                r'src=["\']([^"\']+)["\']'
            ]

            for pattern in source_patterns:
                matches = re.findall(pattern, video_tag, re.IGNORECASE)
                for match in matches:
                    absolute_url = urljoin(base_url, match)
                    if VideoLinkExtractor._is_video_url(absolute_url):
                        video_links.add(absolute_url)

        return list(video_links)

    @staticmethod
    def _is_video_url(url: str) -> bool:
        """Check if URL appears to be a video link."""
        try:
            parsed = urlparse(url)

            # Check file extension
            path_lower = parsed.path.lower()
            if any(path_lower.endswith(ext) for ext in VideoLinkExtractor.VIDEO_EXTENSIONS):
                return True

            # Check video hosting domains
            domain = parsed.netloc.lower()
            if any(video_domain in domain for video_domain in VideoLinkExtractor.VIDEO_DOMAINS):
                return True

            # Check query parameters for video indicators
            query_lower = parsed.query.lower()
            video_indicators = ['video', 'v=', 'watch', 'stream', 'media']
            if any(indicator in query_lower for indicator in video_indicators):
                return True

            return False

        except Exception:
            return False


class WebCrawler:
    """
    Web crawler for discovering pages and extracting video links.

    Uses Crawlee with Playwright for JavaScript-rendered content support.
    """

    def __init__(self, session: CrawlSession):
        """
        Initialize crawler with session configuration.

        Args:
            session: CrawlSession with crawling parameters
        """
        self.session = session
        self.discovered_pages: Dict[str, Page] = {}
        self.video_resources: List[VideoResource] = []
        self.link_pattern = re.compile(session.link_pattern)

        # Setup logging
        self.logger = logging.getLogger(__name__)

        # Crawlee setup
        self.crawler = None
        self.router = None

        if PlaywrightCrawler is not None:
            self._setup_crawlee()
        else:
            self.logger.warning("Crawlee not available, using fallback crawler")

    def _setup_crawlee(self):
        """Setup Crawlee crawler with configuration."""
        self.router = Router[PlaywrightHttpClient.Context]()

        # Configure crawler options
        crawler_options = {
            'max_requests_per_crawl': 1000,  # Reasonable limit
            'max_request_retries': self.session.retries,
            'min_concurrency': 1,
            'max_concurrency': self.session.concurrency,
            'request_handler_timeout': self.session.timeout * 1000,  # Convert to ms
        }

        self.crawler = PlaywrightCrawler(
            router=self.router,
            **crawler_options
        )

        # Setup route handlers
        self._setup_route_handlers()

    def _setup_route_handlers(self):
        """Setup Crawlee route handlers."""
        if self.router is None:
            return

        @self.router.default_handler
        async def handle_page(context: PlaywrightHttpClient.Context):
            """Handle page crawling."""
            await self._handle_page_crawl(context)

    async def _handle_page_crawl(self, context):
        """
        Handle individual page crawling.

        Args:
            context: Crawlee context with page and request info
        """
        request = context.request
        page_playwright = context.page

        try:
            # Create or get page entity
            page = self.discovered_pages.get(request.url)
            if page is None:
                page = Page(url=request.url, depth=0)  # TODO: Calculate actual depth
                self.discovered_pages[request.url] = page

            page.set_status(PageStatus.CRAWLING)

            # Get page content
            content = await page_playwright.content()

            # Extract links
            links = await self._extract_page_links(page_playwright, request.url)

            # Extract video links
            video_links = VideoLinkExtractor.extract_video_links(content, request.url)

            # Update page with findings
            for link in links:
                page.add_video_link(link)

            for video_url in video_links:
                page.add_video_link(video_url)

                # Create VideoResource
                video_resource = VideoResource(
                    original_url=video_url,
                    source_page=request.url
                )
                self.video_resources.append(video_resource)

            # Add matching links to crawl queue
            for link in links:
                if self.link_pattern.match(link):
                    # Add delay between requests
                    if self.session.delay > 0:
                        await asyncio.sleep(self.session.delay)

                    # Enqueue link for crawling
                    if self.crawler:
                        await context.enqueue_links([link])

            page.set_status(PageStatus.COMPLETED)

        except Exception as e:
            self.logger.error(f"Error crawling {request.url}: {e}")
            page.set_status(PageStatus.ERROR, str(e))

    async def _extract_page_links(self, page_playwright, base_url: str) -> List[str]:
        """
        Extract links from page using Playwright.

        Args:
            page_playwright: Playwright page object
            base_url: Base URL for resolving relative links

        Returns:
            List of absolute URLs found on the page
        """
        try:
            # Get all links
            link_elements = await page_playwright.query_selector_all('a[href]')

            links = []
            for element in link_elements:
                href = await element.get_attribute('href')
                if href:
                    absolute_url = urljoin(base_url, href)
                    links.append(absolute_url)

            return links

        except Exception as e:
            self.logger.error(f"Error extracting links from {base_url}: {e}")
            return []

    async def crawl(self) -> List[VideoResource]:
        """
        Start crawling from the session's start URL.

        Returns:
            List of discovered VideoResource objects
        """
        if self.crawler is not None:
            # Use Crawlee crawler
            await self.crawler.run([self.session.start_url])
        else:
            # Fallback crawler implementation
            await self._fallback_crawl()

        return self.video_resources

    async def _fallback_crawl(self):
        """
        Fallback crawler implementation when Crawlee is not available.

        Uses basic HTTP requests and BeautifulSoup for simple crawling.
        """
        try:
            import aiohttp
            from bs4 import BeautifulSoup

            async with aiohttp.ClientSession() as session:
                await self._crawl_url_fallback(session, self.session.start_url, depth=0)
        except ImportError:
            self.logger.error("aiohttp and BeautifulSoup required for fallback crawler")
            raise CrawlerError("Required dependencies not available for crawling")

    async def _crawl_url_fallback(self, session, url: str, depth: int, max_depth: int = 3):
        """
        Crawl a single URL using fallback implementation.

        Args:
            session: aiohttp session
            url: URL to crawl
            depth: Current crawling depth
            max_depth: Maximum depth to crawl
        """
        if depth > max_depth or url in self.discovered_pages:
            return

        try:
            # Create page entity
            page = Page(url=url, depth=depth)
            self.discovered_pages[url] = page
            page.set_status(PageStatus.CRAWLING)

            # Add delay
            if self.session.delay > 0 and depth > 0:
                await asyncio.sleep(self.session.delay)

            # Fetch page
            async with session.get(url, timeout=self.session.timeout) as response:
                if response.status == 200:
                    content = await response.text()

                    # Parse with BeautifulSoup
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(content, 'html.parser')

                    # Extract links
                    links = []
                    for link_tag in soup.find_all('a', href=True):
                        href = link_tag['href']
                        absolute_url = urljoin(url, href)
                        links.append(absolute_url)

                    # Extract video links
                    video_links = VideoLinkExtractor.extract_video_links(content, url)

                    # Update page
                    for link in links:
                        page.add_video_link(link)

                    for video_url in video_links:
                        page.add_video_link(video_url)

                        # Create VideoResource
                        video_resource = VideoResource(
                            original_url=video_url,
                            source_page=url
                        )
                        self.video_resources.append(video_resource)

                    # Crawl matching links
                    for link in links:
                        if self.link_pattern.match(link):
                            await self._crawl_url_fallback(session, link, depth + 1, max_depth)

                    page.set_status(PageStatus.COMPLETED)
                else:
                    page.set_status(PageStatus.ERROR, f"HTTP {response.status}")

        except Exception as e:
            self.logger.error(f"Error in fallback crawl of {url}: {e}")
            page.set_status(PageStatus.ERROR, str(e))

    async def discover_pages(self) -> List[Page]:
        """
        Discover pages by crawling from start URL.

        Returns:
            List of discovered Page objects
        """
        await self.crawl()
        return list(self.discovered_pages.values())

    async def extract_video_links(self, page: Page) -> List[str]:
        """
        Extract video links from a specific page.

        Args:
            page: Page object to extract videos from

        Returns:
            List of video URLs found on the page
        """
        # This method is primarily for testing and manual extraction
        # In normal operation, video links are extracted during crawling
        return page.video_links

    def get_discovered_videos(self) -> List[VideoResource]:
        """
        Get all discovered video resources.

        Returns:
            List of VideoResource objects discovered during crawling
        """
        return self.video_resources

    def get_crawl_statistics(self) -> Dict[str, Any]:
        """
        Get crawling statistics.

        Returns:
            Dictionary with crawling statistics
        """
        total_pages = len(self.discovered_pages)
        completed_pages = sum(1 for p in self.discovered_pages.values() if p.status == PageStatus.COMPLETED)
        error_pages = sum(1 for p in self.discovered_pages.values() if p.status == PageStatus.ERROR)
        total_videos = len(self.video_resources)

        return {
            'total_pages': total_pages,
            'completed_pages': completed_pages,
            'error_pages': error_pages,
            'total_videos': total_videos,
            'pages_by_status': {
                status.value: sum(1 for p in self.discovered_pages.values() if p.status == status)
                for status in PageStatus
            }
        }


class CrawlerError(Exception):
    """Base exception for crawler errors."""
    pass


class CrawlerConfigError(CrawlerError):
    """Exception for crawler configuration errors."""
    pass


class CrawlerNetworkError(CrawlerError):
    """Exception for network-related crawler errors."""
    pass
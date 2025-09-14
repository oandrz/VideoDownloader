# Video Downloader

A Python CLI tool that crawls websites to discover and download video content. The tool follows links matching user-specified regex patterns, extracts videos from discovered pages, and saves them locally with a detailed manifest.

## Installation

### Prerequisites
- Python 3.9+ (recommended: 3.11)
- At least 1GB free disk space
- Internet connection for downloading videos

### Install from Source
```bash
git clone <repository-url>
cd video-downloader
pip install -e .
```

### Install Browser Dependencies
```bash
python -m playwright install
```

## Quick Start

```bash
# Download all videos from a course website
video-downloader "https://example.com/course" ".*lesson.*\.html$" ./course-videos
```

## Features

- Web crawling with JavaScript rendering support (Playwright)
- Video extraction from 1000+ sites (yt-dlp)
- Concurrent downloads with configurable limits
- Comprehensive manifest generation
- Cross-platform compatibility (Linux, macOS, Windows)
- Respectful crawling with rate limiting and robots.txt compliance

## Development

### Setup
```bash
pip install -e ".[dev]"
python -m playwright install
```

### Testing
```bash
pytest
```

### Code Quality
```bash
black src/ tests/
mypy src/
```

## License

MIT License - see LICENSE file for details.
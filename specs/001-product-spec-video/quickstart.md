# Quickstart Guide: Video Downloader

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

### Install Browser Dependencies (if using Playwright crawling)
```bash
python -m playwright install
```

## Basic Usage

### Simple Example
Download all videos from a course website and its lesson pages:

```bash
video-downloader "https://example.com/course" ".*lesson.*\.html$" ./course-videos
```

This command will:
1. Start crawling from `https://example.com/course`
2. Follow only links matching the pattern `.*lesson.*\.html$`
3. Save all discovered videos to `./course-videos/`
4. Generate a manifest file with download results

### Common Patterns

#### Download from Gallery Site
```bash
# Follow gallery and photo pages
video-downloader "https://gallery.example.com" "(gallery|photo)" ./gallery-videos
```

#### Follow All Links on Domain
```bash
# Match any HTML page on the same domain
video-downloader "https://tutorials.example.com" "https://tutorials\.example\.com.*\.html" ./tutorials
```

#### Download from News Site
```bash
# Follow article links from news site
video-downloader "https://news.example.com" ".*article.*" ./news-videos --delay 2
```

## Configuration Options

### Concurrency Control
```bash
# Use 8 concurrent downloads (default: 4)
video-downloader "https://example.com" ".*" ./videos --concurrency 8

# Single-threaded downloads (more polite to servers)
video-downloader "https://example.com" ".*" ./videos --concurrency 1
```

### Rate Limiting
```bash
# Wait 3 seconds between requests (default: 1 second)
video-downloader "https://example.com" ".*" ./videos --delay 3

# Faster crawling (use responsibly)
video-downloader "https://example.com" ".*" ./videos --delay 0.5
```

### Output Options
```bash
# Verbose output with detailed progress
video-downloader "https://example.com" ".*" ./videos --verbose

# Quiet mode (minimal output)
video-downloader "https://example.com" ".*" ./videos --quiet

# CSV manifest instead of JSON
video-downloader "https://example.com" ".*" ./videos --format csv
```

### Discovery Only (No Downloads)
```bash
# Find videos without downloading them
video-downloader "https://example.com" ".*" ./videos --dry-run
```

## Regular Expression Examples

### Common Link Patterns

| Pattern | Description | Example URLs Matched |
|---------|-------------|---------------------|
| `.*\.html$` | All HTML pages | `page1.html`, `dir/page2.html` |
| `.*lesson.*` | Pages containing "lesson" | `/lesson1.html`, `/course/lesson-intro` |
| `page[0-9]+` | Numbered pages | `page1`, `page2`, `page10` |
| `(category|product)` | Category or product pages | `/category/tech`, `/product/item1` |
| `https://example\.com/.*` | Same domain only | Any page on example.com |

### Regex Tips
- Use `.*` to match any characters
- Use `\.` to match literal dots in URLs
- Use `[0-9]+` to match one or more digits
- Use `(option1|option2)` to match either option
- Test your regex at https://regex101.com before running

## Expected Output

### During Execution
```
Starting crawl from: https://example.com/course
Link pattern: .*lesson.*\.html$
Destination: ./course-videos
Concurrency: 4 downloads

Crawling pages... [████████████████████] 12/12 (100%)
Found 8 videos across 12 pages

Downloading videos... [█████████████████   ] 7/8 (87%)
├─ video1.mp4 [████████████████████] 15.2MB/15.2MB
├─ lecture2.avi [███████████████████ ] 8.9MB/9.1MB
├─ demo.webm [████████████████████] 3.4MB/3.4MB
└─ ...

Session completed:
- Pages crawled: 12
- Videos discovered: 8
- Videos downloaded: 7
- Failed downloads: 1
- Total time: 1m 45s

Manifest saved to: ./course-videos/manifest.json
```

### File Structure After Completion
```
course-videos/
├── video1.mp4          # Downloaded video files
├── lecture2.avi
├── demo.webm
├── tutorial_1.mp4      # Renamed duplicate
├── tutorial_2.mp4      # Renamed duplicate
└── manifest.json       # Complete download record
```

### Manifest File Contents
```json
{
  "session": {
    "session_id": "abc123",
    "start_url": "https://example.com/course",
    "link_pattern": ".*lesson.*\\.html$",
    "total_videos": 8,
    "downloaded_videos": 7,
    "failed_downloads": 1
  },
  "videos": [
    {
      "original_url": "https://example.com/videos/video1.mp4",
      "local_path": "video1.mp4",
      "file_size": 15728640,
      "success": true,
      "page_source": "https://example.com/lesson1.html"
    }
  ]
}
```

## Troubleshooting

### Common Issues

#### "Permission denied" Error
```bash
# Check directory permissions
ls -la ./destination-dir
chmod 755 ./destination-dir
```

#### "Invalid regular expression" Error
```bash
# Test your regex pattern first
python -c "import re; re.compile('your-pattern-here')"
```

#### "No videos found"
- Check if pages contain video elements
- Try `--dry-run` to see discovered videos
- Use `--verbose` to see crawling details
- Verify link pattern matches expected pages

#### Downloads Failing
```bash
# Increase retry attempts
video-downloader "url" "pattern" ./dir --retries 5

# Slow down requests
video-downloader "url" "pattern" ./dir --delay 2

# Reduce concurrency
video-downloader "url" "pattern" ./dir --concurrency 2
```

#### Large Number of Pages
```bash
# For sites with many pages, use specific patterns
video-downloader "https://example.com" "lesson[1-5]\.html" ./videos
```

### Getting Help
```bash
# Show all available options
video-downloader --help

# Check version
video-downloader --version
```

## Advanced Usage

### Integration with Scripts
```bash
#!/bin/bash
# Download videos from multiple sources
sources=(
    "https://site1.com .*course.* ./site1-videos"
    "https://site2.com .*tutorial.* ./site2-videos"
)

for source in "${sources[@]}"; do
    video-downloader $source --quiet
done

# Combine manifests
python -c "
import json, glob
manifests = []
for file in glob.glob('*/manifest.json'):
    with open(file) as f:
        manifests.extend(json.load(f)['videos'])
with open('combined-manifest.json', 'w') as f:
    json.dump({'videos': manifests}, f, indent=2)
"
```

This quickstart guide provides everything users need to get up and running quickly while demonstrating the most common use cases and configurations.
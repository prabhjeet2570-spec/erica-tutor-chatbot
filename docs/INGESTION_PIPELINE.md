# Data Ingestion Pipeline Documentation

## Overview

The data ingestion pipeline for Erica is responsible for scraping, processing, and storing all course content from multiple sources (web pages, YouTube videos, PDFs) into the PostgreSQL database for later GraphRAG processing.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Ingestion Pipeline                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐ │
│  │ Web Scraper  │    │   YouTube    │    │     PDF      │ │
│  │              │    │  Processor   │    │  Processor   │ │
│  │ BeautifulSoup│    │ distil-whisper│   │  PyPDF2     │ │
│  └──────┬───────┘    └──────┬───────┘    └──────┬───────┘ │
│         │                   │                    │          │
│         └───────────────────┼────────────────────┘          │
│                             ↓                                │
│                  ┌──────────────────┐                       │
│                  │ Raw Content      │                       │
│                  │ Storage          │                       │
│                  │ (PostgreSQL)     │                       │
│                  └──────────────────┘                       │
└─────────────────────────────────────────────────────────────┘
```

## Components

### 1. Database Layer (`src/storage/database.py`)

**Classes:**
- `Database`: Async PostgreSQL connection manager with pooling
- `RawContentStorage`: CRUD operations for raw content with deduplication

**Key Features:**
- Connection pooling for efficient database access
- Content deduplication using MD5 hashing
- Automatic metadata extraction and storage
- Support for all content types (web, video, pdf, slide)

### 2. Web Scraper (`src/scraper/web_scraper.py`)

**Classes:**
- `WebScraper`: Async web scraper with rate limiting and retries
- `ScrapedPage`: Data container for scraped pages

**Key Features:**
- Concurrent scraping with configurable limits
- Rate limiting to respect server resources
- Automatic retry with exponential backoff
- Link extraction and normalization
- Metadata extraction from HTML
- Clean text extraction (removes scripts, styles, nav, etc.)

**Usage:**
```python
async with WebScraper(config) as scraper:
    pages = await scraper.scrape_site(
        start_url="https://example.com",
        max_pages=100,
        follow_links=True
    )
```

### 3. Content Processors (`src/scraper/content_processors.py`)

**Classes:**
- `YouTubeProcessor`: Downloads and transcribes videos using distil-whisper
- `PDFProcessor`: Downloads and extracts text from PDFs
- `ContentProcessorFactory`: Factory for content type detection and processing

**Key Features:**

#### YouTube Processing:
- Downloads audio using yt-dlp
- Transcribes using distil-whisper/distil-large-v2
- Extracts timestamps for each segment
- Supports GPU acceleration (if available)

#### PDF Processing:
- Downloads PDFs to local storage
- Extracts text using PyPDF2 or pdfplumber
- Preserves page numbers
- Extracts PDF metadata

**Usage:**
```python
processor = YouTubeProcessor(config)
transcript = await processor.process_video("https://youtube.com/watch?v=...")
```

### 4. Ingestion Pipeline (`src/scraper/ingestion_pipeline.py`)

**Classes:**
- `IngestionPipeline`: Main orchestrator that coordinates all components

**Key Features:**
- Automatic content type detection
- Deduplication checking before storage
- Statistics tracking (pages scraped, videos processed, errors, etc.)
- Support for full site scraping or targeted URL lists
- Embedded content discovery (finds videos/PDFs in web pages)

**Usage:**
```python
async with IngestionPipeline(config) as pipeline:
    stats = await pipeline.scrape_site(
        max_pages=None,  # Unlimited
        follow_links=True,
        process_embedded_content=True
    )
    pipeline.print_statistics()
```

## Command-Line Interface

The `scripts/run_ingestion.py` script provides a CLI for running the pipeline:

### Basic Commands

```bash
# Full site scrape
python scripts/run_ingestion.py --full-scrape

# Scrape with limit
python scripts/run_ingestion.py --full-scrape --max-pages 10

# Process single URL
python scripts/run_ingestion.py --url "https://example.com/page"

# Process URLs from file
python scripts/run_ingestion.py --url-list urls.txt

# Show database statistics
python scripts/run_ingestion.py --stats

# With custom config and logging
python scripts/run_ingestion.py --full-scrape --config my_config.yaml --log-level DEBUG --log-file ingestion.log
```

### URL List Format

Create a text file with one URL per line:
```
# urls.txt
https://example.com/page1
https://example.com/page2
https://youtube.com/watch?v=abc123
https://example.com/document.pdf
```

## Configuration

Key configuration options in `config.yaml`:

```yaml
database:
  host: localhost
  port: 5432
  database: erica_db
  user: erica
  password: ${DB_PASSWORD}
  pool_size: 10

scraper:
  base_url: "https://pantelis.github.io/courses/ai/"
  max_concurrent_requests: 5
  request_timeout: 30
  retry_attempts: 3
  rate_limit_delay: 1.0
  user_agent: "EricaBot/1.0"
  
  # Content type flags
  scrape_web_pages: true
  scrape_videos: true
  scrape_pdfs: true
  
  # Storage
  download_dir: "./data/raw"
  cache_dir: "./data/cache"
```

## Database Schema

### raw_content Table

```sql
CREATE TABLE raw_content (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    content_type VARCHAR(50) NOT NULL, -- 'web', 'video', 'pdf', 'slide'
    title TEXT,
    raw_content TEXT,
    metadata JSONB,
    content_hash VARCHAR(64) NOT NULL,
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Metadata Structure

**Web Pages:**
```json
{
  "description": "Page description",
  "keywords": "keyword1, keyword2",
  "html_length": 50000,
  "text_length": 10000,
  "link_count": 25,
  "image_count": 5,
  "links": ["url1", "url2"],
  "images": ["img1.jpg", "img2.png"]
}
```

**Videos:**
```json
{
  "platform": "youtube",
  "video_id": "abc123",
  "duration": 1234.5,
  "num_segments": 50,
  "audio_path": "/path/to/audio.mp3",
  "segments": [
    {"text": "...", "start": 0.0, "end": 30.0},
    {"text": "...", "start": 30.0, "end": 60.0}
  ]
}
```

**PDFs:**
```json
{
  "num_pages": 25,
  "extractor": "PyPDF2",
  "title": "Document Title",
  "author": "Author Name",
  "subject": "Subject"
}
```

## Performance Considerations

### Scraping Speed

- **Web pages**: ~1 page/second (with rate limiting)
- **Videos**: 5-10 minutes per video (download + transcription)
- **PDFs**: 10-30 seconds per document

### Resource Usage

- **CPU**: Video transcription is CPU-intensive (use GPU if available)
- **Memory**: distil-whisper model requires ~2-4 GB RAM
- **Disk**: Videos and PDFs are cached locally (~100 MB per video)
- **Database**: ~100 KB per page, ~1-5 MB per video transcript

### Optimization Tips

1. **Use GPU for transcription**: Set `device=0` in YouTubeProcessor
2. **Adjust concurrency**: Increase `max_concurrent_requests` for faster scraping
3. **Selective processing**: Use URL lists instead of full scraping
4. **Cache management**: Periodically clean `data/raw/` directory

## Error Handling

The pipeline implements robust error handling:

1. **Network errors**: Automatic retry with exponential backoff
2. **Timeouts**: Configurable timeouts for requests
3. **Duplicate content**: Automatic detection via content hashing
4. **Partial failures**: Individual URL failures don't stop the pipeline
5. **Logging**: Comprehensive logging at INFO and DEBUG levels

## Deduplication

Content is deduplicated at two levels:

1. **URL-based**: Same URL won't be scraped twice
2. **Content-based**: Same content with different URLs is detected via MD5 hash

## Monitoring

### During Execution

```
2025-12-02 01:00:00 - INFO - Ingestion pipeline started
2025-12-02 01:00:01 - INFO - Successfully fetched: https://example.com/page1
2025-12-02 01:00:01 - INFO - Stored web page: Introduction (ID: 1)
2025-12-02 01:00:02 - INFO - Scraped 1 pages: https://example.com/page1
...
```

### Final Statistics

```
=== Ingestion Statistics ===
Pages scraped: 150
Pages stored: 145
Videos processed: 12
PDFs processed: 8
Duplicates skipped: 5
Errors: 2
===========================

Database Statistics:
  Total content items: 165
  Unique content: 165
  Duplicates: 0
  Table size: 45 MB

Content by type:
  web: 145
  video: 12
  pdf: 8
```

## Troubleshooting

### Common Issues

**1. Database connection errors**
```bash
# Check if PostgreSQL is running
docker-compose ps

# Check connection
python scripts/test_connection.py
```

**2. yt-dlp errors**
```bash
# Update yt-dlp
pip install --upgrade yt-dlp

# Test manually
yt-dlp "https://youtube.com/watch?v=..."
```

**3. distil-whisper out of memory**
```python
# Use smaller model
self._whisper_model = pipeline(
    "automatic-speech-recognition",
    model="distil-whisper/distil-medium.en",  # Smaller model
    device=-1
)
```

**4. PDF extraction errors**
```bash
# Install both PDF libraries
pip install PyPDF2 pdfplumber
```

## Best Practices

1. **Start small**: Test with `--max-pages 5` before full scrape
2. **Use rate limiting**: Respect target server with `rate_limit_delay`
3. **Monitor resources**: Watch CPU/memory during video processing
4. **Check logs**: Review logs for errors and warnings
5. **Backup database**: Take database snapshots before large ingestion runs
6. **Test URLs first**: Validate a few URLs with `--url` before batch processing

## Integration with GraphRAG

After ingestion, the raw content is processed by the GraphRAG pipeline:

```
Raw Content → Chunking → Entity Extraction → Graph Building → Community Reports
```

See the GraphRAG documentation for next steps.

## Future Enhancements

- [ ] Support for more video platforms (Vimeo, etc.)
- [ ] Slide deck extraction (PowerPoint, Google Slides)
- [ ] Image OCR for extracting text from images
- [ ] Incremental updates (re-scrape changed pages only)
- [ ] Parallel video transcription
- [ ] Web UI for monitoring ingestion progress
- [ ] Support for authentication-protected content

## API Reference

See inline documentation in source files:
- `src/storage/database.py`
- `src/scraper/web_scraper.py`
- `src/scraper/content_processors.py`
- `src/scraper/ingestion_pipeline.py`

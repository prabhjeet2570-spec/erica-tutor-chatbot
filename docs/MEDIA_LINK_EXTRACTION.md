# Media Link Extraction Feature

## Overview

The web scraper now automatically extracts and stores PDF links, video links, and external reference links found on each scraped page in the `raw_content` metadata field.

## Implementation Details

### New Methods in WebScraper

#### `extract_pdf_links(soup, base_url)`
- Extracts all PDF links from a page
- Normalizes relative URLs to absolute URLs
- Returns a deduplicated list of PDF URLs
- Uses the `is_pdf_url()` helper function to identify PDFs

#### `extract_video_links(soup, base_url)`
- Extracts video links from:
  - `<a>` tags linking to YouTube, Vimeo, etc.
  - `<iframe>` embeds (common for YouTube embeds)
- Supports multiple video platforms:
  - YouTube (youtube.com, youtu.be, youtube.com/embed)
  - Vimeo
- Returns a deduplicated list of video URLs

#### `extract_external_links(soup, base_url)`
- Extracts external reference links (links outside the main domain)
- Filters out links that are already categorized as PDFs or videos
- Only includes HTTP/HTTPS links
- Returns a deduplicated list of external URLs
- Useful for tracking references to:
  - Documentation sites
  - Research papers (arXiv, etc.)
  - Code repositories (GitHub, GitLab, etc.)
  - Wikipedia articles
  - Other educational resources

### Metadata Storage

When a page is scraped, the following fields are automatically added to the metadata:

```python
metadata = {
    # ... existing metadata fields ...
    'pdf_links': ['url1.pdf', 'url2.pdf', ...],
    'pdf_count': 2,
    'video_links': ['video_url1', 'video_url2', ...],
    'video_count': 2,
    'external_links': ['https://example.org/resource', ...],
    'external_count': 1
}
```

### Database Storage

The metadata is stored in the `raw_content` table as a JSONB field, allowing:
- Efficient querying of pages with PDFs or videos
- Easy access to the list of links for each page
- No schema changes required

## Usage

### Automatic Extraction

When scraping a site, PDF and video links are automatically extracted:

```python
async with IngestionPipeline(config) as pipeline:
    await pipeline.scrape_site(
        start_url='https://example.com',
        follow_links=True,
        process_embedded_content=True
    )
```

Each scraped page will have `pdf_links` and `video_links` in its metadata.

### Querying Pages with PDFs

```python
# Find pages with PDF links
query = """
SELECT url, title, metadata 
FROM raw_content 
WHERE content_type = 'web' 
AND metadata ? 'pdf_links'
AND jsonb_array_length(metadata->'pdf_links') > 0
"""
```

### Querying Pages with Videos

```python
# Find pages with video links
query = """
SELECT url, title, metadata 
FROM raw_content 
WHERE content_type = 'web' 
AND metadata ? 'video_links'
AND jsonb_array_length(metadata->'video_links') > 0
"""
```

### Querying Pages with External References

```python
# Find pages with external reference links
query = """
SELECT url, title, metadata 
FROM raw_content 
WHERE content_type = 'web' 
AND metadata ? 'external_links'
AND jsonb_array_length(metadata->'external_links') > 0
"""
```

## Benefits

1. **Comprehensive Content Discovery**: Automatically identifies all supplementary materials
2. **Reference Tracking**: Know which pages reference which PDFs and videos
3. **Content Planning**: See what media needs to be processed separately
4. **User Context**: Provide users with links to related materials
5. **No Duplication**: PDFs and videos can be processed once and referenced multiple times

## Testing

Run the test suite to verify functionality:

```bash
python3 test_media_extraction.py
```

The test verifies:
- PDF link extraction from `<a>` tags
- Video link extraction from `<a>` tags
- Video link extraction from `<iframe>` embeds
- Proper URL normalization
- Deduplication of links

## Example Output

When a page with media and reference links is scraped:

```
Page: "Course Materials"
  URL: https://example.com/materials
  PDF Count: 3
  PDF Links:
    - https://example.com/lecture1.pdf
    - https://example.com/lecture2.pdf
    - https://example.com/syllabus.pdf
  Video Count: 2
  Video Links:
    - https://youtube.com/watch?v=abc123
    - https://youtu.be/def456
  External Count: 3
  External Links:
    - https://wikipedia.org/wiki/Machine_Learning
    - https://arxiv.org/abs/1234.5678
    - https://github.com/user/repo
```

## Future Enhancements

Potential improvements:
1. Extract link text/titles for better context
2. Support additional video platforms (Dailymotion, etc.)
3. Extract file sizes if available
4. Categorize PDFs by type (syllabus, lecture notes, etc.)
5. Extract video metadata (duration, thumbnail, etc.)

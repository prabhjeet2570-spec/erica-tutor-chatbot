# PDF Reference Handling

## Overview

PDFs are now stored as **references only** in the database, without downloading or parsing their content. This approach avoids potential parsing issues and keeps the storage lightweight.

## What Changed

### Before
- PDFs were downloaded to `data/raw/`
- Text was extracted using PyPDF2 or pdfplumber
- Full text content was stored in the database
- Could encounter parsing errors with complex PDFs

### After
- PDFs are **not downloaded** or parsed
- Only the URL and metadata are stored
- Each PDF entry contains:
  - URL: The original PDF link
  - Title: Extracted from filename
  - Text: `"PDF Reference: {url}"`
  - Metadata: `{'is_reference': True, 'filename': '{filename}'}`

## How It Works

### 1. PDF Detection
When a URL ending in `.pdf` is encountered:
```python
content_type = processor.get_content_type(url)  # Returns 'pdf'
```

### 2. Reference Creation
The `PDFProcessor.process_pdf()` method creates a reference object:
```python
PDFContent(
    url=url,
    title=title,  # Extracted from filename
    text=f"PDF Reference: {url}",
    num_pages=0,  # Unknown since not parsed
    metadata={
        'is_reference': True,
        'filename': filename
    }
)
```

### 3. Storage
The reference is stored in the `raw_content` table:
- `content_type`: `'pdf'`
- `raw_content`: `"PDF Reference: https://example.com/document.pdf"`
- `metadata`: Contains `is_reference: true` flag

## Database Schema

The existing `raw_content` table accommodates PDF references:

```sql
CREATE TABLE raw_content (
    id SERIAL PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    content_type VARCHAR(50) NOT NULL,  -- 'pdf' for references
    title TEXT,
    raw_content TEXT,  -- Contains "PDF Reference: {url}"
    metadata JSONB,  -- Contains {'is_reference': true}
    content_hash VARCHAR(32),
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Usage

### Automatic Processing During Site Scraping
```python
async with IngestionPipeline(config) as pipeline:
    await pipeline.scrape_site(
        follow_links=True,
        process_embedded_content=True  # Will store PDF references
    )
```

### Direct PDF URL Processing
```python
async with IngestionPipeline(config) as pipeline:
    # Process a single PDF URL
    content_id = await pipeline.process_url('https://example.com/doc.pdf')
```

### Querying PDF References
```python
# Get all PDF references
pdf_refs = await storage.get_by_type('pdf')

for pdf in pdf_refs:
    print(f"PDF: {pdf['title']}")
    print(f"URL: {pdf['url']}")
    print(f"Is Reference: {pdf['metadata']['is_reference']}")
```

## Benefits

1. **No Parsing Errors**: Avoids issues with complex or protected PDFs
2. **Faster Processing**: No download or text extraction overhead
3. **Lighter Storage**: Only URLs and metadata stored
4. **Cleaner Data**: No parsing artifacts or formatting issues
5. **Easier Maintenance**: No need to handle various PDF formats

## Future Enhancements

If PDF content parsing becomes necessary later, you can:
1. Keep the reference data as-is
2. Add an optional download/parsing step
3. Store parsed content separately while maintaining references
4. Toggle parsing on/off per PDF via metadata flags

## Testing

Run the test to verify PDF reference handling:
```bash
python test_pdf_reference.py
```

Expected output:
```
Testing PDF reference creation...

Processing: https://example.com/document.pdf
  ✓ Created reference
    Title: Document
    URL: https://example.com/document.pdf
    Text: PDF Reference: https://example.com/document.pdf
    Num Pages: 0
    Metadata: {'is_reference': True, 'filename': 'document.pdf'}
    ✓ All checks passed!

✓ All PDF reference tests passed!

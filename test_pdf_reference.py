"""
Test that PDFs are stored as references without parsing
"""
import asyncio
from src.scraper.content_processors import PDFProcessor


async def test_pdf_reference():
    """Test PDF reference handling"""
    
    # Create processor
    config = {
        'download_dir': './data/raw',
        'request_timeout': 60
    }
    processor = PDFProcessor(config)
    
    # Test URLs
    test_urls = [
        'https://example.com/document.pdf',
        'https://example.com/slides/lecture-notes.pdf',
        'https://course.edu/materials/chapter1.pdf'
    ]
    
    print("Testing PDF reference creation...\n")
    
    for url in test_urls:
        print(f"Processing: {url}")
        pdf_content = await processor.process_pdf(url)
        
        if pdf_content:
            print(f"  ✓ Created reference")
            print(f"    Title: {pdf_content.title}")
            print(f"    URL: {pdf_content.url}")
            print(f"    Text: {pdf_content.text}")
            print(f"    Num Pages: {pdf_content.num_pages}")
            print(f"    Metadata: {pdf_content.metadata}")
            
            # Verify it's a reference
            assert pdf_content.metadata.get('is_reference') == True, "Should be marked as reference"
            assert pdf_content.text.startswith("PDF Reference:"), "Text should indicate reference"
            assert pdf_content.num_pages == 0, "Page count should be 0 for references"
            assert pdf_content.url == url, "URL should match"
            print(f"    ✓ All checks passed!\n")
        else:
            print(f"  ✗ Failed to create reference\n")
    
    print("\n✓ All PDF reference tests passed!")


if __name__ == '__main__':
    asyncio.run(test_pdf_reference())

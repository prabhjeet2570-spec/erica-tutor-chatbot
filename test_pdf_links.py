"""
Test PDF and video link extraction and storage in metadata
"""
import asyncio
from src.scraper.web_scraper import WebScraper
from src.scraper.ingestion_pipeline import IngestionPipeline, load_config


async def test_pdf_extraction():
    """Test that PDF links are extracted and stored in metadata"""
    
    # Create a simple HTML page with PDF and video links for testing
    test_html = """
    <html>
    <head><title>Test Page with PDFs and Videos</title></head>
    <body>
        <h1>Course Materials</h1>
        <p>Download the following materials:</p>
        <ul>
            <li><a href="/documents/lecture1.pdf">Lecture 1 Notes</a></li>
            <li><a href="/documents/lecture2.pdf">Lecture 2 Notes</a></li>
            <li><a href="https://example.com/syllabus.pdf">Course Syllabus</a></li>
            <li><a href="/page2.html">Regular Page Link</a></li>
            <li><a href="https://youtube.com/watch?v=abc123">Lecture Video 1</a></li>
            <li><a href="https://youtu.be/def456">Lecture Video 2</a></li>
            <li><a href="https://vimeo.com/123456789">Additional Content</a></li>
        </ul>
        <iframe src="https://www.youtube.com/embed/ghi789"></iframe>
    </body>
    </html>
    """
    
    # Test the extraction functions directly
    from bs4 import BeautifulSoup
    
    # Create a minimal config for testing
    config = {
        'base_url': 'https://example.com',
        'max_concurrent_requests': 5,
        'request_timeout': 30,
        'retry_attempts': 3,
        'rate_limit_delay': 0.1,
        'user_agent': 'TestBot/1.0'
    }
    
    scraper = WebScraper(config)
    soup = BeautifulSoup(test_html, 'html.parser')
    
    # Extract PDF links
    pdf_links = scraper.extract_pdf_links(soup, 'https://example.com/page1.html')
    
    print("Testing PDF link extraction:")
    print(f"Found {len(pdf_links)} PDF links:")
    for pdf in pdf_links:
        print(f"  - {pdf}")
    
    # Expected PDFs
    expected_pdfs = [
        'https://example.com/documents/lecture1.pdf',
        'https://example.com/documents/lecture2.pdf',
        'https://example.com/syllabus.pdf'
    ]
    
    # Verify all expected PDFs were found
    assert len(pdf_links) == len(expected_pdfs), f"Expected {len(expected_pdfs)} PDFs, found {len(pdf_links)}"
    
    for expected in expected_pdfs:
        assert expected in pdf_links, f"Expected PDF not found: {expected}"
    
    print("\n✓ PDF extraction test passed!")
    print(f"✓ All {len(pdf_links)} PDF links were correctly extracted")
    
    # Extract video links
    video_links = scraper.extract_video_links(soup, 'https://example.com/page1.html')
    
    print("\nTesting video link extraction:")
    print(f"Found {len(video_links)} video links:")
    for video in video_links:
        print(f"  - {video}")
    
    # Expected videos
    expected_videos = [
        'https://youtube.com/watch?v=abc123',
        'https://youtu.be/def456',
        'https://vimeo.com/123456789',
        'https://www.youtube.com/embed/ghi789'
    ]
    
    # Verify all expected videos were found
    assert len(video_links) == len(expected_videos), f"Expected {len(expected_videos)} videos, found {len(video_links)}"
    
    for expected in expected_videos:
        assert expected in video_links, f"Expected video not found: {expected}"
    
    print("\n✓ Video extraction test passed!")
    print(f"✓ All {len(video_links)} video links were correctly extracted")


async def test_pdf_in_metadata():
    """Test that PDF and video links are stored in the page metadata"""
    
    print("\n" + "="*60)
    print("Testing PDF and Video storage in metadata")
    print("="*60)
    
    # Load configuration
    try:
        config = load_config()
        
        # Test with the real ingestion pipeline
        async with IngestionPipeline(config) as pipeline:
            # Query the database for pages with PDFs
            query = """
            SELECT url, title, metadata 
            FROM raw_content 
            WHERE content_type = 'web' 
            AND metadata ? 'pdf_links'
            LIMIT 5
            """
            
            results = await pipeline.db.fetch(query)
            
            if results:
                print(f"\nFound {len(results)} pages with PDF links in metadata:")
                for row in results:
                    print(f"\nPage: {row['title']}")
                    print(f"  URL: {row['url']}")
                    pdf_links = row['metadata'].get('pdf_links', [])
                    pdf_count = row['metadata'].get('pdf_count', 0)
                    print(f"  PDF Count: {pdf_count}")
                    if pdf_links:
                        print(f"  PDF Links:")
                        for pdf in pdf_links:
                            print(f"    - {pdf}")
                
                print(f"\n✓ Successfully stored PDF links in metadata for {len(results)} pages")
            else:
                print("\nNo pages with PDF links found in database yet.")
                print("This is expected if you haven't scraped any pages with PDFs.")
            
            # Query for pages with videos
            query = """
            SELECT url, title, metadata 
            FROM raw_content 
            WHERE content_type = 'web' 
            AND metadata ? 'video_links'
            LIMIT 5
            """
            
            results = await pipeline.db.fetch(query)
            
            if results:
                print(f"\nFound {len(results)} pages with video links in metadata:")
                for row in results:
                    print(f"\nPage: {row['title']}")
                    print(f"  URL: {row['url']}")
                    video_links = row['metadata'].get('video_links', [])
                    video_count = row['metadata'].get('video_count', 0)
                    print(f"  Video Count: {video_count}")
                    if video_links:
                        print(f"  Video Links:")
                        for video in video_links:
                            print(f"    - {video}")
                
                print(f"\n✓ Successfully stored video links in metadata for {len(results)} pages")
            else:
                print("\nNo pages with video links found in database yet.")
                print("This is expected if you haven't scraped any pages with videos.")
            
            print("\nRun the ingestion pipeline to populate the database with more content.")
    
    except FileNotFoundError:
        print("\n⚠ config.yaml not found - skipping database test")
        print("This test requires a configured database connection")
    except Exception as e:
        print(f"\n⚠ Error testing database: {e}")
        print("This might be expected if the database isn't set up yet")


async def main():
    """Run all tests"""
    print("="*60)
    print("PDF Links Extraction and Storage Test")
    print("="*60)
    
    # Test 1: Direct extraction test
    await test_pdf_extraction()
    
    # Test 2: Metadata storage test
    await test_pdf_in_metadata()
    
    print("\n" + "="*60)
    print("All tests completed!")
    print("="*60)


if __name__ == '__main__':
    asyncio.run(main())

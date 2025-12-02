"""
Test PDF and video link extraction from HTML
Simple test without database dependencies
"""
from bs4 import BeautifulSoup
from src.scraper.web_scraper import WebScraper


def test_pdf_and_video_extraction():
    """Test that PDF and video links are extracted correctly"""
    
    # Create a test HTML page with PDF, video, and external links
    test_html = """
    <html>
    <head><title>Test Page with PDFs, Videos, and References</title></head>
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
        
        <h2>External References</h2>
        <ul>
            <li><a href="https://wikipedia.org/wiki/Machine_Learning">Wikipedia Article</a></li>
            <li><a href="https://arxiv.org/abs/1234.5678">Research Paper</a></li>
            <li><a href="https://github.com/user/repo">GitHub Repository</a></li>
        </ul>
    </body>
    </html>
    """
    
    print("="*60)
    print("PDF and Video Link Extraction Test")
    print("="*60)
    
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
    
    # Test PDF extraction
    print("\n1. Testing PDF link extraction:")
    print("-" * 60)
    pdf_links = scraper.extract_pdf_links(soup, 'https://example.com/page1.html')
    
    print(f"Found {len(pdf_links)} PDF links:")
    for pdf in pdf_links:
        print(f"  ✓ {pdf}")
    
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
    
    print(f"\n✓ PDF extraction test PASSED!")
    print(f"  All {len(pdf_links)} PDF links were correctly extracted\n")
    
    # Test video extraction
    print("2. Testing video link extraction:")
    print("-" * 60)
    video_links = scraper.extract_video_links(soup, 'https://example.com/page1.html')
    
    print(f"Found {len(video_links)} video links:")
    for video in video_links:
        print(f"  ✓ {video}")
    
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
    
    print(f"\n✓ Video extraction test PASSED!")
    print(f"  All {len(video_links)} video links were correctly extracted\n")
    
    # Test external link extraction
    print("3. Testing external reference link extraction:")
    print("-" * 60)
    external_links = scraper.extract_external_links(soup, 'https://example.com/page1.html')
    
    print(f"Found {len(external_links)} external reference links:")
    for external in external_links:
        print(f"  ✓ {external}")
    
    # Expected external links
    expected_externals = [
        'https://wikipedia.org/wiki/Machine_Learning',
        'https://arxiv.org/abs/1234.5678',
        'https://github.com/user/repo'
    ]
    
    # Verify all expected external links were found
    assert len(external_links) == len(expected_externals), f"Expected {len(expected_externals)} external links, found {len(external_links)}"
    
    for expected in expected_externals:
        assert expected in external_links, f"Expected external link not found: {expected}"
    
    print(f"\n✓ External link extraction test PASSED!")
    print(f"  All {len(external_links)} external reference links were correctly extracted\n")
    
    # Summary
    print("="*60)
    print("SUMMARY")
    print("="*60)
    print(f"✓ PDF extraction: {len(pdf_links)} links found")
    print(f"✓ Video extraction: {len(video_links)} links found")
    print(f"✓ External link extraction: {len(external_links)} links found")
    print("\n✓ All tests PASSED!")
    print("="*60)
    
    return True


if __name__ == '__main__':
    try:
        test_pdf_and_video_extraction()
        print("\n✅ Test suite completed successfully!")
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        exit(1)

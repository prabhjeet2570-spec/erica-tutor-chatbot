"""
Test recursive scraping for pantelis.github.io URLs
Verifies that the scraper follows and scrapes pages from the pantelis.github.io domain
"""
import asyncio
from src.scraper.web_scraper import WebScraper
from urllib.parse import urlparse


async def test_recursive_scraping():
    """Test that scraper recursively follows pantelis.github.io links"""
    
    config = {
        'base_url': 'https://pantelis.github.io/courses/ai/in-person.html',
        'max_concurrent_requests': 3,
        'request_timeout': 30,
        'retry_attempts': 2,
        'rate_limit_delay': 0.5,
        'user_agent': 'TestBot/1.0'
    }
    
    async with WebScraper(config) as scraper:
        print("Starting recursive scraping test...")
        print(f"Base URL: {config['base_url']}")
        print("-" * 80)
        
        # Scrape up to 5 pages to test recursive behavior
        pages = await scraper.scrape_site(
            start_url=config['base_url'],
            max_pages=5,
            follow_links=True
        )
        
        print("\n" + "=" * 80)
        print(f"RESULTS: Scraped {len(pages)} pages")
        print("=" * 80)
        
        # Analyze scraped pages
        pantelis_pages = 0
        for i, page in enumerate(pages, 1):
            parsed = urlparse(page.url)
            is_pantelis = 'pantelis.github.io' in parsed.netloc
            
            if is_pantelis:
                pantelis_pages += 1
            
            print(f"\n{i}. {page.title}")
            print(f"   URL: {page.url}")
            print(f"   Domain: {parsed.netloc}")
            print(f"   Is Pantelis domain: {is_pantelis}")
            print(f"   Links found: {len(page.links)}")
            
            # Show first few links from this page
            if page.links:
                print(f"   Sample links from this page:")
                for link in page.links[:3]:
                    link_parsed = urlparse(link)
                    print(f"     - {link_parsed.netloc}{link_parsed.path[:50]}")
        
        print("\n" + "=" * 80)
        print(f"Total pantelis.github.io pages: {pantelis_pages}/{len(pages)}")
        print("=" * 80)
        
        # Verify recursive behavior
        if len(pages) > 1:
            print("\n✓ SUCCESS: Scraper is following links recursively")
        else:
            print("\n✗ WARNING: Only 1 page scraped - may not be following links")
        
        return pages


if __name__ == '__main__':
    asyncio.run(test_recursive_scraping())

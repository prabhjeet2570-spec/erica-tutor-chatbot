#!/usr/bin/env python3
"""
Diagnostic script to check what content types are available on the target site
"""
import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.scraper.web_scraper import WebScraper
from src.scraper.ingestion_pipeline import load_config
import re


async def diagnose_site():
    """
    Diagnose what content is available on the site
    """
    print("=" * 80)
    print("CONTENT DISCOVERY DIAGNOSTIC")
    print("=" * 80)
    
    config = load_config()
    scraper = WebScraper(config['scraper'])
    
    try:
        await scraper.start()
        
        # Scrape more pages to find content
        print(f"\nScraping site from: {config['scraper']['base_url']}")
        print("Limiting to 20 pages for diagnostic purposes...\n")
        
        pages = await scraper.scrape_site(
            max_pages=20,
            follow_links=True
        )
        
        print(f"\n{'-' * 80}")
        print(f"SUMMARY: Scraped {len(pages)} pages")
        print(f"{'-' * 80}\n")
        
        # Analyze content
        video_links = set()
        pdf_links = set()
        youtube_patterns = [
            r'youtube\.com/watch\?v=',
            r'youtu\.be/',
            r'youtube\.com/embed/',
            r'<iframe[^>]*youtube\.com',
        ]
        
        for page in pages:
            # Check for YouTube videos
            for pattern in youtube_patterns:
                if re.search(pattern, page.content, re.IGNORECASE):
                    # Extract the actual video URLs
                    matches = re.findall(r'https?://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([a-zA-Z0-9_-]+)', page.content)
                    for match in matches:
                        video_links.add(f"https://www.youtube.com/watch?v={match}")
            
            # Check for PDF links
            for link in page.links:
                if link.lower().endswith('.pdf'):
                    pdf_links.add(link)
        
        # Report findings
        print(f"VIDEO LINKS FOUND: {len(video_links)}")
        if video_links:
            for i, link in enumerate(list(video_links)[:10], 1):
                print(f"  {i}. {link}")
            if len(video_links) > 10:
                print(f"  ... and {len(video_links) - 10} more")
        else:
            print("  No YouTube video links found in scraped pages")
        
        print(f"\nPDF LINKS FOUND: {len(pdf_links)}")
        if pdf_links:
            for i, link in enumerate(list(pdf_links)[:10], 1):
                print(f"  {i}. {link}")
            if len(pdf_links) > 10:
                print(f"  ... and {len(pdf_links) - 10} more")
        else:
            print("  No PDF links found in scraped pages")
        
        # Show page types
        print(f"\nPAGES SCRAPED:")
        for i, page in enumerate(pages[:10], 1):
            print(f"  {i}. {page.url}")
            print(f"     Title: {page.title}")
            print(f"     Links: {len(page.links)}, Content length: {len(page.content)} chars")
        
        if len(pages) > 10:
            print(f"  ... and {len(pages) - 10} more pages")
        
        # Recommendations
        print(f"\n{'-' * 80}")
        print("RECOMMENDATIONS:")
        print(f"{'-' * 80}")
        
        if not video_links and not pdf_links:
            print("""
1. The site may not contain YouTube videos or PDFs on the pages scraped so far

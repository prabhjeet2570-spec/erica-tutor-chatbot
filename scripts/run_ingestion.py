#!/usr/bin/env python3
"""
Command-line script to run the data ingestion pipeline
Usage: python scripts/run_ingestion.py [options]
"""
import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.scraper.ingestion_pipeline import IngestionPipeline, load_config


async def run_full_scrape(config_path: str, max_pages: int = None):
    """
    Run full site scraping
    
    Args:
        config_path: Path to config file
        max_pages: Maximum pages to scrape (None for unlimited)
    """
    print("Starting full site scrape")
    
    config = load_config(config_path)
    
    async with IngestionPipeline(config) as pipeline:
        await pipeline.scrape_site(
            max_pages=max_pages,
            follow_links=True,
            process_embedded_content=True
        )


async def run_url_list(config_path: str, urls_file: str):
    """
    Process specific list of URLs from file
    
    Args:
        config_path: Path to config file
        urls_file: Path to file containing URLs (one per line)
    """
    print(f"Processing URLs from: {urls_file}")
    
    # Load URLs from file
    urls = []
    with open(urls_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                urls.append(line)
    
    print(f"Loaded {len(urls)} URLs")
    
    config = load_config(config_path)
    
    async with IngestionPipeline(config) as pipeline:
        await pipeline.scrape_urls(urls)


async def run_single_url(config_path: str, url: str):
    """
    Process a single URL
    
    Args:
        config_path: Path to config file
        url: URL to process
    """
    print(f"Processing single URL: {url}")
    
    config = load_config(config_path)
    
    async with IngestionPipeline(config) as pipeline:
        content_id = await pipeline.process_url(url)
        
        if content_id:
            print(f"Successfully processed URL (Content ID: {content_id})")
        else:
            print(f"Failed to process URL or already exists")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Run data ingestion pipeline for Erica AI Course Tutor',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full site scrape
  python scripts/run_ingestion.py --full-scrape
  
  # Scrape with limit
  python scripts/run_ingestion.py --full-scrape --max-pages 10
  
  # Process single URL
  python scripts/run_ingestion.py --url "https://example.com/page"
  
  # Process URLs from file
  python scripts/run_ingestion.py --url-list urls.txt
  
        """
    )
    
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    
    parser.add_argument(
        '--full-scrape',
        action='store_true',
        help='Scrape entire site starting from base URL'
    )
    
    parser.add_argument(
        '--max-pages',
        type=int,
        default=None,
        help='Maximum number of pages to scrape (default: unlimited)'
    )
    
    parser.add_argument(
        '--url',
        type=str,
        help='Process a single URL'
    )
    
    parser.add_argument(
        '--url-list',
        type=str,
        help='Process URLs from a file (one URL per line)'
    )
    
    
    args = parser.parse_args()
    
    # Validate arguments
    actions = sum([
        args.full_scrape,
        args.url is not None,
        args.url_list is not None
    ])
    
    if actions == 0:
        parser.error("No action specified. Use --full-scrape, --url, or --url-list")
    elif actions > 1:
        parser.error("Please specify only one action at a time")
    
    # Run appropriate action
    try:
        if args.full_scrape:
            asyncio.run(run_full_scrape(args.config, args.max_pages))
        elif args.url:
            asyncio.run(run_single_url(args.config, args.url))
        elif args.url_list:
            asyncio.run(run_url_list(args.config, args.url_list))
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()

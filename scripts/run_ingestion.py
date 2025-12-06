#!/usr/bin/env python3
import argparse
import asyncio
import json
import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.scraper.ingestion_pipeline import IngestionPipeline, load_config


async def run_full_scrape(config_path: str, max_pages: int = None, follow_links: bool = True):
    config = load_config(config_path)
    
    async with IngestionPipeline(config) as pipeline:
        pages = await pipeline.scrape_site(
            max_pages=max_pages,
            follow_links=True
        )
        return pages


async def run_url_list(config_path: str, urls_file: str):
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
        return await pipeline.scrape_urls(urls)


async def run_single_url(config_path: str, url: str):
    print(f"Processing single URL: {url}")
    
    config = load_config(config_path)
    
    async with IngestionPipeline(config) as pipeline:
        pages = await pipeline.scrape_urls([url])
        return pages


def build_link_records(pages):
    records = []
    pages = pages or []
    for page in pages:
        source_url = getattr(page, "url", "")
        source_title = getattr(page, "title", "")
        metadata = getattr(page, "metadata", {}) or {}
        for link in metadata.get("links", []):
            link_url = (link or "").strip()
            if not link_url:
                continue
            records.append({
                "link_url": link_url,
                "source_url": source_url,
                "source_title": source_title,
            })
    return records


def write_link_records(link_records, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open('w', encoding='utf-8') as handle:
        json.dump(link_records or [], handle, ensure_ascii=False, indent=2)
    print(f"Saved {len(link_records or [])} link references to {output_path}")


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
        '--links-json',
        type=str,
        help='Optional path to write JSON summary of extracted links'
    )
    parser.add_argument(
        '--follow-links',
        action='store_true',
        help='Enable recursive link traversal'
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
    
    actions = sum([
        args.full_scrape,
        args.url is not None,
        args.url_list is not None
    ])
    
    if actions == 0:
        parser.error("No action specified. Use --full-scrape, --url, or --url-list")
    elif actions > 1:
        parser.error("Please specify only one action at a time")
    
    try:
        pages = []
        if args.full_scrape:
            pages = asyncio.run(run_full_scrape(args.config, args.max_pages, follow_links=args.follow_links))
        elif args.url:
            pages = asyncio.run(run_single_url(args.config, args.url))
        elif args.url_list:
            pages = asyncio.run(run_url_list(args.config, args.url_list))
        
        if args.links_json:
            link_records = build_link_records(pages)
            write_link_records(link_records, Path(args.links_json))
    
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

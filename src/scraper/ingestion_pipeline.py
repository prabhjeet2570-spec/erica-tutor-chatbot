"""
Ingestion pipeline orchestrator
Coordinates scraping, processing, and storage of course content
"""
import asyncio
from typing import Dict, Any, List, Optional
import yaml

from src.storage.database import Database, RawContentStorage
from src.scraper.web_scraper import WebScraper, ScrapedPage
from src.scraper.content_processors import (
    ContentProcessorFactory,
    VideoTranscript,
    PDFContent
)


class IngestionPipeline:
    """
    Main ingestion pipeline
    Orchestrates scraping, processing, and storage of all content types
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize ingestion pipeline
        
        Args:
            config: Configuration dict with database, scraper, etc. settings
        """
        self.config = config
        
        # Initialize components
        self.db = Database(config['database'])
        self.storage = RawContentStorage(self.db)
        self.web_scraper = WebScraper(config['scraper'])
        self.content_processor = ContentProcessorFactory(config['scraper'])
    
    async def start(self) -> None:
        """Initialize pipeline components"""
        await self.db.connect()
        await self.web_scraper.start()
        print("Ingestion pipeline started")
    
    async def close(self) -> None:
        """Close pipeline components"""
        await self.web_scraper.close()
        await self.db.disconnect()
        print("Ingestion pipeline closed")
    
    async def __aenter__(self):
        """Context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        await self.close()
    
    async def store_web_page(self, page: ScrapedPage) -> Optional[int]:
        """
        Store scraped web page
        
        Args:
            page: ScrapedPage object
            
        Returns:
            Content ID or None
        """
        try:
            # Check if already exists
            exists = await self.storage.check_exists(page.url)
            if exists:
                print(f"Page already exists: {page.url}")
                return None
            
            # Store content
            content_id = await self.storage.upsert_content(
                url=page.url,
                content_type='web',
                title=page.title,
                raw_content=page.content,
                metadata={
                    **page.metadata,
                    'links': page.links,
                    'images': page.images
                }
            )
            
            print(f"Stored web page: {page.title} (ID: {content_id})")
            return content_id
        
        except Exception as e:
            print(f"Error storing web page {page.url}: {e}")
            return None
    
    async def store_video_transcript(self, transcript: VideoTranscript) -> Optional[int]:
        """
        Store video transcript
        
        Args:
            transcript: VideoTranscript object
            
        Returns:
            Content ID or None
        """
        try:
            # Check if already exists
            exists = await self.storage.check_exists(transcript.url)
            if exists:
                print(f"Video already exists: {transcript.url}")
                return None
            
            # Format transcript with timestamps
            formatted_transcript = self._format_transcript(transcript)
            
            # Store content
            content_id = await self.storage.upsert_content(
                url=transcript.url,
                content_type='video',
                title=transcript.title,
                raw_content=formatted_transcript,
                metadata={
                    **transcript.metadata,
                    'segments': transcript.segments,
                    'duration': transcript.duration
                }
            )
            
            print(f"Stored video transcript: {transcript.title} (ID: {content_id})")
            return content_id
        
        except Exception as e:
            print(f"Error storing video transcript {transcript.url}: {e}")
            return None
    
    async def store_pdf_content(self, pdf: PDFContent) -> Optional[int]:
        """
        Store PDF reference (URL and metadata only, no parsing)
        
        Args:
            pdf: PDFContent object with reference info
            
        Returns:
            Content ID or None
        """
        try:
            # Check if already exists
            exists = await self.storage.check_exists(pdf.url)
            if exists:
                print(f"PDF reference already exists: {pdf.url}")
                return None
            
            # Store PDF reference
            content_id = await self.storage.upsert_content(
                url=pdf.url,
                content_type='pdf',
                title=pdf.title,
                raw_content=pdf.text,  # Contains "PDF Reference: {url}"
                metadata=pdf.metadata
            )
            
            print(f"Stored PDF reference: {pdf.title} (ID: {content_id})")
            return content_id
        
        except Exception as e:
            print(f"Error storing PDF reference {pdf.url}: {e}")
            return None
    
    def _format_transcript(self, transcript: VideoTranscript) -> str:
        """
        Format transcript with timestamps
        
        Args:
            transcript: VideoTranscript object
            
        Returns:
            Formatted transcript string
        """
        if not transcript.segments:
            return transcript.transcript
        
        lines = []
        for segment in transcript.segments:
            start_time = self._format_time(segment['start'])
            lines.append(f"[{start_time}] {segment['text']}")
        
        return '\n'.join(lines)
    
    @staticmethod
    def _format_time(seconds: float) -> str:
        """
        Format seconds to MM:SS or HH:MM:SS
        
        Args:
            seconds: Time in seconds
            
        Returns:
            Formatted time string
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes}:{secs:02d}"
    
    async def process_url(self, url: str) -> Optional[int]:
        """
        Process a single URL (auto-detect type)
        
        Args:
            url: URL to process
            
        Returns:
            Content ID or None
        """
        content_type = self.content_processor.get_content_type(url)
        print(f"Processing {content_type} URL: {url}")
        
        try:
            if content_type == 'web':
                page = await self.web_scraper.scrape_page(url)
                if page:
                    return await self.store_web_page(page)
            
            elif content_type == 'video':
                transcript = await self.content_processor.youtube_processor.process_video(url)
                if transcript:
                    return await self.store_video_transcript(transcript)
            
            elif content_type == 'pdf':
                pdf = await self.content_processor.pdf_processor.process_pdf(url)
                if pdf:
                    return await self.store_pdf_content(pdf)
            
            return None
        
        except Exception as e:
            print(f"Error processing URL {url}: {e}")
            return None
    
    async def scrape_site(
        self,
        start_url: Optional[str] = None,
        max_pages: Optional[int] = None,
        follow_links: bool = True,
        process_embedded_content: bool = True
    ) -> None:
        """
        Scrape entire site and process all content
        
        Args:
            start_url: Starting URL (defaults to base_url from config)
            max_pages: Maximum number of pages to scrape
            follow_links: Whether to follow links
            process_embedded_content: Whether to process videos/PDFs found in pages
        """
        print("Starting site scraping...")
        
        # Scrape web pages
        pages = await self.web_scraper.scrape_site(
            start_url=start_url,
            max_pages=max_pages,
            follow_links=follow_links
        )
        
        print(f"Scraped {len(pages)} pages")
        
        # Store pages and collect embedded content URLs
        video_urls = set()
        pdf_urls = set()
        
        for page in pages:
            # Store the page
            await self.store_web_page(page)
            
            # Extract embedded content URLs
            if process_embedded_content:
                for link in page.links:
                    content_type = self.content_processor.get_content_type(link)
                    if content_type == 'video':
                        video_urls.add(link)
                    elif content_type == 'pdf':
                        pdf_urls.add(link)
        
        print(f"Found {len(video_urls)} videos and {len(pdf_urls)} PDFs")
        
        # Process videos
        if video_urls and self.config['scraper'].get('scrape_videos', True):
            print("Processing videos...")
            for url in video_urls:
                await self.process_url(url)
        
        # Process PDFs
        if pdf_urls and self.config['scraper'].get('scrape_pdfs', True):
            print("Processing PDFs...")
            for url in pdf_urls:
                await self.process_url(url)
    
    async def scrape_urls(self, urls: List[str]) -> None:
        """
        Scrape specific list of URLs
        
        Args:
            urls: List of URLs to scrape
        """
        print(f"Processing {len(urls)} URLs...")
        
        for url in urls:
            await self.process_url(url)


def load_config(config_path: str = 'config.yaml') -> Dict[str, Any]:
    """
    Load configuration from YAML file
    
    Args:
        config_path: Path to config file
        
    Returns:
        Configuration dict
    """
    import os
    from pathlib import Path
    
    # Load .env file if it exists
    env_file = Path('.env')
    if env_file.exists():
        print(f"Loading environment variables from {env_file}")
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    # Only set if not already in environment
                    if key not in os.environ:
                        os.environ[key] = value
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    # Expand environment variables
    def expand_env_vars(obj):
        if isinstance(obj, dict):
            return {k: expand_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [expand_env_vars(item) for item in obj]
        elif isinstance(obj, str) and obj.startswith('${') and obj.endswith('}'):
            var_name = obj[2:-1]
            return os.environ.get(var_name, '')
        else:
            return obj
    
    return expand_env_vars(config)


async def main():
    """
    Example usage of ingestion pipeline
    """
    # Load config
    config = load_config()
    
    # Run pipeline
    async with IngestionPipeline(config) as pipeline:
        # Scrape the entire course site
        await pipeline.scrape_site(
            max_pages=None,  # No limit
            follow_links=True,
            process_embedded_content=True
        )
        
        print("Ingestion complete!")


if __name__ == '__main__':
    asyncio.run(main())

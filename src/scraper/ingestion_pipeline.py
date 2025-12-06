import asyncio
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import yaml

from src.storage.database import Database, RawContentStorage
from src.scraper.web_scraper import WebScraper, ScrapedPage


class IngestionPipeline:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        self.db = Database(config['database'])
        self.storage = RawContentStorage(self.db)
        self.web_scraper = WebScraper(config['scraper'])
    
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
        try:
            exists = await self.storage.check_exists(page.url)
            if exists:
                print(f"Page already exists: {page.url}")
                return None
            
            clean_title = self._clean_text(page.title)
            clean_content = self._clean_text(page.content)
            metadata = {
                **page.metadata,
                'links': [link.strip() for link in page.links],
                'images': [img.strip() for img in page.images]
            }
            clean_metadata = self._clean_metadata(metadata)
            content_id = await self.storage.upsert_content(
                url=page.url,
                content_type='web',
                title=clean_title,
                raw_content=clean_content,
                metadata=clean_metadata
            )
            
            print(f"Stored web page: {clean_title} (ID: {content_id})")
            return content_id
        
        except Exception as e:
            print(f"Error storing web page {page.url}: {e}")
            return None
    
    
    async def scrape_site(
        self,
        start_url: Optional[str] = None,
        max_pages: Optional[int] = None,
        follow_links: bool = True
    ) -> List[ScrapedPage]:
        
        pages = await self.web_scraper.scrape_site(
            start_url=start_url,
            max_pages=max_pages,
            follow_links=follow_links
        )
        
        print(f"Scraped {len(pages)} pages")
        
        total_pdfs = 0
        total_videos = 0
        total_external = 0
        
        for page in pages:
            await self.store_web_page(page)
            total_pdfs += page.metadata.get('pdf_count', 0)
            total_videos += page.metadata.get('video_count', 0)
            total_external += page.metadata.get('external_count', 0)
        
        print(f"Stored {len(pages)} pages with references to:")
        print(f"  - {total_pdfs} PDFs")
        print(f"  - {total_videos} videos")
        print(f"  - {total_external} external links")
        return pages
    
    async def scrape_urls(self, urls: List[str]) -> List[ScrapedPage]:
        print(f"Scraping {len(urls)} URLs...")
        
        pages = await self.web_scraper.scrape_urls(urls)
        
        for page in pages:
            await self.store_web_page(page)
        
        print(f"Stored {len(pages)} pages")
        return pages

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.replace("\u00A0", " ").replace("\r", "\n")
        text = re.sub(r"[\u0000-\u001F\u007F]+", " ", text)
        text = re.sub(r"[ \t\f\v]+", " ", text)
        text = re.sub(r"\n\s+", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def _looks_like_url(self, value: str) -> bool:
        parsed = urlparse(value.strip())
        return bool(parsed.scheme and parsed.netloc)

    def _clean_metadata(self, metadata: Any):
        if metadata is None:
            return None
        if isinstance(metadata, dict):
            return {k: self._clean_metadata(v) for k, v in metadata.items()}
        if isinstance(metadata, list):
            return [self._clean_metadata(item) for item in metadata]
        if isinstance(metadata, str):
            return metadata.strip() if self._looks_like_url(metadata) else self._clean_text(metadata)
        return metadata


def load_config(config_path: str = 'config.yaml') -> Dict[str, Any]:
    import os
    from pathlib import Path
    
    env_file = Path('.env')
    if env_file.exists():
        print(f"Loading environment variables from {env_file}")
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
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
    config = load_config()
    async with IngestionPipeline(config) as pipeline:
        await pipeline.scrape_site(
            max_pages=None,
            follow_links=True
        )

if __name__ == '__main__':
    asyncio.run(main())

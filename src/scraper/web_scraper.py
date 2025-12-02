"""
Web scraper for course content
Extracts text, links, and metadata from web pages
"""
import asyncio
import re
from typing import Dict, Any, List, Set, Optional
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass

import aiohttp
from bs4 import BeautifulSoup
from aiohttp import ClientSession, ClientTimeout


@dataclass
class ScrapedPage:
    """Container for scraped page data"""
    url: str
    title: str
    content: str
    metadata: Dict[str, Any]
    links: List[str]
    images: List[str]


class WebScraper:
    """
    Async web scraper for course content
    Handles rate limiting, retries, and content extraction
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize web scraper
        
        Args:
            config: Scraper configuration dict with keys:
                   base_url, max_concurrent_requests, request_timeout,
                   retry_attempts, rate_limit_delay, user_agent
        """
        self.config = config
        self.base_url = config['base_url']
        self.max_concurrent = config.get('max_concurrent_requests', 5)
        self.timeout = ClientTimeout(total=config.get('request_timeout', 30))
        self.retry_attempts = config.get('retry_attempts', 3)
        self.rate_limit_delay = config.get('rate_limit_delay', 1.0)
        self.user_agent = config.get('user_agent', 'EricaBot/1.0')
        
        self.session: Optional[ClientSession] = None
        self.visited_urls: Set[str] = set()
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
    
    async def __aenter__(self):
        """Context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        await self.close()
    
    async def start(self) -> None:
        """Initialize HTTP session"""
        if self.session is None:
            headers = {'User-Agent': self.user_agent}
            self.session = aiohttp.ClientSession(
                headers=headers,
                timeout=self.timeout
            )
            print("Web scraper session started")
    
    async def close(self) -> None:
        """Close HTTP session"""
        if self.session is not None:
            await self.session.close()
            self.session = None
            print("Web scraper session closed")
    
    def is_valid_url(self, url: str) -> bool:
        """
        Check if URL is valid and within scope
        
        Args:
            url: URL to check
            
        Returns:
            True if URL is valid and within base domain
        """
        if not url or url.startswith('#') or url.startswith('javascript:'):
            return False
        
        parsed = urlparse(url)
        
        # Reject invalid URL schemes (must be http/https or empty for relative URLs)
        if parsed.scheme and parsed.scheme not in ('http', 'https', ''):
            return False
        
        # Skip binary file extensions that shouldn't be scraped as HTML
        url_lower = url.lower()
        binary_extensions = ('.pdf', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico', 
                            '.zip', '.tar', '.gz', '.mp4', '.mp3', '.wav', '.avi')
        if any(url_lower.endswith(ext) for ext in binary_extensions):
            return False
        
        base_parsed = urlparse(self.base_url)
        
        # Check if same domain or subdomain
        return (parsed.netloc == base_parsed.netloc or 
                parsed.netloc == '' or 
                parsed.netloc.endswith(base_parsed.netloc))
    
    def normalize_url(self, url: str, base_url: str) -> str:
        """
        Normalize and make URL absolute
        
        Args:
            url: URL to normalize
            base_url: Base URL for relative URLs
            
        Returns:
            Absolute normalized URL
        """
        # Make absolute
        url = urljoin(base_url, url)
        
        # Remove fragment
        url = url.split('#')[0]
        
        # Remove trailing slash for consistency
        if url.endswith('/') and url != self.base_url:
            url = url[:-1]
        
        return url
    
    async def fetch_page(self, url: str, retry: int = 0) -> Optional[str]:
        """
        Fetch HTML content from URL with retries
        
        Args:
            url: URL to fetch
            retry: Current retry attempt
            
        Returns:
            HTML content or None on failure
        """
        if self.session is None:
            raise RuntimeError("Session not initialized. Call start() first.")
        
        try:
            async with self.semaphore:
                # Rate limiting
                if retry == 0 and self.rate_limit_delay > 0:
                    await asyncio.sleep(self.rate_limit_delay)
                
                async with self.session.get(url) as response:
                    if response.status == 200:
                        # Check content type to avoid trying to decode binary files as text
                        content_type = response.headers.get('Content-Type', '').lower()
                        if any(binary_type in content_type for binary_type in 
                               ['application/pdf', 'image/', 'video/', 'audio/', 
                                'application/octet-stream', 'application/zip']):
                            print(f"Skipping binary content ({content_type}): {url}")
                            return None
                        
                        try:
                            content = await response.text()
                            print(f"Successfully fetched: {url}")
                            return content
                        except UnicodeDecodeError as e:
                            print(f"Error decoding content from {url}: {e}")
                            return None
                    elif response.status == 404:
                        print(f"Page not found (404): {url}")
                        return None
                    else:
                        print(f"HTTP {response.status} for: {url}")
                        if retry < self.retry_attempts:
                            await asyncio.sleep(2 ** retry)  # Exponential backoff
                            return await self.fetch_page(url, retry + 1)
                        return None
        
        except asyncio.TimeoutError:
            print(f"Timeout fetching: {url}")
            if retry < self.retry_attempts:
                await asyncio.sleep(2 ** retry)
                return await self.fetch_page(url, retry + 1)
            return None
        
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            if retry < self.retry_attempts:
                await asyncio.sleep(2 ** retry)
                return await self.fetch_page(url, retry + 1)
            return None
    
    def extract_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Extract all valid links from parsed HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            base_url: Base URL for resolving relative links
            
        Returns:
            List of normalized absolute URLs
        """
        links = []
        
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            normalized = self.normalize_url(href, base_url)
            
            if self.is_valid_url(normalized):
                links.append(normalized)
        
        return list(set(links))  # Remove duplicates
    
    def extract_pdf_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Extract PDF links from parsed HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            base_url: Base URL for resolving relative links
            
        Returns:
            List of PDF URLs
        """
        pdf_links = []
        
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            normalized = self.normalize_url(href, base_url)
            
            # Check if it's a PDF link
            if is_pdf_url(normalized):
                pdf_links.append(normalized)
        
        return list(set(pdf_links))  # Remove duplicates
    
    def extract_video_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Extract video links (YouTube, Vimeo, etc.) from parsed HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            base_url: Base URL for resolving relative links
            
        Returns:
            List of video URLs
        """
        video_links = []
        
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            normalized = self.normalize_url(href, base_url)
            
            # Check if it's a video link
            if is_video_url(normalized):
                video_links.append(normalized)
        
        # Also check for embedded iframes (common for video embeds)
        for tag in soup.find_all('iframe', src=True):
            src = tag['src']
            normalized = self.normalize_url(src, base_url)
            
            if is_video_url(normalized):
                video_links.append(normalized)
        
        return list(set(video_links))  # Remove duplicates
    
    def extract_external_links(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Extract external reference links (links outside the main domain)
        
        Args:
            soup: BeautifulSoup parsed HTML
            base_url: Base URL for resolving relative links
            
        Returns:
            List of external URLs
        """
        external_links = []
        base_parsed = urlparse(self.base_url)
        base_domain = base_parsed.netloc
        
        for tag in soup.find_all('a', href=True):
            href = tag['href']
            
            # Skip anchors and javascript
            if href.startswith('#') or href.startswith('javascript:'):
                continue
            
            normalized = self.normalize_url(href, base_url)
            parsed = urlparse(normalized)
            
            # Check if it's an external link (different domain)
            if parsed.netloc and parsed.netloc != base_domain and not parsed.netloc.endswith('.' + base_domain):
                # Skip if it's already categorized as PDF or video
                if not is_pdf_url(normalized) and not is_video_url(normalized):
                    # Valid HTTP/HTTPS links only
                    if parsed.scheme in ('http', 'https'):
                        external_links.append(normalized)
        
        return list(set(external_links))  # Remove duplicates
    
    def extract_images(self, soup: BeautifulSoup, base_url: str) -> List[str]:
        """
        Extract image URLs from parsed HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            base_url: Base URL for resolving relative URLs
            
        Returns:
            List of image URLs
        """
        images = []
        
        for tag in soup.find_all('img', src=True):
            src = tag['src']
            absolute_url = urljoin(base_url, src)
            images.append(absolute_url)
        
        return images
    
    def extract_metadata(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """
        Extract metadata from HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            
        Returns:
            Dict with metadata
        """
        metadata = {}
        
        # Meta tags
        for tag in soup.find_all('meta'):
            if tag.get('name'):
                metadata[tag['name']] = tag.get('content', '')
            elif tag.get('property'):
                metadata[tag['property']] = tag.get('content', '')
        
        # Description
        desc_tag = soup.find('meta', attrs={'name': 'description'})
        if desc_tag:
            metadata['description'] = desc_tag.get('content', '')
        
        # Keywords
        keywords_tag = soup.find('meta', attrs={'name': 'keywords'})
        if keywords_tag:
            metadata['keywords'] = keywords_tag.get('content', '')
        
        return metadata
    
    def clean_text(self, text: str) -> str:
        """
        Clean extracted text
        
        Args:
            text: Raw text
            
        Returns:
            Cleaned text
        """
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove leading/trailing whitespace
        text = text.strip()
        
        return text
    
    def extract_text_content(self, soup: BeautifulSoup) -> str:
        """
        Extract main text content from HTML
        
        Args:
            soup: BeautifulSoup parsed HTML
            
        Returns:
            Extracted text content
        """
        # Remove script and style elements
        for element in soup(['script', 'style', 'nav', 'footer', 'header']):
            element.decompose()
        
        # Get text
        text = soup.get_text(separator='\n')
        
        # Clean text
        text = self.clean_text(text)
        
        return text
    
    async def scrape_page(self, url: str) -> Optional[ScrapedPage]:
        """
        Scrape a single page
        
        Args:
            url: URL to scrape
            
        Returns:
            ScrapedPage object or None on failure
        """
        # Check if already visited
        if url in self.visited_urls:
            return None
        
        # Fetch HTML
        html = await self.fetch_page(url)
        if html is None:
            return None
        
        # Parse HTML
        soup = BeautifulSoup(html, 'html.parser')
        
        # Extract title
        title_tag = soup.find('title')
        title = title_tag.string if title_tag else ''
        title = self.clean_text(title)
        
        # IMPORTANT: Extract links BEFORE extracting content
        # extract_text_content modifies the soup by removing nav/footer/header
        # which contain most of the links
        
        # Extract links
        links = self.extract_links(soup, url)
        
        # Extract PDF links
        pdf_links = self.extract_pdf_links(soup, url)
        
        # Extract video links
        video_links = self.extract_video_links(soup, url)
        
        # Extract external reference links
        external_links = self.extract_external_links(soup, url)
        
        # Extract images
        images = self.extract_images(soup, url)
        
        # Extract content (must be last as it modifies soup)
        content = self.extract_text_content(soup)
        
        # Extract metadata
        metadata = self.extract_metadata(soup)
        metadata['html_length'] = len(html)
        metadata['text_length'] = len(content)
        metadata['link_count'] = len(links)
        metadata['image_count'] = len(images)
        metadata['pdf_links'] = pdf_links
        metadata['pdf_count'] = len(pdf_links)
        metadata['video_links'] = video_links
        metadata['video_count'] = len(video_links)
        metadata['external_links'] = external_links
        metadata['external_count'] = len(external_links)
        
        # Mark as visited
        self.visited_urls.add(url)
        
        return ScrapedPage(
            url=url,
            title=title,
            content=content,
            metadata=metadata,
            links=links,
            images=images
        )
    
    async def scrape_site(
        self,
        start_url: Optional[str] = None,
        max_pages: Optional[int] = None,
        follow_links: bool = True
    ) -> List[ScrapedPage]:
        """
        Scrape entire site starting from a URL
        
        Args:
            start_url: Starting URL (defaults to base_url)
            max_pages: Maximum number of pages to scrape
            follow_links: Whether to follow links to other pages
            
        Returns:
            List of ScrapedPage objects
        """
        start_url = start_url or self.base_url
        pages = []
        to_visit = [start_url]
        
        while to_visit and (max_pages is None or len(pages) < max_pages):
            url = to_visit.pop(0)
            
            # Scrape page
            page = await self.scrape_page(url)
            
            if page is not None:
                pages.append(page)
                print(f"Scraped {len(pages)} pages: {url}")
                
                # Add new links to queue
                if follow_links:
                    for link in page.links:
                        if link not in self.visited_urls and link not in to_visit:
                            to_visit.append(link)
        
        print(f"Scraping complete. Total pages: {len(pages)}")
        return pages
    
    async def scrape_urls(self, urls: List[str]) -> List[ScrapedPage]:
        """
        Scrape specific list of URLs in parallel
        
        Args:
            urls: List of URLs to scrape
            
        Returns:
            List of ScrapedPage objects
        """
        tasks = [self.scrape_page(url) for url in urls]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        pages = []
        for result in results:
            if isinstance(result, ScrapedPage):
                pages.append(result)
            elif isinstance(result, Exception):
                print(f"Scraping error: {result}")
        
        return pages


def extract_youtube_id(url: str) -> Optional[str]:
    """
    Extract YouTube video ID from URL
    
    Args:
        url: YouTube URL
        
    Returns:
        Video ID or None
    """
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/)([^&\n?#]+)',
        r'youtube\.com/embed/([^&\n?#]+)',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return None


def is_pdf_url(url: str) -> bool:
    """
    Check if URL points to a PDF file
    
    Args:
        url: URL to check
        
    Returns:
        True if URL is a PDF
    """
    return url.lower().endswith('.pdf')


def is_video_url(url: str) -> bool:
    """
    Check if URL points to a video
    
    Args:
        url: URL to check
        
    Returns:
        True if URL is a video
    """
    video_domains = ['youtube.com', 'youtu.be', 'vimeo.com']
    parsed = urlparse(url)
    return any(domain in parsed.netloc for domain in video_domains)

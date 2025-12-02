"""
Test script to check sidebar link extraction from the base URL
"""
import asyncio
import sys
from bs4 import BeautifulSoup
import aiohttp


async def test_sidebar_links():
    """Test extraction of sidebar links from the base URL"""
    base_url = "https://pantelis.github.io/courses/ai/in-person.html"
    
    print(f"Fetching: {base_url}")
    print("=" * 80)
    
    # Fetch the page
    async with aiohttp.ClientSession() as session:
        async with session.get(base_url) as response:
            if response.status != 200:
                print(f"Error: HTTP {response.status}")
                return
            
            html = await response.text()
            print(f"✓ Page fetched successfully ({len(html)} bytes)")
    
    # Parse HTML
    soup = BeautifulSoup(html, 'html.parser')
    
    # Find the sidebar
    sidebar = soup.find(id='quarto-sidebar')
    
    if not sidebar:
        print("\n❌ ERROR: Could not find sidebar with id='quarto-sidebar'")
        print("\nSearching for alternative sidebar selectors...")
        
        # Try other common sidebar selectors
        sidebar = soup.find('nav', class_='sidebar')
        if sidebar:
            print("Found sidebar with class='sidebar'")
        else:
            sidebar = soup.find('aside')
            if sidebar:
                print("Found <aside> element")
            else:
                print("No sidebar found with common selectors")
                # Print all elements with 'sidebar' in id or class
                print("\nElements with 'sidebar' in id or class:")
                for elem in soup.find_all(lambda tag: 
                    (tag.get('id') and 'sidebar' in tag.get('id').lower()) or
                    (tag.get('class') and any('sidebar' in c.lower() for c in tag.get('class', [])))):
                    print(f"  - {elem.name} id='{elem.get('id')}' class='{elem.get('class')}'")
    else:
        print(f"\n✓ Found sidebar with id='quarto-sidebar'")
    
    # Extract all links from the entire page
    all_links = soup.find_all('a', href=True)
    print(f"\n📊 Total links on page: {len(all_links)}")
    
    # Extract sidebar links if sidebar found
    if sidebar:
        sidebar_links = sidebar.find_all('a', href=True)
        print(f"📊 Links in sidebar: {len(sidebar_links)}")
        
        print("\n🔗 Sidebar Links:")
        print("-" * 80)
        for i, link in enumerate(sidebar_links, 1):
            href = link.get('href', '')
            text = link.get_text(strip=True)
            print(f"{i:2d}. {text[:50]:50s} → {href}")
        
        # Show absolute URLs
        print("\n🌐 Absolute URLs (resolved):")
        print("-" * 80)
        from urllib.parse import urljoin
        seen_urls = set()
        for i, link in enumerate(sidebar_links, 1):
            href = link.get('href', '')
            absolute_url = urljoin(base_url, href)
            # Remove fragment
            absolute_url = absolute_url.split('#')[0]
            if absolute_url not in seen_urls and not absolute_url.endswith('.pdf'):
                seen_urls.add(absolute_url)
                text = link.get_text(strip=True)
                print(f"{len(seen_urls):2d}. {absolute_url}")
        
        print(f"\n✓ Unique URLs to scrape: {len(seen_urls)}")
    else:
        print("\n⚠️  Sidebar not found, showing all links on page:")
        print("-" * 80)
        from urllib.parse import urljoin
        seen_urls = set()
        for link in all_links[:20]:  # Show first 20
            href = link.get('href', '')
            text = link.get_text(strip=True)
            absolute_url = urljoin(base_url, href)
            if absolute_url not in seen_urls:
                seen_urls.add(absolute_url)
                print(f"{len(seen_urls):2d}. {text[:40]:40s} → {absolute_url}")


if __name__ == '__main__':
    asyncio.run(test_sidebar_links())

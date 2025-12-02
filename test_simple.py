#!/usr/bin/env python3
"""
Simple test to verify the simplified codebase works
"""
import asyncio
from src.scraper.ingestion_pipeline import load_config
from src.scraper.web_scraper import WebScraper
from src.storage.database import Database

async def test_basic_functionality():
    """Test basic functionality without logging/statistics"""
    print("Testing simplified codebase...")
    
    # Test config loading
    print("✓ Testing config loading...")
    try:
        config = load_config('config.yaml')
        print("  Config loaded successfully")
    except Exception as e:
        print(f"  Config loading failed: {e}")
        return False
    
    # Test database connection
    print("✓ Testing database connection...")
    try:
        db = Database(config['database'])
        await db.connect()
        print("  Database connected successfully")
        await db.disconnect()
        print("  Database disconnected successfully")
    except Exception as e:
        print(f"  Database test failed: {e}")
        return False
    
    # Test web scraper initialization
    print("✓ Testing web scraper initialization...")
    try:
        scraper = WebScraper(config['scraper'])
        await scraper.start()
        print("  Web scraper initialized successfully")
        await scraper.close()
        print("  Web scraper closed successfully")
    except Exception as e:
        print(f"  Web scraper test failed: {e}")
        return False
    
    print("\n✅ All basic tests passed!")
    print("The simplified codebase is working correctly.")
    return True

if __name__ == '__main__':
    success = asyncio.run(test_basic_functionality())
    exit(0 if success else 1)

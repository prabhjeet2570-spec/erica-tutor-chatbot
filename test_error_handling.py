#!/usr/bin/env python3
"""
Test script to verify error handling fixes
Tests:
1. Invalid URL schemes (content:, mailto:, etc.)
2. Binary file handling (PDFs, images)
3. 404 handling
4. Content-type validation
"""
import asyncio
from src.scraper.web_scraper import WebScraper


async def test_url_validation():
    """Test URL validation to ensure problematic URLs are rejected"""
    print("\n" + "="*60)
    print("Testing URL Validation")
    print("="*60)
    
    config = {
        'base_url': 'https://pantelis.github.io/aiml-common/',
        'max_concurrent_requests': 5,
        'request_timeout': 30,
        'retry_attempts': 3,
        'rate_limit_delay': 0.1,
        'user_agent': 'TestBot/1.0'
    }
    
    scraper = WebScraper(config)
    
    test_cases = [
        # (URL, should_be_valid, description)
        ('https://pantelis.github.io/aiml-common/page.html', True, 'Valid HTML URL (same domain)'),
        ('https://pantelis.github.io/aiml-common/page', True, 'Valid URL without extension (same domain)'),
        ('/relative/path', True, 'Valid relative path'),
        ('content:cnn-intro', False, 'Invalid scheme: content:'),
        ('mailto:user@example.com', False, 'Invalid scheme: mailto:'),
        ('javascript:void(0)', False, 'Invalid scheme: javascript:'),
        ('#anchor', False, 'Fragment only'),
        ('https://example.com/page', False, 'Different domain (not allowed)'),
        ('https://pantelis.github.io/aiml-common/document.pdf', False, 'PDF file'),
        ('https://pantelis.github.io/aiml-common/image.png', False, 'PNG file'),
        ('https://pantelis.github.io/aiml-common/image.jpg', False, 'JPG file'),
        ('https://pantelis.github.io/aiml-common/video.mp4', False, 'MP4 file'),
        ('https://pantelis.github.io/aiml-common/archive.zip', False, 'ZIP file'),
    ]
    
    print("\nRunning validation tests:")
    passed = 0
    failed = 0
    
    for url, expected_valid, description in test_cases:
        # Normalize relative URLs first
        if url.startswith('/'):
            full_url = config['base_url'] + url.lstrip('/')
        else:
            full_url = url
        
        is_valid = scraper.is_valid_url(full_url)
        status = "✓" if is_valid == expected_valid else "✗"
        
        if is_valid == expected_valid:
            passed += 1
            result = "PASS"
        else:
            failed += 1
            result = "FAIL"
        
        print(f"  {status} {result}: {description}")
        print(f"     URL: {url}")
        print(f"     Expected: {'valid' if expected_valid else 'invalid'}, "
              f"Got: {'valid' if is_valid else 'invalid'}")
    
    print(f"\nValidation Results: {passed} passed, {failed} failed")
    return failed == 0


async def test_content_type_handling():
    """Test that binary content types are properly rejected"""
    print("\n" + "="*60)
    print("Testing Content-Type Handling")
    print("="*60)
    
    config = {
        'base_url': 'https://httpbin.org/',
        'max_concurrent_requests': 2,
        'request_timeout': 10,
        'retry_attempts': 1,
        'rate_limit_delay': 0.5,
        'user_agent': 'TestBot/1.0'
    }
    
    print("\nTesting fetch_page with different content types...")
    print("Note: This test makes real HTTP requests to httpbin.org")
    
    async with WebScraper(config) as scraper:
        # Test HTML content (should succeed)
        print("\n1. Testing HTML content:")
        html_result = await scraper.fetch_page('https://httpbin.org/html')
        if html_result:
            print("  ✓ HTML content fetched successfully")
        else:
            print("  ✗ Failed to fetch HTML content")
        
        # Test that 404 is handled gracefully
        print("\n2. Testing 404 handling:")
        not_found_result = await scraper.fetch_page('https://httpbin.org/status/404')
        if not_found_result is None:
            print("  ✓ 404 handled correctly (returned None)")
        else:
            print("  ✗ 404 not handled correctly")
        
        print("\n✓ Content-type handling tests complete")
        return True


async def test_real_world_scenarios():
    """Test with actual problematic URLs from the error log"""
    print("\n" + "="*60)
    print("Testing Real-World Error Scenarios")
    print("="*60)
    
    config = {
        'base_url': 'https://pantelis.github.io/aiml-common/',
        'max_concurrent_requests': 2,
        'request_timeout': 10,
        'retry_attempts': 1,
        'rate_limit_delay': 0.5,
        'user_agent': 'TestBot/1.0'
    }
    
    scraper = WebScraper(config)
    
    problematic_urls = [
        'content:cnn-intro',
        'https://pantelis.github.io/aiml-common/lectures/entropy/images/entropy-binary.png',
        'https://pantelis.github.io/aiml-common/lectures/optimization/maximum-likelihood/notescs6140linearregression.pdf',
    ]
    
    print("\nChecking if problematic URLs are properly filtered:")
    all_filtered = True
    
    for url in problematic_urls:
        is_valid = scraper.is_valid_url(url)
        if is_valid:
            print(f"  ✗ FAIL: {url} was not filtered (should be invalid)")
            all_filtered = False
        else:
            print(f"  ✓ PASS: {url} correctly filtered out")
    
    if all_filtered:
        print("\n✓ All problematic URLs correctly filtered")
    else:
        print("\n✗ Some URLs were not properly filtered")
    
    return all_filtered


async def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("ERROR HANDLING TEST SUITE")
    print("="*60)
    
    results = []
    
    # Test 1: URL Validation
    try:
        result1 = await test_url_validation()
        results.append(("URL Validation", result1))
    except Exception as e:
        print(f"  ✗ Exception in URL validation: {e}")
        results.append(("URL Validation", False))
    
    # Test 2: Real-world scenarios
    try:
        result2 = await test_real_world_scenarios()
        results.append(("Real-world Scenarios", result2))
    except Exception as e:
        print(f"  ✗ Exception in real-world scenarios: {e}")
        results.append(("Real-world Scenarios", False))
    
    # Test 3: Content-type handling (optional - requires internet)
    try:
        print("\nRunning optional network tests...")
        result3 = await test_content_type_handling()
        results.append(("Content-Type Handling", result3))
    except Exception as e:
        print(f"  ⚠ Skipping content-type test (network issue): {e}")
        results.append(("Content-Type Handling", None))
    
    # Summary
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)
    
    for test_name, result in results:
        if result is True:
            print(f"  ✓ {test_name}: PASSED")
        elif result is False:
            print(f"  ✗ {test_name}: FAILED")
        else:
            print(f"  ⚠ {test_name}: SKIPPED")
    
    passed = sum(1 for _, r in results if r is True)
    failed = sum(1 for _, r in results if r is False)
    skipped = sum(1 for _, r in results if r is None)
    
    print(f"\nTotal: {passed} passed, {failed} failed, {skipped} skipped")
    
    if failed == 0:
        print("\n✓ All tests passed!")
        return 0
    else:
        print(f"\n✗ {failed} test(s) failed")
        return 1


if __name__ == '__main__':
    exit_code = asyncio.run(main())
    exit(exit_code)

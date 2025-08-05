#!/usr/bin/env python3
"""
Pure Content Scraper - Maximum content extraction
Focus: Complete, clean content collection without RAG preprocessing
"""

import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import json
import time
from pathlib import Path
from datetime import datetime
import hashlib
import logging
import trafilatura
from typing import Dict, List, Optional
import re

# Optional Playwright for JS content
try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PureContentScraper:
    def __init__(self, output_dir: str = "pure_content"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'nl-NL,nl;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        
        self.all_content = []
        self.stats = {
            'total_scraped': 0,
            'successful_extractions': 0,
            'failed_extractions': 0,
            'js_pages': 0,
            'regular_pages': 0,
            'domains': {},
            'content_types': {}
        }
    
    def get_all_urls_from_sitemap(self, base_url: str, processed_sitemaps: set = None) -> List[str]:
        """Get ALL URLs from sitemap - maximum coverage"""
        if processed_sitemaps is None:
            processed_sitemaps = set()
            logger.info(f"🗺️ Extracting ALL URLs from {base_url}")
        
        urls = set()
        
        # Determine sitemap URLs to check
        if base_url.endswith('.xml'):
            sitemap_urls = [base_url]
        else:
            sitemap_urls = [
                urljoin(base_url, '/sitemap.xml'),
                urljoin(base_url, '/sitemap_index.xml'),
                urljoin(base_url, '/sitemapindex.xml'),
                urljoin(base_url, '/robots.txt')
            ]
        
        for sitemap_url in sitemap_urls:
            if sitemap_url in processed_sitemaps:
                continue
            processed_sitemaps.add(sitemap_url)
            
            try:
                response = self.session.get(sitemap_url, timeout=15)
                if response.status_code != 200:
                    continue
                
                logger.info(f"✓ Found sitemap: {sitemap_url}")
                
                if sitemap_url.endswith('.xml'):
                    try:
                        root = ET.fromstring(response.content)
                        
                        # Handle sitemap index
                        if 'sitemapindex' in root.tag:
                            for sitemap in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap'):
                                loc = sitemap.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                                if loc is not None and loc.text not in processed_sitemaps:
                                    logger.info(f"  📄 Processing sub-sitemap: {loc.text}")
                                    sub_urls = self.get_all_urls_from_sitemap(loc.text, processed_sitemaps)
                                    urls.update(sub_urls)
                        else:
                            # Regular sitemap
                            for url in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                                loc = url.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                                if loc is not None:
                                    urls.add(loc.text)
                    except ET.ParseError:
                        # Fallback to regex for malformed XML
                        url_matches = re.findall(r'<loc>(https?://[^<]+)</loc>', response.text)
                        urls.update(url_matches)
                        logger.info(f"  📄 Regex fallback found {len(url_matches)} URLs")
                
                elif 'robots.txt' in sitemap_url:
                    # Extract sitemap references from robots.txt
                    sitemap_refs = re.findall(r'Sitemap:\s*(https?://\S+)', response.text)
                    for ref in sitemap_refs:
                        if ref not in processed_sitemaps:
                            logger.info(f"  📄 Found sitemap reference: {ref}")
                            sub_urls = self.get_all_urls_from_sitemap(ref, processed_sitemaps)
                            urls.update(sub_urls)
                        
            except Exception as e:
                logger.warning(f"Failed to process {sitemap_url}: {e}")
                continue
        
        urls_list = list(urls)
        if processed_sitemaps and len(processed_sitemaps) == 1:  # Only log at top level
            logger.info(f"📋 Total URLs found: {len(urls_list)}")
        return urls_list
    
    def extract_maximum_content(self, html: str, url: str) -> Optional[Dict]:
        """Extract maximum possible content from HTML"""
        try:
            # Method 1: Trafilatura (best for clean content)
            trafilatura_content = trafilatura.extract(
                html,
                include_formatting=True,
                include_links=True,
                include_images=False,
                include_tables=True,
                favor_recall=True,  # Maximum content extraction
                with_metadata=True
            )
            
            # Method 2: BeautifulSoup full extraction
            soup = BeautifulSoup(html, 'html.parser')
            
            # Remove script, style, and other non-content elements
            for script in soup(["script", "style", "noscript", "meta", "link"]):
                script.decompose()
            
            # Get title
            title = ""
            if soup.title:
                title = soup.title.get_text(strip=True)
            elif soup.find('h1'):
                title = soup.find('h1').get_text(strip=True)
            
            # Get all text content
            full_text = soup.get_text(separator='\n', strip=True)
            
            # Get structured content (headings + paragraphs)
            structured_content = []
            for element in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li', 'td', 'th']):
                text = element.get_text(strip=True)
                if text and len(text) > 10:  # Only meaningful content
                    structured_content.append({
                        'tag': element.name,
                        'text': text,
                        'level': int(element.name[1]) if element.name.startswith('h') else 0
                    })
            
            # Extract metadata
            metadata = {}
            
            # Meta tags
            for meta in soup.find_all('meta'):
                name = meta.get('name') or meta.get('property') or meta.get('http-equiv')
                content = meta.get('content')
                if name and content:
                    metadata[name.lower()] = content
            
            # Language
            html_tag = soup.find('html')
            if html_tag and html_tag.get('lang'):
                metadata['language'] = html_tag.get('lang')
            
            # Choose best content
            if trafilatura_content and len(trafilatura_content) > len(full_text) * 0.5:
                main_content = trafilatura_content
                extraction_method = 'trafilatura'
            else:
                main_content = full_text
                extraction_method = 'beautifulsoup'
            
            # Don't save if content is too short
            if len(main_content) < 100:
                return None
            
            return {
                'url': url,
                'title': title,
                'content': main_content,
                'full_text': full_text,  # Always include full extraction
                'structured_content': structured_content,
                'metadata': metadata,
                'extraction_method': extraction_method,
                'scraped_at': datetime.now().isoformat(),
                'content_length': len(main_content),
                'content_hash': hashlib.md5(main_content.encode()).hexdigest()
            }
            
        except Exception as e:
            logger.error(f"Content extraction failed for {url}: {e}")
            return None
    
    def scrape_with_playwright(self, url: str) -> Optional[Dict]:
        """Scrape JS content using Playwright"""
        if not PLAYWRIGHT_AVAILABLE:
            return None
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                
                # Set realistic headers
                page.set_extra_http_headers({
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Accept-Language': 'nl-NL,nl;q=0.9,en;q=0.8'
                })
                
                # Navigate and wait for content
                page.goto(url, wait_until='networkidle', timeout=45000)
                
                # Wait for dynamic content
                page.wait_for_timeout(3000)
                
                # Get the fully rendered HTML
                html = page.content()
                title = page.title()
                
                browser.close()
                
                # Extract content from rendered HTML
                content_data = self.extract_maximum_content(html, url)
                if content_data:
                    content_data['title'] = title or content_data['title']
                    content_data['extraction_method'] += '+playwright'
                    return content_data
                
        except Exception as e:
            logger.error(f"Playwright scraping failed for {url}: {e}")
        
        return None
    
    def scrape_single_url(self, url: str, force_js: bool = False) -> Optional[Dict]:
        """Scrape single URL with maximum content extraction"""
        logger.info(f"📄 Scraping: {url}")
        self.stats['total_scraped'] += 1
        
        # Strategy 1: Try Playwright first if JS needed or requested
        if force_js and PLAYWRIGHT_AVAILABLE:
            result = self.scrape_with_playwright(url)
            if result:
                self.stats['successful_extractions'] += 1
                self.stats['js_pages'] += 1
                return result
        
        # Strategy 2: Regular HTTP request
        try:
            response = self.session.get(url, timeout=20)
            response.raise_for_status()
            
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Non-HTML content: {content_type}")
                return None
            
            content_data = self.extract_maximum_content(response.text, url)
            if content_data:
                self.stats['successful_extractions'] += 1
                self.stats['regular_pages'] += 1
                return content_data
                
        except Exception as e:
            logger.warning(f"Regular scraping failed for {url}: {e}")
        
        # Strategy 3: Fallback to Playwright if regular failed
        if not force_js and PLAYWRIGHT_AVAILABLE:
            logger.info(f"🔄 Fallback to JS for: {url}")
            result = self.scrape_with_playwright(url)
            if result:
                self.stats['successful_extractions'] += 1
                self.stats['js_pages'] += 1
                return result
        
        self.stats['failed_extractions'] += 1
        return None
    
    def scrape_all_content(self, base_url: str, max_pages: int = None, delay: float = 0.8):
        """Scrape ALL content from a site"""
        logger.info(f"🚀 Starting MAXIMUM content extraction from {base_url}")
        
        # Get ALL URLs
        all_urls = self.get_all_urls_from_sitemap(base_url)
        
        if not all_urls:
            logger.error("No URLs found!")
            return
        
        # Limit if specified
        if max_pages:
            all_urls = all_urls[:max_pages]
            logger.info(f"📊 Limited to {max_pages} pages")
        
        logger.info(f"📊 Starting to scrape {len(all_urls)} URLs")
        
        # Detect if site needs JS
        js_needed = False
        logger.info("🔍 Testing if JavaScript is needed...")
        
        test_urls = all_urls[:3]
        js_indicators = 0
        
        for test_url in test_urls:
            try:
                response = self.session.get(test_url, timeout=10)
                text_length = len(response.text)
                if "javascript" in response.text.lower() and text_length < 2000:
                    js_indicators += 1
                    logger.info(f"  JS indicator found on {test_url}")
            except:
                continue
        
        if js_indicators >= 2:
            js_needed = True
            logger.info("⚡ JavaScript rendering enabled for all pages")
        else:
            logger.info("📄 Regular HTTP scraping will be used")
        
        # Scrape all URLs
        for i, url in enumerate(all_urls):
            content = self.scrape_single_url(url, force_js=js_needed)
            
            if content:
                self.all_content.append(content)
                
                # Update stats
                domain = urlparse(url).netloc
                self.stats['domains'][domain] = self.stats['domains'].get(domain, 0) + 1
                
                method = content.get('extraction_method', 'unknown')
                self.stats['content_types'][method] = self.stats['content_types'].get(method, 0) + 1
            
            # Save progress periodically
            if (i + 1) % 50 == 0:
                self.save_content()
                logger.info(f"📊 Progress: {i+1}/{len(all_urls)} | Success: {self.stats['successful_extractions']} | Failed: {self.stats['failed_extractions']}")
            
            time.sleep(delay)
        
        # Final save
        self.save_content()
        self.print_final_stats()
    
    def save_content(self):
        """Save all collected content"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save complete content dataset
        content_file = self.output_dir / f"complete_content_{timestamp}.json"
        with open(content_file, 'w', encoding='utf-8') as f:
            json.dump(self.all_content, f, ensure_ascii=False, indent=2)
        
        # Save statistics
        stats_file = self.output_dir / f"stats_{timestamp}.json"
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(self.stats, f, ensure_ascii=False, indent=2)
        
        logger.info(f"💾 Saved {len(self.all_content)} pages to {content_file}")
    
    def print_final_stats(self):
        """Print comprehensive statistics"""
        print("\n" + "="*60)
        print("📊 PURE CONTENT SCRAPING COMPLETE")
        print("="*60)
        
        print(f"📄 Total URLs processed: {self.stats['total_scraped']}")
        print(f"✅ Successful extractions: {self.stats['successful_extractions']}")
        print(f"❌ Failed extractions: {self.stats['failed_extractions']}")
        print(f"📈 Success rate: {(self.stats['successful_extractions']/self.stats['total_scraped']*100):.1f}%")
        
        print(f"\n🔧 Extraction methods:")
        for method, count in self.stats['content_types'].items():
            print(f"   {method}: {count} pages")
        
        print(f"\n🌐 Domains:")
        for domain, count in self.stats['domains'].items():
            print(f"   {domain}: {count} pages")
        
        # Content statistics
        if self.all_content:
            total_chars = sum(len(page['content']) for page in self.all_content)
            avg_length = total_chars / len(self.all_content)
            
            print(f"\n📊 Content statistics:")
            print(f"   Total characters: {total_chars:,}")
            print(f"   Average page length: {avg_length:.0f} chars")
            print(f"   Shortest page: {min(len(page['content']) for page in self.all_content)} chars")
            print(f"   Longest page: {max(len(page['content']) for page in self.all_content)} chars")
        
        print(f"\n✅ Pure content dataset ready!")
        print(f"📁 Files saved in: {self.output_dir}")
        print(f"💡 Use complete_content_*.json for your vector database")

def main():
    """Main scraping function"""
    scraper = PureContentScraper()
    
    print("🎯 Pure Content Scraper - Maximum Extraction")
    print("="*50)
    
    # Scrape UWV.nl
    print("🏢 Scraping UWV.nl...")
    scraper.scrape_all_content('https://www.uwv.nl/', max_pages=500, delay=0.6)
    
    # Reset for next site
    print("\n💼 Scraping Werk.nl...")
    try:
        scraper.scrape_all_content('https://www.werk.nl/', max_pages=200, delay=0.8)
    except Exception as e:
        logger.error(f"Werk.nl scraping failed: {e}")
    
    print("\n🎉 All scraping completed!")

if __name__ == "__main__":
    main()
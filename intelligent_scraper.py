#!/usr/bin/env python3
"""
Intelligent Multi-Source Data Collector
Combines open data, sitemap scraping, and JS-enabled scraping
Optimized for RAG/Vector Database preparation
"""

import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import json
import time
import zipfile
import csv
from pathlib import Path
from datetime import datetime
import hashlib
import logging
import trafilatura
from typing import Dict, List, Optional, Tuple
import re

# Optional Playwright for JS content
try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class IntelligentScraper:
    def __init__(self, output_dir: str = "intelligent_data"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Create subdirectories
        (self.output_dir / "open_data").mkdir(exist_ok=True)
        (self.output_dir / "scraped_content").mkdir(exist_ok=True)
        (self.output_dir / "vector_chunks").mkdir(exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'nl-NL,nl;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        
        self.collected_data = []
    
    def download_open_data(self) -> Dict:
        """Download available open datasets"""
        logger.info("🔍 Checking for open data sources...")
        
        datasets = {
            'uwv_open_match': {
                'url': 'https://data.overheid.nl/dataset/uwv-open-match-data',
                'description': 'UWV vacancies and CVs data',
                'format': 'CSV in ZIP'
            }
        }
        
        results = {}
        
        # Try to get recent UWV Open Match data
        try:
            # This would need actual API integration
            logger.info("📊 UWV Open Match data requires manual download from data.overheid.nl")
            results['uwv_open_match'] = {
                'status': 'manual_download_required',
                'url': 'https://data.overheid.nl/dataset/uwv-open-match-data',
                'note': 'Weekly ZIP files with vacancy and CV data'
            }
        except Exception as e:
            logger.error(f"Error accessing UWV open data: {e}")
        
        return results
    
    def get_sitemap_urls(self, base_url: str) -> List[str]:
        """Extract URLs from sitemap.xml"""
        logger.info(f"🗺️ Extracting URLs from sitemap: {base_url}")
        
        urls = set()
        sitemap_urls = [
            urljoin(base_url, '/sitemap.xml'),
            urljoin(base_url, '/sitemap_index.xml'),
            urljoin(base_url, '/robots.txt')
        ]
        
        for sitemap_url in sitemap_urls:
            try:
                response = self.session.get(sitemap_url, timeout=10)
                if response.status_code != 200:
                    continue
                
                if 'xml' in sitemap_url:
                    try:
                        root = ET.fromstring(response.content)
                        
                        # Handle sitemap index
                        if 'sitemapindex' in root.tag:
                            for sitemap in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap'):
                                loc = sitemap.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                                if loc is not None:
                                    sub_urls = self.get_sitemap_urls(loc.text)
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
                
                elif 'robots.txt' in sitemap_url:
                    # Extract sitemap references from robots.txt
                    sitemap_refs = re.findall(r'Sitemap:\s*(https?://\S+)', response.text)
                    for ref in sitemap_refs:
                        sub_urls = self.get_sitemap_urls(ref)
                        urls.update(sub_urls)
                        
            except Exception as e:
                logger.warning(f"Failed to process {sitemap_url}: {e}")
                continue
        
        urls = list(urls)
        logger.info(f"📋 Found {len(urls)} URLs in sitemap")
        return urls
    
    def extract_clean_text_trafilatura(self, html: str, url: str) -> Optional[Dict]:
        """Extract clean text using trafilatura"""
        try:
            # Use trafilatura for clean text extraction
            text = trafilatura.extract(
                html,
                include_formatting=False,
                include_links=False,
                include_images=False,
                favor_precision=True,
                include_tables=True
            )
            
            if not text or len(text) < 100:
                return None
            
            # Extract metadata - more robust approach
            try:
                metadata = trafilatura.bare_extraction(
                    html,
                    include_formatting=False,
                    include_links=False,
                    include_images=False,
                    favor_precision=True
                )
                
                # Handle case where metadata is a dict or has attributes
                if hasattr(metadata, 'get'):
                    title = metadata.get('title', '')
                    author = metadata.get('author', '')
                    date = metadata.get('date', '')
                    description = metadata.get('description', '')
                elif isinstance(metadata, dict):
                    title = metadata.get('title', '')
                    author = metadata.get('author', '')
                    date = metadata.get('date', '')
                    description = metadata.get('description', '')
                else:
                    # Fallback to basic extraction
                    soup = BeautifulSoup(html, 'html.parser')
                    title = soup.title.get_text(strip=True) if soup.title else ''
                    author = ''
                    date = ''
                    description = ''
                    
            except Exception as meta_error:
                logger.warning(f"Metadata extraction failed for {url}: {meta_error}")
                # Fallback to basic extraction
                soup = BeautifulSoup(html, 'html.parser')
                title = soup.title.get_text(strip=True) if soup.title else ''
                author = ''
                date = ''
                description = ''
            
            return {
                'url': url,
                'title': title,
                'content': text,
                'author': author,
                'date': date,
                'description': description,
                'extracted_at': datetime.now().isoformat(),
                'extractor': 'trafilatura',
                'content_hash': hashlib.md5(text.encode()).hexdigest()
            }
            
        except Exception as e:
            logger.error(f"Trafilatura extraction failed for {url}: {e}")
            return None
    
    def scrape_with_playwright(self, url: str) -> Optional[Dict]:
        """Scrape JS-heavy content using Playwright"""
        if not PLAYWRIGHT_AVAILABLE:
            logger.warning("Playwright not available, skipping JS content")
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
                page.goto(url, wait_until='networkidle', timeout=30000)
                
                # Wait a bit more for dynamic content
                page.wait_for_timeout(3000)
                
                # Get the rendered HTML
                html = page.content()
                title = page.title()
                
                browser.close()
                
                # Extract clean text from rendered HTML
                clean_data = self.extract_clean_text_trafilatura(html, url)
                if clean_data:
                    clean_data['title'] = title or clean_data['title']
                    clean_data['extractor'] = 'playwright+trafilatura'
                    return clean_data
                
        except Exception as e:
            logger.error(f"Playwright scraping failed for {url}: {e}")
        
        return None
    
    def scrape_url(self, url: str, use_js: bool = False) -> Optional[Dict]:
        """Scrape a single URL with fallback strategies"""
        logger.info(f"📄 Scraping: {url}")
        
        # Strategy 1: Try Playwright if JS needed or requested
        if use_js and PLAYWRIGHT_AVAILABLE:
            result = self.scrape_with_playwright(url)
            if result:
                return result
        
        # Strategy 2: Regular HTTP request + trafilatura
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            if 'text/html' not in response.headers.get('content-type', '').lower():
                logger.warning(f"Non-HTML content, skipping: {url}")
                return None
            
            clean_data = self.extract_clean_text_trafilatura(response.text, url)
            if clean_data:
                return clean_data
                
        except Exception as e:
            logger.error(f"Regular scraping failed for {url}: {e}")
        
        # Strategy 3: Fallback to Playwright if regular failed
        if not use_js and PLAYWRIGHT_AVAILABLE:
            logger.info(f"🔄 Fallback to JS scraping for: {url}")
            return self.scrape_with_playwright(url)
        
        return None
    
    def categorize_content(self, data: Dict) -> str:
        """Categorize content based on URL and content"""
        url = data['url'].lower()
        content = data['content'].lower()
        
        # URL-based categorization
        if 'werkgever' in url:
            return 'werkgevers'
        elif 'particulier' in url:
            return 'particulieren'
        elif 'uitkering' in url or 'ww' in url or 'wao' in url or 'wia' in url:
            return 'uitkeringen'
        elif 'vacature' in url or 'baan' in url or 'werk' in url:
            return 'werk'
        elif 'nieuws' in url or 'pers' in url:
            return 'nieuws'
        elif 'over' in url:
            return 'organisatie'
        
        # Content-based categorization
        if any(word in content for word in ['werkgever', 'bedrijf', 'organisatie']):
            return 'werkgevers'
        elif any(word in content for word in ['uitkering', 'ww', 'wao', 'bijstand']):
            return 'uitkeringen' 
        elif any(word in content for word in ['vacature', 'baan', 'sollicitat']):
            return 'werk'
        elif any(word in content for word in ['nieuws', 'persber']):
            return 'nieuws'
        
        return 'algemeen'
    
    def create_vector_chunks(self, data: Dict, chunk_size: int = 1000, overlap: int = 100) -> List[Dict]:
        """Create chunks optimized for vector embeddings"""
        content = data['content']
        chunks = []
        
        # Split by paragraphs first
        paragraphs = [p.strip() for p in content.split('\n') if p.strip()]
        
        current_chunk = ""
        chunk_id = 0
        
        for paragraph in paragraphs:
            # If paragraph alone is too long, split it
            if len(paragraph) > chunk_size:
                # If we have current content, finalize it
                if current_chunk:
                    chunks.append({
                        'id': f"{data['content_hash']}_{chunk_id}",
                        'text': current_chunk.strip(),
                        'metadata': {
                            'url': data['url'],
                            'title': data['title'],
                            'category': self.categorize_content(data),
                            'source_date': data.get('date', ''),
                            'chunk_type': 'paragraph_group',
                            'chunk_index': chunk_id,
                            'extracted_at': data['extracted_at']
                        }
                    })
                    chunk_id += 1
                    current_chunk = ""
                
                # Split long paragraph into sentences
                sentences = re.split(r'[.!?]+', paragraph)
                sentence_chunk = ""
                
                for sentence in sentences:
                    sentence = sentence.strip()
                    if not sentence:
                        continue
                    
                    if len(sentence_chunk + sentence) > chunk_size and sentence_chunk:
                        chunks.append({
                            'id': f"{data['content_hash']}_{chunk_id}",
                            'text': sentence_chunk.strip(),
                            'metadata': {
                                'url': data['url'],
                                'title': data['title'],
                                'category': self.categorize_content(data),
                                'source_date': data.get('date', ''),
                                'chunk_type': 'sentence_group',
                                'chunk_index': chunk_id,
                                'extracted_at': data['extracted_at']
                            }
                        })
                        chunk_id += 1
                        sentence_chunk = ""
                    
                    sentence_chunk += sentence + ". "
                
                if sentence_chunk:
                    current_chunk = sentence_chunk
            else:
                # Normal paragraph handling
                if len(current_chunk + paragraph) > chunk_size and current_chunk:
                    chunks.append({
                        'id': f"{data['content_hash']}_{chunk_id}",
                        'text': current_chunk.strip(),
                        'metadata': {
                            'url': data['url'],
                            'title': data['title'],
                            'category': self.categorize_content(data),
                            'source_date': data.get('date', ''),
                            'chunk_type': 'paragraph_group',
                            'chunk_index': chunk_id,
                            'extracted_at': data['extracted_at']
                        }
                    })
                    chunk_id += 1
                    current_chunk = ""
                
                current_chunk += paragraph + "\n"
        
        # Add final chunk
        if current_chunk:
            chunks.append({
                'id': f"{data['content_hash']}_{chunk_id}",
                'text': current_chunk.strip(),
                'metadata': {
                    'url': data['url'],
                    'title': data['title'],
                    'category': self.categorize_content(data),
                    'source_date': data.get('date', ''),
                    'chunk_type': 'final_chunk',
                    'chunk_index': chunk_id,
                    'extracted_at': data['extracted_at']
                }
            })
        
        return chunks
    
    def scrape_site(self, base_url: str, max_pages: int = 500, use_js: bool = False, delay: float = 1.0):
        """Scrape entire site intelligently"""
        logger.info(f"🚀 Starting intelligent scraping of {base_url}")
        
        # Step 1: Get URLs from sitemap
        urls = self.get_sitemap_urls(base_url)
        
        if not urls:
            logger.warning("No sitemap URLs found, would need manual URL discovery")
            return
        
        # Step 2: Scrape each URL
        scraped_count = 0
        all_chunks = []
        
        # Detect if site needs JS (check a few URLs first)
        js_needed = False
        if not use_js:
            logger.info("🔍 Testing if JavaScript is needed...")
            test_urls = urls[:3]
            js_indicators = 0
            
            for test_url in test_urls:
                try:
                    response = self.session.get(test_url, timeout=10)
                    if "javascript" in response.text.lower() and len(response.text) < 1000:
                        js_indicators += 1
                except:
                    continue
            
            if js_indicators >= 2:
                js_needed = True
                logger.info("⚡ JavaScript content detected, enabling JS scraping")
        
        for url in urls[:max_pages]:
            if scraped_count >= max_pages:
                break
            
            page_data = self.scrape_url(url, use_js=(use_js or js_needed))
            
            if page_data:
                self.collected_data.append(page_data)
                
                # Create chunks for vector database
                chunks = self.create_vector_chunks(page_data)
                all_chunks.extend(chunks)
                
                scraped_count += 1
                
                # Save progress periodically
                if scraped_count % 25 == 0:
                    self.save_data(all_chunks)
                    logger.info(f"📊 Progress: {scraped_count}/{len(urls)} pages, {len(all_chunks)} chunks")
            
            time.sleep(delay)
        
        # Final save
        self.save_data(all_chunks)
        logger.info(f"✅ Completed: {scraped_count} pages scraped, {len(all_chunks)} chunks created")
    
    def save_data(self, chunks: List[Dict]):
        """Save collected data in multiple formats"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Save raw scraped data
        raw_data_file = self.output_dir / "scraped_content" / f"raw_data_{timestamp}.json"
        with open(raw_data_file, 'w', encoding='utf-8') as f:
            json.dump(self.collected_data, f, ensure_ascii=False, indent=2)
        
        # Save vector chunks
        chunks_file = self.output_dir / "vector_chunks" / f"chunks_{timestamp}.json"
        with open(chunks_file, 'w', encoding='utf-8') as f:
            json.dump(chunks, f, ensure_ascii=False, indent=2)
        
        # Save summary stats
        stats = {
            'timestamp': timestamp,
            'pages_scraped': len(self.collected_data),
            'chunks_created': len(chunks),
            'categories': {},
            'domains': {},
            'extractors': {}
        }
        
        for chunk in chunks:
            cat = chunk['metadata']['category']
            stats['categories'][cat] = stats['categories'].get(cat, 0) + 1
            
            domain = urlparse(chunk['metadata']['url']).netloc
            stats['domains'][domain] = stats['domains'].get(domain, 0) + 1
        
        for data in self.collected_data:
            extractor = data.get('extractor', 'unknown')
            stats['extractors'][extractor] = stats['extractors'].get(extractor, 0) + 1
        
        stats_file = self.output_dir / f"stats_{timestamp}.json"
        with open(stats_file, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=2)
        
        logger.info(f"💾 Data saved: {len(self.collected_data)} pages, {len(chunks)} chunks")

def main():
    """Main function"""
    scraper = IntelligentScraper()
    
    # Step 1: Check for open data sources
    logger.info("🔍 Checking open data sources...")
    open_data = scraper.download_open_data()
    print("📊 Open Data Sources:")
    for name, info in open_data.items():
        print(f"  - {name}: {info.get('status', 'unknown')}")
    
    # Step 2: Scrape UWV.nl
    logger.info("🏢 Starting UWV.nl scraping...")
    scraper.scrape_site('https://www.uwv.nl/', max_pages=300, delay=0.8)
    
    # Step 3: Scrape Werk.nl (if accessible)
    logger.info("💼 Starting Werk.nl scraping...")
    try:
        scraper.scrape_site('https://www.werk.nl/', max_pages=200, delay=0.8)
    except Exception as e:
        logger.error(f"Werk.nl scraping failed: {e}")
    
    logger.info("🎉 All scraping completed!")

if __name__ == "__main__":
    main()
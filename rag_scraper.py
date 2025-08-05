#!/usr/bin/env python3
"""
RAG-Optimized Web Scraper for UWV.nl and Werk.nl
Extracts clean content in vector database ready format
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import json
import time
import re
from pathlib import Path
from datetime import datetime
import hashlib
from typing import Dict, List, Optional, Tuple
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RAGScraper:
    def __init__(self, output_dir: str = "rag_data"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        # Session setup
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'nl-NL,nl;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
        })
        
        # Content selectors for different sites
        self.content_selectors = {
            'uwv.nl': {
                'main_content': ['main', '.main-content', '#main', '.content', 'article'],
                'title': ['h1', '.page-title', '.article-title', 'title'],
                'remove': ['nav', '.navigation', '.breadcrumb', '.sidebar', 'footer', '.footer', 
                          '.cookie-banner', '.advertisement', '.social-share', '.related-links',
                          '.print-button', '.back-to-top', '.skip-links']
            },
            'werk.nl': {
                'main_content': ['main', '.main-content', '#content', '.page-content', 'article'],
                'title': ['h1', '.page-title', '.content-title', 'title'],
                'remove': ['nav', '.nav', '.navigation', '.breadcrumb', '.sidebar', 'footer', 
                          '.cookie-consent', '.advertisement', '.social-media', '.related-content']
            }
        }
        
        self.scraped_data = []
        self.visited_urls = set()
        
    def get_site_config(self, url: str) -> Dict:
        """Get site-specific configuration"""
        domain = urlparse(url).netloc.lower()
        if 'uwv.nl' in domain:
            return self.content_selectors['uwv.nl']
        elif 'werk.nl' in domain:
            return self.content_selectors['werk.nl']
        else:
            return self.content_selectors['uwv.nl']  # Default fallback
    
    def extract_clean_content(self, html: str, url: str) -> Dict:
        """Extract clean, structured content from HTML"""
        soup = BeautifulSoup(html, 'html.parser')
        config = self.get_site_config(url)
        
        # Remove unwanted elements first
        for selector in config['remove']:
            for element in soup.select(selector):
                element.decompose()
        
        # Remove script and style elements
        for script in soup(["script", "style", "noscript"]):
            script.decompose()
        
        # Extract title
        title = ""
        for title_selector in config['title']:
            title_elem = soup.select_one(title_selector)
            if title_elem:
                title = title_elem.get_text(strip=True)
                break
        
        if not title:
            title = soup.title.get_text(strip=True) if soup.title else "Untitled"
        
        # Try to find main content using multiple strategies
        main_content = ""
        content_elem = None
        
        # Strategy 1: Try specific selectors
        for selector in config['main_content']:
            content_elem = soup.select_one(selector)
            if content_elem:
                text = content_elem.get_text(separator=' ', strip=True)
                if len(text) > 100:  # Must have substantial content
                    break
            content_elem = None
        
        # Strategy 2: Find the largest text block
        if not content_elem:
            best_elem = None
            best_length = 0
            
            for tag in ['div', 'section', 'article', 'main']:
                for elem in soup.find_all(tag):
                    text = elem.get_text(separator=' ', strip=True)
                    if len(text) > best_length and len(text) > 200:
                        best_elem = elem
                        best_length = len(text)
            
            content_elem = best_elem
        
        # Strategy 3: Fallback to body
        if not content_elem:
            content_elem = soup.body or soup
        
        # Extract and clean content
        if content_elem:
            main_content = self._clean_text(content_elem.get_text(separator=' ', strip=True))
        
        # If still too short, try to get all meaningful text
        if len(main_content) < 100:
            # Remove more noise elements
            for noise in soup.find_all(['header', 'nav', 'footer', 'aside']):
                noise.decompose()
            
            # Get all text from remaining elements
            all_text = soup.get_text(separator=' ', strip=True)
            main_content = self._clean_text(all_text)
            
            # Final fallback: get all visible text without cleaning much
            if len(main_content) < 100:
                visible_text = ""
                for element in soup.find_all(text=True):
                    if element.parent.name not in ['script', 'style', 'meta', 'head', 'title']:
                        text = str(element).strip()
                        if len(text) > 2:  # Skip very short text fragments
                            visible_text += text + " "
                
                main_content = self._clean_text(visible_text)
        
        # Extract metadata
        metadata = self._extract_metadata(soup, url)
        
        # Extract sections/headings for better chunking
        sections = self._extract_sections(content_elem if content_elem else soup)
        
        return {
            'url': url,
            'title': title,
            'content': main_content,
            'sections': sections,
            'metadata': metadata,
            'scraped_at': datetime.now().isoformat(),
            'content_hash': hashlib.md5(main_content.encode()).hexdigest()
        }
    
    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep Dutch characters
        text = re.sub(r'[^\w\s\.,!?;:()\-\u00C0-\u017F]', '', text)
        return text.strip()
    
    def _extract_metadata(self, soup: BeautifulSoup, url: str) -> Dict:
        """Extract metadata from page"""
        metadata = {
            'domain': urlparse(url).netloc,
            'path': urlparse(url).path,
            'language': 'nl'  # Default
        }
        
        # Extract language
        html_tag = soup.find('html')
        if html_tag and html_tag.get('lang'):
            metadata['language'] = html_tag.get('lang')
        
        # Extract meta description
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        if meta_desc:
            metadata['description'] = meta_desc.get('content', '')
        
        # Extract keywords
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords:
            metadata['keywords'] = meta_keywords.get('content', '').split(',')
        
        # Extract published date if available
        date_selectors = [
            'meta[property="article:published_time"]',
            'meta[name="publication-date"]',
            '.publish-date',
            '.date-published'
        ]
        
        for selector in date_selectors:
            date_elem = soup.select_one(selector)
            if date_elem:
                date_text = date_elem.get('content') or date_elem.get_text()
                if date_text:
                    metadata['published_date'] = date_text.strip()
                    break
        
        # Categorize based on URL path
        path = urlparse(url).path.lower()
        if 'werkgever' in path:
            metadata['category'] = 'werkgevers'
        elif 'particulier' in path or 'individu' in path:
            metadata['category'] = 'particulieren'
        elif 'uitkering' in path:
            metadata['category'] = 'uitkeringen'
        elif 'werk' in path or 'vacature' in path:
            metadata['category'] = 'werk'
        elif 'nieuws' in path or 'pers' in path:
            metadata['category'] = 'nieuws'
        elif 'over' in path:
            metadata['category'] = 'over_uwv'
        else:
            metadata['category'] = 'algemeen'
        
        return metadata
    
    def _extract_sections(self, content_elem) -> List[Dict]:
        """Extract sections with headings for better chunking"""
        sections = []
        current_section = {'heading': '', 'content': ''}
        
        for element in content_elem.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'li']):
            if element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                # Save previous section if it has content
                if current_section['content'].strip():
                    sections.append(current_section.copy())
                
                # Start new section
                current_section = {
                    'heading': element.get_text(strip=True),
                    'content': '',
                    'level': int(element.name[1])
                }
            else:
                # Add content to current section
                text = element.get_text(strip=True)
                if text:
                    current_section['content'] += text + ' '
        
        # Add final section
        if current_section['content'].strip():
            sections.append(current_section)
        
        return sections
    
    def chunk_content(self, content: str, sections: List[Dict], max_chunk_size: int = 1000) -> List[Dict]:
        """Split content into chunks suitable for vector embeddings"""
        chunks = []
        
        if sections:
            # Use sections for intelligent chunking
            for i, section in enumerate(sections):
                section_text = f"{section.get('heading', '')} {section.get('content', '')}".strip()
                
                if len(section_text) <= max_chunk_size:
                    # Section fits in one chunk
                    chunks.append({
                        'chunk_id': i,
                        'text': section_text,
                        'heading': section.get('heading', ''),
                        'type': 'section'
                    })
                else:
                    # Split large section into smaller chunks
                    words = section_text.split()
                    current_chunk = []
                    chunk_counter = 0
                    
                    for word in words:
                        current_chunk.append(word)
                        
                        if len(' '.join(current_chunk)) >= max_chunk_size:
                            chunks.append({
                                'chunk_id': f"{i}_{chunk_counter}",
                                'text': ' '.join(current_chunk),
                                'heading': section.get('heading', ''),
                                'type': 'subsection'
                            })
                            current_chunk = []
                            chunk_counter += 1
                    
                    # Add remaining content
                    if current_chunk:
                        chunks.append({
                            'chunk_id': f"{i}_{chunk_counter}",
                            'text': ' '.join(current_chunk),
                            'heading': section.get('heading', ''),
                            'type': 'subsection'
                        })
        else:
            # Fallback: simple text chunking
            words = content.split()
            current_chunk = []
            chunk_id = 0
            
            for word in words:
                current_chunk.append(word)
                
                if len(' '.join(current_chunk)) >= max_chunk_size:
                    chunks.append({
                        'chunk_id': chunk_id,
                        'text': ' '.join(current_chunk),
                        'heading': '',
                        'type': 'text_chunk'
                    })
                    current_chunk = []
                    chunk_id += 1
            
            if current_chunk:
                chunks.append({
                    'chunk_id': chunk_id,
                    'text': ' '.join(current_chunk),
                    'heading': '',
                    'type': 'text_chunk'
                })
        
        return chunks
    
    def scrape_url(self, url: str) -> Optional[Dict]:
        """Scrape a single URL and return structured data"""
        if url in self.visited_urls:
            return None
        
        logger.info(f"Scraping: {url}")
        self.visited_urls.add(url)
        
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            
            # Check if it's HTML
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                logger.warning(f"Skipping non-HTML content: {url}")
                return None
            
            # Extract clean content
            page_data = self.extract_clean_content(response.text, url)
            
            # Debug content length
            content_length = len(page_data['content'])
            logger.info(f"Extracted {content_length} characters from {url}")
            
            # Skip if content is too short (likely error page)
            if content_length < 50:  # Lowered threshold
                logger.warning(f"Content too short ({content_length} chars), skipping: {url}")
                return None
            
            # Create chunks
            chunks = self.chunk_content(page_data['content'], page_data['sections'])
            page_data['chunks'] = chunks
            page_data['chunk_count'] = len(chunks)
            
            return page_data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return None
    
    def discover_urls(self, start_url: str, max_urls: int = 1000) -> List[str]:
        """Discover URLs from sitemap and crawling"""
        urls = set()
        domain = urlparse(start_url).netloc
        
        # Try sitemap first
        sitemap_urls = [
            f"https://{domain}/sitemap.xml",
            f"https://{domain}/robots.txt"
        ]
        
        for sitemap_url in sitemap_urls:
            try:
                response = self.session.get(sitemap_url, timeout=10)
                if response.status_code == 200:
                    if 'xml' in sitemap_url:
                        # Parse XML sitemap
                        import xml.etree.ElementTree as ET
                        try:
                            root = ET.fromstring(response.text)
                            for url_elem in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                                loc_elem = url_elem.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                                if loc_elem is not None:
                                    urls.add(loc_elem.text)
                        except:
                            # Fallback regex
                            found = re.findall(r'<loc>(https?://[^<]+)</loc>', response.text)
                            urls.update(found)
                    else:
                        # Parse robots.txt for sitemaps
                        sitemap_refs = re.findall(r'Sitemap:\s*(https?://[^\s]+)', response.text)
                        for ref in sitemap_refs:
                            try:
                                sub_response = self.session.get(ref, timeout=10)
                                if sub_response.status_code == 200:
                                    found = re.findall(r'<loc>(https?://[^<]+)</loc>', sub_response.text)
                                    urls.update(found)
                            except:
                                continue
            except Exception as e:
                logger.warning(f"Could not fetch sitemap {sitemap_url}: {e}")
        
        # Filter to same domain and limit
        same_domain_urls = [url for url in urls if urlparse(url).netloc == domain]
        
        logger.info(f"Found {len(same_domain_urls)} URLs from sitemap for {domain}")
        return same_domain_urls[:max_urls]
    
    def scrape_site(self, start_url: str, max_pages: int = 1000, delay: float = 1.0):
        """Scrape an entire site"""
        logger.info(f"Starting scrape of {start_url}")
        
        # Discover URLs
        urls_to_scrape = self.discover_urls(start_url, max_pages)
        
        if not urls_to_scrape:
            logger.warning("No URLs found, trying basic crawl")
            urls_to_scrape = [start_url]
        
        scraped_count = 0
        
        for url in urls_to_scrape:
            if scraped_count >= max_pages:
                break
            
            page_data = self.scrape_url(url)
            if page_data:
                self.scraped_data.append(page_data)
                scraped_count += 1
                
                # Save progress periodically
                if scraped_count % 50 == 0:
                    self.save_data()
                    logger.info(f"Progress: {scraped_count}/{len(urls_to_scrape)} pages scraped")
            
            time.sleep(delay)
        
        logger.info(f"Scraping completed. Total pages: {scraped_count}")
        self.save_data()
    
    def save_data(self):
        """Save scraped data in vector database ready format"""
        # Save complete dataset
        output_file = self.output_dir / f"scraped_data_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(self.scraped_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Data saved to {output_file}")
        
        # Create vector database ready format (chunks only)
        chunks_data = []
        
        for page in self.scraped_data:
            for chunk in page.get('chunks', []):
                chunk_record = {
                    'id': f"{page['content_hash']}_{chunk['chunk_id']}",
                    'text': chunk['text'],
                    'metadata': {
                        'url': page['url'],
                        'title': page['title'],
                        'heading': chunk.get('heading', ''),
                        'chunk_type': chunk.get('type', ''),
                        'category': page['metadata'].get('category', ''),
                        'domain': page['metadata']['domain'],
                        'language': page['metadata'].get('language', 'nl'),
                        'scraped_at': page['scraped_at']
                    }
                }
                chunks_data.append(chunk_record)
        
        # Save chunks for vector database
        chunks_file = self.output_dir / f"vector_chunks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        with open(chunks_file, 'w', encoding='utf-8') as f:
            json.dump(chunks_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Vector chunks saved to {chunks_file}")
        logger.info(f"Total chunks created: {len(chunks_data)}")
        
        return output_file, chunks_file

def main():
    """Main scraping function"""
    scraper = RAGScraper()
    
    # Scrape UWV.nl
    logger.info("Starting UWV.nl scrape...")
    scraper.scrape_site('https://www.uwv.nl/', max_pages=1000, delay=0.8)
    
    # Clear visited URLs for next site
    scraper.visited_urls.clear()
    
    # Scrape Werk.nl
    logger.info("Starting Werk.nl scrape...")
    scraper.scrape_site('https://www.werk.nl/', max_pages=500, delay=0.8)
    
    # Final save
    scraper.save_data()
    
    logger.info("All scraping completed!")

if __name__ == "__main__":
    main()
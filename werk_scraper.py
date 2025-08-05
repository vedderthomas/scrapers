import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
import os
import re
from pathlib import Path

def create_safe_filename(url):
    """Convert URL to safe filename"""
    parsed = urlparse(url)
    path = parsed.path.strip('/').replace('/', '_')
    if parsed.query:
        path += '_' + re.sub(r'[^\w\-_.]', '_', parsed.query)[:50]
    return path or 'index'

def get_werk_links_from_sitemap():
    """Try to get links from werk.nl sitemap first"""
    sitemap_urls = [
        'https://www.werk.nl/sitemap.xml',
        'https://www.werk.nl/robots.txt'
    ]
    
    found_urls = set()
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    })
    
    for sitemap_url in sitemap_urls:
        try:
            response = session.get(sitemap_url, timeout=10)
            if response.status_code == 200:
                print(f"Found sitemap: {sitemap_url}")
                content = response.text
                
                # Extract URLs from XML sitemap
                if 'xml' in sitemap_url:
                    import xml.etree.ElementTree as ET
                    try:
                        root = ET.fromstring(content)
                        for url_elem in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                            loc_elem = url_elem.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                            if loc_elem is not None:
                                found_urls.add(loc_elem.text)
                    except:
                        # Fallback to regex if XML parsing fails
                        urls = re.findall(r'<loc>(https://www\.werk\.nl/[^<]+)</loc>', content)
                        found_urls.update(urls)
                
                # Extract URLs from robots.txt
                elif 'robots.txt' in sitemap_url:
                    sitemap_refs = re.findall(r'Sitemap:\s*(https?://[^\s]+)', content)
                    for ref in sitemap_refs:
                        try:
                            sub_response = session.get(ref, timeout=10)
                            if sub_response.status_code == 200:
                                urls = re.findall(r'<loc>(https://www\.werk\.nl/[^<]+)</loc>', sub_response.text)
                                found_urls.update(urls)
                        except:
                            continue
                            
        except Exception as e:
            print(f"Could not fetch {sitemap_url}: {e}")
    
    return list(found_urls)

def process_xml_sitemaps(session):
    """Process XML sitemaps from werk.nl"""
    xml_sitemaps = [
        'https://www.werk.nl/werkzoekenden/sitemap.xml',
        'https://www.werk.nl/werkgevers/sitemap.xml', 
        'https://www.werk.nl/wsp/sitemap.xml',
        'https://www.werk.nl/arbeidsmarktinformatie/sitemap.xml'
    ]
    
    found_urls = set()
    
    for sitemap_url in xml_sitemaps:
        try:
            print(f"Processing XML sitemap: {sitemap_url}")
            response = session.get(sitemap_url, timeout=15)
            if response.status_code == 200:
                content = response.text
                # Extract URLs from XML
                import xml.etree.ElementTree as ET
                try:
                    root = ET.fromstring(content)
                    for url_elem in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                        loc_elem = url_elem.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                        if loc_elem is not None:
                            found_urls.add(loc_elem.text)
                except:
                    # Fallback to regex
                    urls = re.findall(r'<loc>(https://www\.werk\.nl/[^<]+)</loc>', content)
                    found_urls.update(urls)
                    
                print(f"  Found {len(found_urls)} URLs so far")
        except Exception as e:
            print(f"  Error processing {sitemap_url}: {e}")
    
    return list(found_urls)

def crawl_website(start_url, max_pages=10000, delay=0.8, save_content=True):
    """
    Enhanced crawler for werk.nl
    """
    visited = set()
    all_urls = []
    
    # Setup directories
    if save_content:
        Path('werk_scraped_pages').mkdir(exist_ok=True)
    
    # Setup session
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'nl-NL,nl;q=0.9,en;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1'
    })
    
    print(f"Starting enhanced crawl of {start_url}")
    
    # Process XML sitemaps
    print("Processing XML sitemaps...")
    xml_urls = process_xml_sitemaps(session)
    
    # Start with main page and XML sitemap URLs
    to_visit = [start_url] + xml_urls
    
    # Common werk.nl page patterns to try
    common_paths = [
        '/werkzoekenden',
        '/werkgevers',
        '/wsp',
        '/arbeidsmarktinformatie',
        '/vacatures',
        '/cv',
        '/solliciteren',
        '/stages'
    ]
    
    # Add common paths to visit list
    for path in common_paths:
        full_url = urljoin(start_url, path)
        if full_url not in to_visit:
            to_visit.append(full_url)
    
    print(f"Total URLs to check: {len(to_visit)}")
    
    while to_visit and len(visited) < max_pages:
        current_url = to_visit.pop(0)
        if current_url in visited:
            continue
        
        print(f"[{len(visited)+1}/{min(max_pages, len(to_visit)+len(visited)+1)}] Checking: {current_url}")
        visited.add(current_url)
        
        try:
            response = session.get(current_url, timeout=15, allow_redirects=True)
            
            # Handle different response codes
            if response.status_code == 404:
                print(f"  404 Not Found - skipping")
                continue
            elif response.status_code != 200:
                print(f"  HTTP {response.status_code} - skipping")
                continue
            
            # Check if it's HTML content
            content_type = response.headers.get('content-type', '').lower()
            if 'text/html' not in content_type:
                print(f"  Non-HTML content ({content_type}) - skipping")
                continue
            
            # Successfully accessed page
            all_urls.append(current_url)
            print(f"  ✓ Successfully accessed")
            
            if save_content:
                filename = create_safe_filename(current_url)
                filepath = Path('werk_scraped_pages') / f'{filename}.html'
                
                counter = 1
                while filepath.exists():
                    filepath = Path('werk_scraped_pages') / f'{filename}_{counter}.html'
                    counter += 1
                
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(response.text)
                print(f"    Saved to: {filepath}")
            
            # Parse for additional links
            soup = BeautifulSoup(response.text, 'html.parser')
            
            links_found = 0
            for link in soup.find_all('a', href=True):
                href = link['href']
                absolute_url = urljoin(current_url, href)
                
                # Only same domain
                if urlparse(absolute_url).netloc == urlparse(start_url).netloc:
                    clean_url = absolute_url.split('#')[0].split('?')[0]  # Remove fragments and queries
                    
                    # Skip certain file types
                    if any(clean_url.lower().endswith(ext) for ext in ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.zip', '.png', '.jpg', '.jpeg', '.gif']):
                        continue
                    
                    if clean_url not in visited and clean_url not in to_visit:
                        to_visit.append(clean_url)
                        links_found += 1
            
            if links_found > 0:
                print(f"    Found {links_found} new links")
            
            time.sleep(delay)
            
        except requests.exceptions.RequestException as e:
            print(f"  Request error: {e}")
        except Exception as e:
            print(f"  Unexpected error: {e}")
    
    # Save results
    with open('werk_urls.txt', 'w', encoding='utf-8') as f:
        for url in sorted(all_urls):
            f.write(url + '\n')
    
    print(f"\n🎉 Crawl completed!")
    print(f"📊 Total accessible URLs: {len(all_urls)}")
    print(f"💾 URLs saved to: werk_urls.txt")
    if save_content:
        print(f"📁 HTML files saved to: werk_scraped_pages/")
    
    return all_urls

if __name__ == "__main__":
    # Start crawling werk.nl with enhanced approach - NO LIMIT
    urls = crawl_website(
        start_url='https://www.werk.nl/', 
        max_pages=10000,  # Much higher limit to get everything
        delay=0.8,  # Faster crawling
        save_content=True
    )
    
    print(f"\nSample URLs found:")
    for url in urls[:10]:
        print(f"  - {url}")
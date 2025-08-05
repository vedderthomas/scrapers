#!/usr/bin/env python3
"""
Intelligent Scraper Runner
Production-ready runner for the intelligent multi-source scraper
"""

import argparse
import json
import time
import signal
import sys
from pathlib import Path
from datetime import datetime
from intelligent_scraper import IntelligentScraper
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ScraperRunner:
    def __init__(self):
        self.scraper = None
        self.start_time = None
        
    def signal_handler(self, signum, frame):
        """Handle graceful shutdown"""
        logger.info("🛑 Received shutdown signal, saving progress...")
        if self.scraper:
            self.scraper.save_data([])  # Save current progress
        sys.exit(0)
    
    def run_full_scrape(self, args):
        """Run full scraping operation"""
        self.start_time = datetime.now()
        logger.info("🚀 Starting intelligent scraping operation")
        logger.info(f"Parameters: UWV={args.uwv_pages}, Werk={args.werk_pages}, Delay={args.delay}")
        
        self.scraper = IntelligentScraper(output_dir=args.output_dir)
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
        
        try:
            # Step 1: Check open data
            if not args.skip_opendata:
                logger.info("📊 Checking open data sources...")
                open_data = self.scraper.download_open_data()
                
                print("🔍 Open Data Sources Found:")
                for name, info in open_data.items():
                    status = info.get('status', 'unknown')
                    if status == 'manual_download_required':
                        print(f"  📋 {name}: Manual download required")
                        print(f"     URL: {info.get('url')}")
                        print(f"     Note: {info.get('note')}")
                    else:
                        print(f"  📋 {name}: {status}")
                print()
            
            # Step 2: Scrape UWV.nl
            if args.uwv_pages > 0:
                logger.info("🏢 Starting UWV.nl scraping...")
                print("🏢 Scraping UWV.nl...")
                self.scraper.scrape_site(
                    'https://www.uwv.nl/', 
                    max_pages=args.uwv_pages, 
                    delay=args.delay,
                    use_js=args.force_js
                )
                
                # Show intermediate stats
                self.show_progress_stats()
                print()
            
            # Step 3: Scrape Werk.nl
            if args.werk_pages > 0:
                logger.info("💼 Starting Werk.nl scraping...")
                print("💼 Scraping Werk.nl...")
                try:
                    # Clear visited URLs for new site
                    self.scraper.visited_urls = set()
                    
                    self.scraper.scrape_site(
                        'https://www.werk.nl/', 
                        max_pages=args.werk_pages, 
                        delay=args.delay,
                        use_js=args.force_js
                    )
                except Exception as e:
                    logger.error(f"Werk.nl scraping failed: {e}")
                    print(f"⚠️ Werk.nl scraping failed: {e}")
            
            # Final statistics
            self.show_final_stats()
            
            logger.info("✅ Scraping operation completed successfully")
            
        except KeyboardInterrupt:
            logger.info("🛑 Operation interrupted by user")
            self.show_final_stats()
        except Exception as e:
            logger.error(f"❌ Scraping operation failed: {e}")
            print(f"❌ Error: {e}")
            self.show_final_stats()
    
    def show_progress_stats(self):
        """Show current progress statistics"""
        if not self.scraper or not self.scraper.collected_data:
            return
        
        data = self.scraper.collected_data
        
        print(f"📊 Current Progress:")
        print(f"   Pages scraped: {len(data)}")
        
        # Category breakdown
        categories = {}
        extractors = {}
        
        for page in data:
            # Categories (approximate from content)
            url = page['url'].lower()
            if 'werkgever' in url:
                cat = 'werkgevers'
            elif 'particulier' in url:
                cat = 'particulieren'
            elif any(word in url for word in ['uitkering', 'ww', 'wao', 'wia']):
                cat = 'uitkeringen'
            elif 'nieuws' in url:
                cat = 'nieuws'
            else:
                cat = 'algemeen'
            
            categories[cat] = categories.get(cat, 0) + 1
            
            # Extractors
            extractor = page.get('extractor', 'unknown')
            extractors[extractor] = extractors.get(extractor, 0) + 1
        
        print("   Categories:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
            print(f"     - {cat}: {count}")
        
        print("   Extraction methods:")
        for ext, count in sorted(extractors.items(), key=lambda x: x[1], reverse=True):
            print(f"     - {ext}: {count}")
    
    def show_final_stats(self):
        """Show comprehensive final statistics"""
        print("\n" + "="*60)
        print("📊 FINAL SCRAPING STATISTICS")
        print("="*60)
        
        if self.start_time:
            duration = datetime.now() - self.start_time
            print(f"⏱️ Total time: {duration}")
        
        # Find latest stats file
        output_dir = Path(self.scraper.output_dir if self.scraper else "intelligent_data")
        stats_files = list(output_dir.glob("stats_*.json"))
        
        if not stats_files:
            print("❌ No statistics files found")
            return
        
        latest_stats = sorted(stats_files, key=lambda x: x.stat().st_mtime)[-1]
        
        try:
            with open(latest_stats, 'r', encoding='utf-8') as f:
                stats = json.load(f)
            
            print(f"📄 Pages scraped: {stats['pages_scraped']}")
            print(f"🧩 Chunks created: {stats['chunks_created']}")
            print(f"📈 Avg chunks per page: {stats['chunks_created']/stats['pages_scraped']:.1f}")
            
            print(f"\n📋 Content categories:")
            for cat, count in sorted(stats['categories'].items(), key=lambda x: x[1], reverse=True):
                print(f"   - {cat}: {count} chunks")
            
            print(f"\n🌐 Domains:")
            for domain, count in sorted(stats['domains'].items(), key=lambda x: x[1], reverse=True):
                print(f"   - {domain}: {count} chunks")
            
            print(f"\n🔧 Extraction methods:")
            for extractor, count in sorted(stats['extractors'].items(), key=lambda x: x[1], reverse=True):
                print(f"   - {extractor}: {count} pages")
            
            # File information
            raw_files = list((output_dir / "scraped_content").glob("*.json"))
            chunk_files = list((output_dir / "vector_chunks").glob("*.json"))
            
            if raw_files:
                latest_raw = sorted(raw_files, key=lambda x: x.stat().st_mtime)[-1]
                raw_size = latest_raw.stat().st_size / (1024*1024)
                print(f"\n💾 Raw data file: {latest_raw.name} ({raw_size:.1f} MB)")
            
            if chunk_files:
                latest_chunks = sorted(chunk_files, key=lambda x: x.stat().st_mtime)[-1]
                chunk_size = latest_chunks.stat().st_size / (1024*1024)
                print(f"🧩 Vector chunks file: {latest_chunks.name} ({chunk_size:.1f} MB)")
            
        except Exception as e:
            print(f"❌ Error reading statistics: {e}")
        
        print("\n✅ Data ready for vector database import!")
        print("💡 Next steps:")
        print("   1. Import vector chunks JSON into your vector database")
        print("   2. Create embeddings for each chunk's text field")
        print("   3. Use metadata for filtering and context in RAG queries")
        print("   4. Build your chatbot with the embedded knowledge base")
    
def main():
    parser = argparse.ArgumentParser(
        description='Intelligent Multi-Source Scraper for RAG/Vector Database',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full scrape (UWV + Werk.nl)
  python run_intelligent_scraper.py --uwv-pages 500 --werk-pages 200
  
  # UWV only, fast scraping
  python run_intelligent_scraper.py --uwv-pages 1000 --werk-pages 0 --delay 0.5
  
  # Force JavaScript for all pages
  python run_intelligent_scraper.py --uwv-pages 100 --force-js
  
  # Custom output directory
  python run_intelligent_scraper.py --uwv-pages 300 --output-dir my_data
  
  # Skip open data check
  python run_intelligent_scraper.py --uwv-pages 200 --skip-opendata
        """
    )
    
    parser.add_argument('--uwv-pages', type=int, default=500,
                        help='Maximum pages to scrape from UWV.nl (default: 500)')
    parser.add_argument('--werk-pages', type=int, default=200,
                        help='Maximum pages to scrape from Werk.nl (default: 200)')
    parser.add_argument('--delay', type=float, default=0.8,
                        help='Delay between requests in seconds (default: 0.8)')
    parser.add_argument('--force-js', action='store_true',
                        help='Force JavaScript rendering for all pages')
    parser.add_argument('--output-dir', default='intelligent_data',
                        help='Output directory for scraped data (default: intelligent_data)')
    parser.add_argument('--skip-opendata', action='store_true',
                        help='Skip open data source checking')
    parser.add_argument('--stats-only', action='store_true',
                        help='Only show statistics from previous runs')
    
    args = parser.parse_args()
    
    runner = ScraperRunner()
    
    if args.stats_only:
        runner.scraper = IntelligentScraper(output_dir=args.output_dir)
        runner.show_final_stats()
        return
    
    # Validate arguments
    if args.uwv_pages == 0 and args.werk_pages == 0:
        print("❌ Error: At least one of --uwv-pages or --werk-pages must be > 0")
        return
    
    if args.delay < 0.1:
        print("⚠️ Warning: Very low delay may cause rate limiting")
    
    print("🎯 Intelligent UWV/Werk.nl Scraper for RAG/Vector Database")
    print("="*60)
    print(f"📊 Configuration:")
    print(f"   UWV pages: {args.uwv_pages}")
    print(f"   Werk pages: {args.werk_pages}")
    print(f"   Delay: {args.delay}s")
    print(f"   Force JS: {args.force_js}")
    print(f"   Output: {args.output_dir}")
    print(f"   Skip open data: {args.skip_opendata}")
    print()
    
    # Start scraping
    runner.run_full_scrape(args)

if __name__ == "__main__":
    main()
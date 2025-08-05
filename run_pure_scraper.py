#!/usr/bin/env python3
"""
Pure Content Scraper Runner
Maximum content extraction without RAG preprocessing
"""

import argparse
import sys
from pure_content_scraper import PureContentScraper

def main():
    parser = argparse.ArgumentParser(
        description='Pure Content Scraper - Maximum content extraction',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scrape UWV completely (no limits)
  python run_pure_scraper.py uwv
  
  # Scrape both sites completely
  python run_pure_scraper.py both
  
  # Fast unlimited scraping
  python run_pure_scraper.py uwv --delay 0.3
        """)
    
    parser.add_argument('target', choices=['uwv', 'werk', 'both'], 
                        help='Which site(s) to scrape')
    parser.add_argument('--pages', type=int, default=None,
                        help='Pages for single site scraping (default: unlimited)')
    parser.add_argument('--uwv-pages', type=int, default=None,
                        help='UWV pages for both sites (default: unlimited)')
    parser.add_argument('--werk-pages', type=int, default=None,
                        help='Werk.nl pages for both sites (default: unlimited)')
    parser.add_argument('--delay', type=float, default=0.6,
                        help='Delay between requests (default: 0.6)')
    parser.add_argument('--output', default='pure_content',
                        help='Output directory (default: pure_content)')
    
    args = parser.parse_args()
    
    print("🎯 PURE CONTENT SCRAPER")
    print("="*50)
    print("Focus: Maximum content extraction")
    print("Output: Clean, complete content for your vector database")
    print()
    
    scraper = PureContentScraper(output_dir=args.output)
    
    try:
        if args.target == 'uwv':
            print(f"🏢 Scraping UWV.nl ({args.pages} pages)")
            scraper.scrape_all_content('https://www.uwv.nl/', 
                                     max_pages=args.pages, 
                                     delay=args.delay)
        
        elif args.target == 'werk':
            print(f"💼 Scraping Werk.nl ({args.pages} pages)")
            scraper.scrape_all_content('https://www.werk.nl/', 
                                     max_pages=args.pages, 
                                     delay=args.delay)
        
        elif args.target == 'both':
            print(f"🏢 Scraping UWV.nl ({args.uwv_pages} pages)")
            scraper.scrape_all_content('https://www.uwv.nl/', 
                                     max_pages=args.uwv_pages, 
                                     delay=args.delay)
            
            print(f"\n💼 Scraping Werk.nl ({args.werk_pages} pages)")
            try:
                scraper.scrape_all_content('https://www.werk.nl/', 
                                         max_pages=args.werk_pages, 
                                         delay=args.delay)
            except Exception as e:
                print(f"⚠️ Werk.nl scraping failed: {e}")
        
        print("\n🎉 Scraping completed successfully!")
        
    except KeyboardInterrupt:
        print("\n⚠️ Interrupted by user")
        scraper.save_content()
        scraper.print_final_stats()
    except Exception as e:
        print(f"\n❌ Error: {e}")
        scraper.save_content()
        sys.exit(1)

if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
RAG Scraper Runner - Monitor and control the scraping process
"""

import subprocess
import time
import json
from pathlib import Path
import argparse
import signal
import sys

class RAGScraperRunner:
    def __init__(self):
        self.process = None
        self.output_dir = Path("rag_data")
        
    def start_scraping(self, sites=['uwv', 'werk'], max_pages_uwv=1000, max_pages_werk=500):
        """Start the scraping process"""
        print("🚀 Starting RAG-optimized scraping...")
        print(f"📊 Target sites: {', '.join(sites)}")
        print(f"📄 Max pages - UWV: {max_pages_uwv}, Werk: {max_pages_werk}")
        print("="*60)
        
        # Prepare command
        cmd = ['python', 'rag_scraper.py']
        
        # Start process
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        return self.process.pid
    
    def monitor_progress(self):
        """Monitor scraping progress"""
        print("📊 Monitoring progress (Ctrl+C to stop monitoring)...")
        print("="*60)
        
        try:
            while self.process and self.process.poll() is None:
                # Count output files
                if self.output_dir.exists():
                    json_files = list(self.output_dir.glob("*.json"))
                    data_files = [f for f in json_files if "scraped_data" in f.name]
                    chunk_files = [f for f in json_files if "vector_chunks" in f.name]
                    
                    print(f"📁 Output files: {len(json_files)} total")
                    print(f"   - Data files: {len(data_files)}")
                    print(f"   - Chunk files: {len(chunk_files)}")
                    
                    # Show latest data file stats
                    if data_files:
                        latest_data = sorted(data_files, key=lambda x: x.stat().st_mtime)[-1]
                        try:
                            with open(latest_data, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                                total_pages = len(data)
                                total_chunks = sum(page.get('chunk_count', 0) for page in data)
                                print(f"📄 Latest progress: {total_pages} pages, {total_chunks} chunks")
                                
                                # Show sample URLs by category
                                categories = {}
                                for page in data[-10:]:  # Last 10 pages
                                    cat = page.get('metadata', {}).get('category', 'unknown')
                                    if cat not in categories:
                                        categories[cat] = []
                                    categories[cat].append(page['url'])
                                
                                print("📋 Recent categories:")
                                for cat, urls in categories.items():
                                    print(f"   - {cat}: {len(urls)} pages")
                        except:
                            print("📄 Data file found but couldn't read stats")
                
                # Show process output
                if self.process.stdout:
                    try:
                        line = self.process.stdout.readline()
                        if line:
                            print(f"📝 {line.strip()}")
                    except:
                        pass
                
                time.sleep(3)
                print("-" * 40)
                
        except KeyboardInterrupt:
            print("\n⏸️  Monitoring stopped (scraper continues)")
            if self.process:
                print(f"Process ID: {self.process.pid}")
                print("To stop scraper: kill -9 {self.process.pid}")
            return
    
    def stop_scraping(self):
        """Stop the scraping process"""
        if self.process:
            print("🛑 Stopping scraper...")
            self.process.terminate()
            time.sleep(5)
            if self.process.poll() is None:
                self.process.kill()
            print("✅ Scraper stopped")
    
    def show_final_stats(self):
        """Show final statistics"""
        print("\n" + "="*60)
        print("📊 FINAL STATISTICS")
        print("="*60)
        
        if not self.output_dir.exists():
            print("❌ No output directory found")
            return
        
        json_files = list(self.output_dir.glob("*.json"))
        data_files = [f for f in json_files if "scraped_data" in f.name]
        chunk_files = [f for f in json_files if "vector_chunks" in f.name]
        
        print(f"📁 Total files created: {len(json_files)}")
        print(f"   - Scraped data files: {len(data_files)}")
        print(f"   - Vector chunk files: {len(chunk_files)}")
        
        if data_files:
            # Analyze latest data file
            latest_data = sorted(data_files, key=lambda x: x.stat().st_mtime)[-1]
            file_size = latest_data.stat().st_size / (1024*1024)  # MB
            
            print(f"\n📄 Latest data file: {latest_data.name}")
            print(f"💾 File size: {file_size:.1f} MB")
            
            try:
                with open(latest_data, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                total_pages = len(data)
                total_chunks = sum(page.get('chunk_count', 0) for page in data)
                
                print(f"📊 Pages scraped: {total_pages}")
                print(f"🧩 Total chunks: {total_chunks}")
                print(f"📈 Avg chunks per page: {total_chunks/total_pages:.1f}")
                
                # Category breakdown
                categories = {}
                domains = {}
                languages = {}
                
                for page in data:
                    # Categories
                    cat = page.get('metadata', {}).get('category', 'unknown')
                    categories[cat] = categories.get(cat, 0) + 1
                    
                    # Domains
                    domain = page.get('metadata', {}).get('domain', 'unknown')
                    domains[domain] = domains.get(domain, 0) + 1
                    
                    # Languages
                    lang = page.get('metadata', {}).get('language', 'unknown')
                    languages[lang] = languages.get(lang, 0) + 1
                
                print(f"\n📋 Content breakdown:")
                print("   Categories:")
                for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True):
                    print(f"     - {cat}: {count} pages")
                
                print("   Domains:")
                for domain, count in sorted(domains.items(), key=lambda x: x[1], reverse=True):
                    print(f"     - {domain}: {count} pages")
                
                print("   Languages:")
                for lang, count in sorted(languages.items(), key=lambda x: x[1], reverse=True):
                    print(f"     - {lang}: {count} pages")
                
            except Exception as e:
                print(f"❌ Error reading data file: {e}")
        
        if chunk_files:
            # Analyze latest chunk file
            latest_chunks = sorted(chunk_files, key=lambda x: x.stat().st_mtime)[-1]
            chunk_size = latest_chunks.stat().st_size / (1024*1024)  # MB
            
            print(f"\n🧩 Vector chunks file: {latest_chunks.name}")
            print(f"💾 Chunk file size: {chunk_size:.1f} MB")
            
            try:
                with open(latest_chunks, 'r', encoding='utf-8') as f:
                    chunks = json.load(f)
                
                print(f"🧩 Total chunks: {len(chunks)}")
                
                # Chunk type breakdown
                chunk_types = {}
                avg_length = 0
                
                for chunk in chunks:
                    chunk_type = chunk.get('metadata', {}).get('chunk_type', 'unknown')
                    chunk_types[chunk_type] = chunk_types.get(chunk_type, 0) + 1
                    avg_length += len(chunk.get('text', ''))
                
                avg_length = avg_length / len(chunks) if chunks else 0
                
                print(f"📏 Average chunk length: {avg_length:.0f} characters")
                print("   Chunk types:")
                for chunk_type, count in sorted(chunk_types.items(), key=lambda x: x[1], reverse=True):
                    print(f"     - {chunk_type}: {count} chunks")
                
            except Exception as e:
                print(f"❌ Error reading chunk file: {e}")
        
        print("\n✅ Ready for vector database import!")
        print("💡 Next steps:")
        print("   1. Import vector_chunks_*.json into your vector database")
        print("   2. Create embeddings for each chunk's text")
        print("   3. Use metadata for filtering and context")

def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully"""
    print("\n🛑 Received interrupt signal")
    sys.exit(0)

def main():
    parser = argparse.ArgumentParser(description='RAG Scraper Runner')
    parser.add_argument('--uwv-pages', type=int, default=1000, help='Max pages for UWV.nl')
    parser.add_argument('--werk-pages', type=int, default=500, help='Max pages for Werk.nl')
    parser.add_argument('--sites', nargs='+', default=['uwv', 'werk'], help='Sites to scrape')
    parser.add_argument('--stats-only', action='store_true', help='Only show statistics')
    
    args = parser.parse_args()
    
    # Setup signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    runner = RAGScraperRunner()
    
    if args.stats_only:
        runner.show_final_stats()
        return
    
    try:
        # Start scraping
        pid = runner.start_scraping(
            sites=args.sites,
            max_pages_uwv=args.uwv_pages,
            max_pages_werk=args.werk_pages
        )
        
        print(f"🚀 Scraper started with PID: {pid}")
        
        # Monitor progress
        runner.monitor_progress()
        
        # Wait for completion or handle interruption
        if runner.process:
            runner.process.wait()
            
            if runner.process.returncode == 0:
                print("✅ Scraping completed successfully!")
            else:
                print(f"❌ Scraping failed with return code: {runner.process.returncode}")
        
    except KeyboardInterrupt:
        runner.stop_scraping()
    except Exception as e:
        print(f"❌ Error: {e}")
        runner.stop_scraping()
    finally:
        runner.show_final_stats()

if __name__ == "__main__":
    main()
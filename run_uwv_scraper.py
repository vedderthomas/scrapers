#!/usr/bin/env python3
"""
Run the UWV scraper and monitor progress
"""
import subprocess
import time
import os
from pathlib import Path

def monitor_progress():
    """Monitor scraping progress"""
    print("🚀 Starting UWV scraper in background...")
    
    # Start the scraper process
    process = subprocess.Popen(
        ['python', 'uwv_scraper_advanced.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        universal_newlines=True
    )
    
    print("📊 Monitoring progress (Ctrl+C to stop monitoring, scraper continues)...")
    print("="*60)
    
    try:
        while process.poll() is None:  # While process is running
            # Count scraped files
            scraped_dir = Path('scraped_pages')
            if scraped_dir.exists():
                file_count = len([f for f in scraped_dir.iterdir() if f.is_file() and f.suffix == '.html'])
                print(f"📁 Files scraped so far: {file_count}")
            
            # Check for URLs file
            urls_file = Path('uwv_urls.txt')
            if urls_file.exists():
                with open(urls_file, 'r') as f:
                    url_count = len(f.readlines())
                print(f"🔗 URLs collected: {url_count}")
            
            # Show sample of latest output
            if process.stdout:
                try:
                    line = process.stdout.readline()
                    if line:
                        print(f"📝 Latest: {line.strip()}")
                except:
                    pass
            
            time.sleep(5)  # Check every 5 seconds
            
    except KeyboardInterrupt:
        print("\n⏸️  Monitoring stopped (scraper continues in background)")
        print(f"Process ID: {process.pid}")
        print("To kill the scraper: kill -9 {process.pid}")
        return process.pid
    
    # Process finished
    stdout, stderr = process.communicate()
    
    if process.returncode == 0:
        print("✅ Scraping completed successfully!")
    else:
        print(f"❌ Scraping failed with return code: {process.returncode}")
        if stderr:
            print(f"Error: {stderr}")
    
    return None

def show_final_stats():
    """Show final statistics"""
    print("\n" + "="*60)
    print("📊 FINAL STATISTICS")
    print("="*60)
    
    # Count files
    scraped_dir = Path('scraped_pages')
    if scraped_dir.exists():
        html_files = [f for f in scraped_dir.iterdir() if f.is_file() and f.suffix == '.html']
        total_size = sum(f.stat().st_size for f in html_files)
        print(f"📁 HTML files scraped: {len(html_files)}")
        print(f"💾 Total size: {total_size / (1024*1024):.1f} MB")
    
    # Count URLs
    urls_file = Path('uwv_urls.txt')
    if urls_file.exists():
        with open(urls_file, 'r') as f:
            urls = f.readlines()
        print(f"🔗 Total URLs collected: {len(urls)}")
        
        print(f"\n📋 Sample URLs:")
        for i, url in enumerate(urls[:10]):
            print(f"  {i+1}. {url.strip()}")
        
        if len(urls) > 10:
            print(f"  ... and {len(urls)-10} more")

if __name__ == "__main__":
    try:
        process_id = monitor_progress()
        show_final_stats()
    except Exception as e:
        print(f"❌ Error: {e}")
        show_final_stats()
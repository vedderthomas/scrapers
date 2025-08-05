#!/usr/bin/env python3
"""
Monitor scraping progress
"""
import json
import time
from pathlib import Path
from datetime import datetime

def get_latest_stats():
    """Get the latest statistics file."""
    stats_dir = Path('pure_content')
    if not stats_dir.exists():
        return None
    
    stats_files = list(stats_dir.glob('stats_*.json'))
    if not stats_files:
        return None
    
    # Sort by modification time and get the latest
    latest_file = max(stats_files, key=lambda f: f.stat().st_mtime)
    
    try:
        with open(latest_file, 'r') as f:
            return json.load(f)
    except:
        return None

def monitor_progress():
    """Monitor and display scraping progress."""
    print("🔍 UWV Scraping Progress Monitor")
    print("=" * 50)
    
    while True:
        stats = get_latest_stats()
        if stats:
            total = stats.get('total_scraped', 0)
            success = stats.get('successful_extractions', 0)
            failed = stats.get('failed_extractions', 0)
            success_rate = (success / total * 100) if total > 0 else 0
            
            print(f"\r📊 Progress: {total}/3886 | ✅ Success: {success} | ❌ Failed: {failed} | 📈 Rate: {success_rate:.1f}%", end="", flush=True)
        else:
            print("\r⏳ Waiting for scraping to start...", end="", flush=True)
        
        time.sleep(5)  # Update every 5 seconds

if __name__ == "__main__":
    try:
        monitor_progress()
    except KeyboardInterrupt:
        print("\n\n👋 Monitoring stopped.")
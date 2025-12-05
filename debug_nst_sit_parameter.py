#!/usr/bin/env python3
"""
Debug script to verify what NST actually returns for different sit= parameters.
This will determine if NST serves different HTML per situation or if it's JavaScript-driven.
"""
import hashlib
import logging
from pathlib import Path
from typing import Dict, Optional

import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_URL = "https://www.naturalstattrick.com/game.php"

def fetch_nst_html(game_id: int, season: str, situation: Optional[str] = None) -> tuple[str, str]:
    """
    Fetch HTML from NST for a given game and situation.
    
    Returns:
        Tuple of (url, html_text)
    """
    url = f"{BASE_URL}?season={season}&game={game_id}"
    if situation and situation.lower() not in ('all', 'none', ''):
        url += f"&sit={situation}"
    
    sit_label = situation or "all"
    logger.info(f"Fetching {sit_label}: {url}")
    
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return url, response.text
    except Exception as e:
        logger.error(f"Error fetching {sit_label}: {e}")
        return url, ""

def hash_html(html: str) -> str:
    """Compute SHA256 hash of HTML for comparison."""
    return hashlib.sha256(html.encode('utf-8')).hexdigest()[:16]

def analyze_html_structure(html: str, sit_label: str) -> dict:
    """Analyze HTML structure to understand table layout."""
    soup = BeautifulSoup(html, 'html.parser')
    
    tables = soup.find_all('table')
    
    # Look for JavaScript that might handle situation switching
    scripts = soup.find_all('script')
    js_content = '\n'.join([s.string or '' for s in scripts if s.string])
    
    # Check for data attributes or classes that might indicate situation
    table_info = []
    for i, table in enumerate(tables[:5]):  # Only check first 5 tables
        table_info.append({
            'index': i,
            'id': table.get('id', ''),
            'class': ' '.join(table.get('class', [])),
            'rows': len(table.find_all('tr')),
        })
    
    return {
        'total_tables': len(tables),
        'table_info': table_info,
        'has_js': 'sit' in js_content.lower() or 'situation' in js_content.lower(),
        'js_length': len(js_content),
    }

def main():
    """Main debug function to compare NST HTML for different situations."""
    game_id = 20361
    season = "20252026"
    
    situations = {
        'all': None,
        '5v5': '5v5',
        'pp': 'pp',
        'pk': 'pk',
    }
    
    logger.info(f"🔍 Debugging NST HTML responses for game {game_id}, season {season}")
    logger.info("=" * 80)
    
    # Fetch HTML for each situation
    results: Dict[str, tuple[str, str, dict]] = {}
    output_dir = Path(__file__).parent / 'debug_nst_html'
    output_dir.mkdir(exist_ok=True)
    
    for sit_name, sit_param in situations.items():
        url, html = fetch_nst_html(game_id, season, sit_param)
        
        if not html:
            logger.warning(f"⚠️  No HTML returned for {sit_name}")
            continue
        
        # Save HTML to file
        html_file = output_dir / f"game_{game_id}_{sit_name}.html"
        html_file.write_text(html, encoding='utf-8')
        logger.info(f"✓ Saved {sit_name} HTML to {html_file.name} ({len(html)} bytes)")
        
        # Analyze structure
        structure = analyze_html_structure(html, sit_name)
        html_hash = hash_html(html)
        
        results[sit_name] = (url, html_hash, structure)
        
        logger.info(f"  HTML hash: {html_hash}")
        logger.info(f"  Tables: {structure['total_tables']}")
        logger.info(f"  Has JS references: {structure['has_js']}")
    
    logger.info("=" * 80)
    logger.info("📊 COMPARISON RESULTS:")
    logger.info("=" * 80)
    
    # Compare hashes
    hashes = {name: hash_val for name, (_, hash_val, _) in results.items()}
    
    all_identical = len(set(hashes.values())) == 1
    
    if all_identical:
        logger.warning("⚠️  ALL SITUATIONS RETURN IDENTICAL HTML")
        logger.warning("   This means sit= parameter does NOTHING on the server side.")
        logger.warning("   NST likely uses JavaScript to filter tables client-side.")
        logger.warning("   ❌ Per-strength scraping via read_html() is IMPOSSIBLE.")
        logger.warning("   → Solution: Use headless browser (Selenium/Playwright) OR only use ALL situation")
    else:
        logger.info("✓ HTML differs between situations!")
        logger.info("   This means NST DOES serve different HTML per situation.")
        logger.info("   ✅ We can extract per-strength data, but need to select correct table.")
        
        # Show differences
        logger.info("\nHTML Hash comparison:")
        for sit_name, hash_val in hashes.items():
            logger.info(f"  {sit_name:4s}: {hash_val}")
        
        # Find which ones differ
        unique_hashes = {}
        for sit_name, hash_val in hashes.items():
            if hash_val not in unique_hashes:
                unique_hashes[hash_val] = []
            unique_hashes[hash_val].append(sit_name)
        
        if len(unique_hashes) > 1:
            logger.info(f"\n{len(unique_hashes)} unique HTML responses:")
            for hash_val, sits in unique_hashes.items():
                logger.info(f"  {', '.join(sits)}: {hash_val}")
    
    # Analyze table structures
    logger.info("\n📋 Table structure analysis:")
    for sit_name, (url, hash_val, structure) in results.items():
        logger.info(f"\n  {sit_name.upper()}:")
        logger.info(f"    URL: {url}")
        logger.info(f"    Total tables: {structure['total_tables']}")
        logger.info(f"    First few tables:")
        for table_info in structure['table_info']:
            logger.info(f"      Table {table_info['index']}: "
                       f"id='{table_info['id']}', "
                       f"class='{table_info['class']}', "
                       f"rows={table_info['rows']}")
    
    logger.info("\n" + "=" * 80)
    logger.info("✅ Debug complete! Check debug_nst_html/ directory for saved HTML files.")
    logger.info("=" * 80)
    
    return all_identical

if __name__ == '__main__':
    main()


#!/usr/bin/env python3
"""
BeybladeHub Parts Scraper
Scrapes blades, ratchets, and bits from beybladehub.app
Outputs JSON files for the parts database.
"""

import requests
from bs4 import BeautifulSoup
import json
import re
from typing import List, Dict, Any
import hashlib

BASE_URL = "https://beybladehub.app/en/parts"

def fetch_page(url: str) -> BeautifulSoup:
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    return BeautifulSoup(response.text, 'html.parser')

def parse_weight(weight_str: str) -> tuple:
    weight_str = weight_str.replace('g', '').strip()
    if '-' in weight_str:
        parts = weight_str.split('-')
        return float(parts[1]), weight_str
    return float(weight_str), None

def scrape_blades() -> List[Dict[str, Any]]:
    print("Scraping blades...")
    soup = fetch_page(f"{BASE_URL}/blades")
    
    blades = []
    table = soup.find('table')
    if not table:
        print("No table found for blades")
        return blades
    
    rows = table.find('tbody').find_all('tr')
    for row in rows:
        cols = row.find_all('td')
        if len(cols) < 7:
            continue
        
        name_cell = cols[0]
        name = name_cell.get_text(strip=True)
        
        abbr = name_cell.get('data-abbr', '')
        if not abbr:
            abbr = ''.join([c for c in name if c.isupper()])[:6]
        
        type_str = cols[1].get_text(strip=True).upper()
        weight_str = cols[2].get_text(strip=True)
        code = cols[3].get_text(strip=True)
        spin = cols[4].get_text(strip=True)
        contact_pts = int(cols[5].get_text(strip=True))
        series = cols[6].get_text(strip=True).upper()
        
        weight, weight_range = parse_weight(weight_str)
        spin_direction = "RIGHT" if 'R' in spin else "LEFT"
        
        community_measured = '實測' in row.get_text() or 'measured' in row.get_text().lower()
        sample_match = re.search(r'(\d+)\s*筆', row.get_text())
        sample_count = int(sample_match.group(1)) if sample_match else None
        
        blade_id = name.lower().replace(' ', '').replace('.', '').replace('-', '')
        
        blades.append({
            "id": blade_id,
            "name": name,
            "abbreviation": abbr,
            "type": type_str,
            "weight": weight,
            "weightRange": weight_range,
            "code": code,
            "spinDirection": spin_direction,
            "contactPoints": contact_pts,
            "series": series,
            "releaseDate": "2024-01-01",
            "isLeftSpin": spin_direction == "LEFT",
            "isFused": False,
            "communityMeasured": community_measured,
            "sampleCount": sample_count,
            "source": "beybladehub.app"
        })
    
    print(f"Scraped {len(blades)} blades")
    return blades

def scrape_ratchets() -> List[Dict[str, Any]]:
    print("Scraping ratchets...")
    soup = fetch_page(f"{BASE_URL}/ratchets")
    
    ratchets = []
    table = soup.find('table')
    if not table:
        print("No table found for ratchets")
        return ratchets
def scrape_bits() -> List[Dict[str, Any]]:
    print("Scraping bits...")
    soup = fetch_page(f"{BASE_URL}/bits")
    
    bits = []
    table = soup.find('table')
    if not table:
        print("No table found for bits")
        return bits
    
    rows = table.find('tbody').find_all('tr')
    for row in rows:
        cols = row.find_all('td')
        if len(cols) < 8:
            continue
        
        code = cols[0].get_text(strip=True)
        name = cols[1].get_text(strip=True)
        type_str = cols[2].get_text(strip=True).upper()
        tip_shape = cols[3].get_text(strip=True).upper()
        gear_text = cols[4].get_text(strip=True).replace('GEAR ', '').replace('t', '')
        shaft_text = cols[5].get_text(strip=True).replace('SHAFT ', '')
        height = cols[6].get_text(strip=True).replace('Height ', '')
        weight_class = cols[7].get_text(strip=True).replace('Weight ', '')
        included_text = cols[8].get_text(strip=True) if len(cols) > 8 else ''
        
        gear_teeth = int(gear_text) if gear_text.isdigit() else None
        shaft_width = int(shaft_text) if shaft_text.isdigit() else None
        is_fused = 'Fused' in row.get_text() or '融合' in row.get_text()
        switchable = '↔' in height or '↔' in row.get_text()
        
        bits.append({
            "id": code.lower(),
            "code": code,
            "name": name,
            "type": type_str,
            "tipShape": tip_shape,
            "gearTeeth": gear_teeth,
            "shaftWidth": shaft_width,
            "height": height,
            "weightClass": weight_class,
            "xDashBehavior": "",
            "includedProducts": parse_code_included(included_text),
            "isFused": is_fused,
            "switchableHeight": switchable
        })
    
    print(f"Scraped {len(bits)} bits")
    return bits

def generate_hash(filepath: str) -> str:
    with open(filepath, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def main():
    import os
    os.makedirs('parts', exist_ok=True)
    os.makedirs('parts/meta', exist_ok=True)
    
    blades = scrape_blades()
    ratchets = scrape_ratchets()
    bits = scrape_bits()
    
    with open('parts/blades-v2.json', 'w') as f:
        json.dump(blades, f, indent=2)
    with open('parts/ratchets-v2.json', 'w') as f:
        json.dump(ratchets, f, indent=2)
    with open('parts/bits-v2.json', 'w') as f:
        json.dump(bits, f, indent=2)
    
    print("Done! Files written to parts/")

if __name__ == "__main__":
    main()
    
    rows = table.find('tbody').find_all('tr')
    for row in rows:
        cols = row.find_all('td')
        if len(cols) < 5:
            continue
        
        code = cols[0].get_text(strip=True)
        type_str = cols[1].get_text(strip=True).upper()
        weight_str = cols[2].get_text(strip=True).replace('Weight ', '')
        contact_pts_text = cols[3].get_text(strip=True).replace('Contact points ', '')
        height_str = cols[4].get_text(strip=True).replace('Height ', '').replace('dmm', '').strip()
        included_text = cols[5].get_text(strip=True) if len(cols) > 5 else ''
        
        height = int(re.search(r'\d+', height_str).group()) if re.search(r'\d+', height_str) else 0
        contact_points = int(contact_pts_text) if contact_pts_text.isdigit() else 0
        
        is_simple = 'Simple' in row.get_text() or '簡易' in row.get_text()
        is_metal = 'Metal' in type_str or 'M-' in code
        
        ratchets.append({
            "id": code.replace('-', '-').lower(),
            "code": code,
            "type": type_str,
            "height": height,
            "contactPoints": contact_points,
            "weightClass": weight_str,
            "includedProducts": parse_code_included(included_text),
            "isSimple": is_simple,
            "isMetal": is_metal
        })
    
    print(f"Scraped {len(ratchets)} ratchets")
    return ratchets
def parse_code_included(text: str) -> List[str]:
    codes = re.findall(r'(BX|UX|CX|BXG|UXG|CXG|M)-\d+[A-Z0-9-]*', text)
    return list(set(codes))

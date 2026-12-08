#!/usr/bin/env python3
"""
Generate manifest.json with version info and file hashes.
"""

import json
import hashlib
import os
from datetime import datetime
from pathlib import Path

PARTS_DIR = Path(__file__).parent.parent / "parts"
META_DIR = PARTS_DIR / "meta"
OUTPUT = Path(__file__).parent.parent / "manifest.json"

def file_hash(path: Path) -> str:
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

def count_items(path: Path) -> int:
    """Number of records in a file. Lists count their items; meta-v3 (an object of lists) counts all lists."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        return sum(len(v) for v in data.values() if isinstance(v, list))
    return 0

def main():
    parts_files = {
        "blades": PARTS_DIR / "blades-v2.json",
        "ratchets": PARTS_DIR / "ratchets-v2.json",
        "bits": PARTS_DIR / "bits-v2.json",
        "accessories": PARTS_DIR / "accessories-v1.json",
    }
    
    meta_files = {
        "competitive": META_DIR / "meta-v3.json",
        "bitCodeMap": META_DIR / "bit-code-map-v1.json",
    }
    
    manifest = {
        "schemaVersion": 1,
        "dataVersion": datetime.utcnow().strftime("%Y.%m.%d"),
        "lastUpdated": datetime.utcnow().isoformat() + "Z",
        "parts": {},
        "meta": {},
        "minAppVersion": "1.0.0",
        "changelog": "Auto-generated from BeybladeHub scrape",
        "integrity": {}
    }
    
    for key, path in parts_files.items():
        if path.exists():
            manifest["parts"][key] = {
                "file": f"parts/{path.name}",
                "version": 2,
                "count": count_items(path)
            }
            manifest["integrity"][path.name] = f"sha256:{file_hash(path)}"
    
    for key, path in meta_files.items():
        if path.exists():
            manifest["meta"][key] = {
                "file": f"parts/meta/{path.name}",
                "version": 1,
                "count": count_items(path)
            }
            manifest["integrity"][path.name] = f"sha256:{file_hash(path)}"
    
    with open(OUTPUT, 'w') as f:
        json.dump(manifest, f, indent=2)
    
    print(f"Manifest written to {OUTPUT}")

if __name__ == "__main__":
    main()
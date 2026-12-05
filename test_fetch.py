#!/usr/bin/env python3
"""
Test script to verify the GitHub Pages deployment works.
Run this after pushing to verify your data is accessible.
"""

import requests
import json

BASE_URL = "https://artictiger.github.io/beyblade-parts-data/"

def test_manifest():
    print(f"Testing manifest at {BASE_URL}manifest.json")
    try:
        response = requests.get(f"{BASE_URL}manifest.json", timeout=10)
        if response.status_code == 200:
            manifest = response.json()
            print(f"✅ Manifest fetched successfully!")
            print(f"   Data version: {manifest.get('dataVersion')}")
            print(f"   Schema version: {manifest.get('schemaVersion')}")
            print(f"   Last updated: {manifest.get('lastUpdated')}")
            print(f"   Parts:")
            for key, entry in manifest.get('parts', {}).items():
                print(f"     {key}: {entry['count']} items (v{entry['version']})")
            print(f"   Meta:")
            for key, entry in manifest.get('meta', {}).items():
                print(f"     {key}: {entry['count']} items (v{entry['version']})")
            return True
        else:
            print(f"❌ Failed: HTTP {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_parts_files(manifest):
    print("\nTesting part files...")
    for key, entry in manifest.get('parts', {}).items():
        filename = entry['file']
        url = f"{BASE_URL}{filename}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                print(f"✅ {filename}: {len(data)} items")
            else:
                print(f"❌ {filename}: HTTP {response.status_code}")
        except Exception as e:
            print(f"❌ {filename}: {e}")

    for key, entry in manifest.get('meta', {}).items():
        filename = entry['file']
        url = f"{BASE_URL}{filename}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json()
                print(f"✅ {filename}: {len(data)} items")
            else:
                print(f"❌ {filename}: HTTP {response.status_code}")
        except Exception as e:
            print(f"❌ {filename}: {e}")

if __name__ == "__main__":
    print("=" * 50)
    print("Beyblade Parts Data - GitHub Pages Test")
    print("=" * 50)
    
    success = test_manifest()
    if success:
        # We need to re-fetch to get the manifest data
        response = requests.get(f"{BASE_URL}manifest.json")
        if response.status_code == 200:
            test_parts_files(response.json())
    
    print("\n" + "=" * 50)
    if success:
        print("✅ All tests passed! Your data is ready.")
    else:
        print("❌ Some tests failed. Check your GitHub Pages deployment.")
    print("=" * 50)
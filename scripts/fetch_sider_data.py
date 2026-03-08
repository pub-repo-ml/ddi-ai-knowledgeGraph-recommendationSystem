#!/usr/bin/env python3
"""
SIDER (Side Effect Resource) Data Fetcher

Auto-downloads side effect data from the official SIDER database.

SIDER License: Creative Commons Attribution-NonCommercial-ShareAlike 4.0
Source: http://sideeffects.embl.de/

Usage:
    python scripts/fetch_sider_data.py
    
Output:
    external_data/sider/
        meddra_all_se.tsv          - All side effects
        meddra_freq.tsv            - Side effect frequencies
        drug_names.tsv             - Drug name mappings
"""

import os
import sys
import gzip
import requests
from pathlib import Path
from typing import Dict, List, Set
import json

# Paths
SCRIPT_DIR = Path(__file__).parent
BASE_DIR = SCRIPT_DIR.parent
SIDER_DIR = BASE_DIR / "external_data" / "sider"
SIDER_CACHE = BASE_DIR / "external_data" / "sider_cache.json"

# SIDER download URLs
SIDER_BASE_URL = "http://sideeffects.embl.de/media/download/"
SIDER_FILES = {
    "drug_names": "drug_names.tsv",
    "meddra_all_se": "meddra_all_se.tsv.gz",
    "meddra_freq": "meddra_freq.tsv.gz", 
}


def download_file(url: str, dest: Path) -> bool:
    """Download a file from URL to destination"""
    try:
        print(f"  Downloading: {url.split('/')[-1]}")
        response = requests.get(url, timeout=120, stream=True)
        response.raise_for_status()
        
        with open(dest, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        print(f"    Saved: {dest.name}")
        return True
        
    except Exception as e:
        print(f"    Error: {e}")
        return False


def decompress_gzip(gzip_path: Path) -> Path:
    """Decompress a .gz file and return path to decompressed file"""
    output_path = gzip_path.with_suffix('')  # Remove .gz
    
    with gzip.open(gzip_path, 'rb') as f_in:
        with open(output_path, 'wb') as f_out:
            f_out.write(f_in.read())
    
    # Remove the .gz file
    gzip_path.unlink()
    
    return output_path


def parse_drug_names(filepath: Path) -> Dict[str, str]:
    """Parse drug_names.tsv to map STITCH IDs to drug names"""
    drug_names = {}
    
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 2:
                stitch_id = parts[0]
                name = parts[1].lower()
                drug_names[stitch_id] = name
    
    return drug_names


def parse_side_effects(filepath: Path, drug_names: Dict[str, str]) -> Dict[str, List[Dict]]:
    """Parse meddra_all_se.tsv to get side effects by drug"""
    side_effects = {}
    
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 6:
                stitch_flat = parts[0]  # STITCH flat ID
                stitch_stereo = parts[1]  # STITCH stereo ID
                umls_cui = parts[2]  # UMLS concept ID
                meddra_type = parts[3]  # MedDRA type (PT, LLT)
                umls_name = parts[4]  # UMLS concept name
                meddra_name = parts[5]  # MedDRA name
                
                # Get drug name
                drug_name = drug_names.get(stitch_flat) or drug_names.get(stitch_stereo)
                if not drug_name:
                    continue
                
                if drug_name not in side_effects:
                    side_effects[drug_name] = []
                
                side_effects[drug_name].append({
                    'umls_cui': umls_cui,
                    'meddra_type': meddra_type,
                    'side_effect': meddra_name or umls_name,
                    'stitch_id': stitch_flat
                })
    
    return side_effects


def parse_frequencies(filepath: Path, drug_names: Dict[str, str]) -> Dict[str, Dict[str, str]]:
    """Parse meddra_freq.tsv to get side effect frequencies"""
    frequencies = {}
    
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 6:
                stitch_flat = parts[0]
                umls_cui = parts[1]
                placebo = parts[2]  # 'placebo' or empty
                freq = parts[3]  # frequency description
                lower = parts[4]  # lower bound
                upper = parts[5]  # upper bound
                meddra_name = parts[6] if len(parts) > 6 else ''
                
                drug_name = drug_names.get(stitch_flat)
                if not drug_name:
                    continue
                
                key = f"{drug_name}:{umls_cui}"
                frequencies[key] = {
                    'frequency': freq,
                    'lower_bound': lower,
                    'upper_bound': upper,
                    'placebo': placebo == 'placebo'
                }
    
    return frequencies


def build_sider_cache(drug_names: Dict, side_effects: Dict, frequencies: Dict) -> Dict:
    """Build the final SIDER cache with enriched data"""
    cache = {
        "metadata": {
            "source": "SIDER - Side Effect Resource",
            "url": "http://sideeffects.embl.de/",
            "license": "CC BY-NC-SA 4.0",
            "version": "4.1"
        },
        "drugs": {}
    }
    
    # Enrich side effects with frequency data
    for drug_name, effects in side_effects.items():
        enriched_effects = []
        seen = set()
        
        for effect in effects:
            se_name = effect['side_effect']
            if se_name in seen:
                continue
            seen.add(se_name)
            
            # Look up frequency
            key = f"{drug_name}:{effect['umls_cui']}"
            freq_data = frequencies.get(key, {})
            
            enriched_effects.append({
                'side_effect': se_name,
                'umls_cui': effect['umls_cui'],
                'frequency': freq_data.get('frequency', ''),
                'placebo': freq_data.get('placebo', False)
            })
        
        if enriched_effects:
            cache['drugs'][drug_name] = {
                'side_effects': enriched_effects[:50],  # Top 50
                'total_side_effects': len(enriched_effects)
            }
    
    return cache


def main():
    """Download and process SIDER data"""
    print("=" * 70)
    print("  SIDER Data Fetcher")
    print("  Side Effect Resource Database")
    print("=" * 70)
    print()
    print("Source: http://sideeffects.embl.de/")
    print("License: CC BY-NC-SA 4.0 (non-commercial)")
    print()
    
    # Create directories
    SIDER_DIR.mkdir(parents=True, exist_ok=True)
    
    # Check for existing cache (skip prompt if run non-interactively)
    interactive = sys.stdin.isatty() if hasattr(sys.stdin, 'isatty') else False
    
    if SIDER_CACHE.exists():
        print(f"Found existing cache: {SIDER_CACHE}")
        if interactive:
            response = input("Re-fetch data? [y/N]: ").strip().lower()
            if response != 'y':
                print("Using existing cache.")
                return
        else:
            print("Using existing cache (non-interactive mode).")
            return
    
    # Download files
    print("\n[1/4] Downloading SIDER files...")
    downloaded_files = {}
    
    for name, filename in SIDER_FILES.items():
        url = SIDER_BASE_URL + filename
        dest = SIDER_DIR / filename
        
        if download_file(url, dest):
            # Decompress if gzipped
            if filename.endswith('.gz'):
                dest = decompress_gzip(dest)
            downloaded_files[name] = dest
    
    if len(downloaded_files) < len(SIDER_FILES):
        print("\n[ERROR] Failed to download all files")
        return
    
    # Parse drug names
    print("\n[2/4] Parsing drug names...")
    drug_names = parse_drug_names(downloaded_files['drug_names'])
    print(f"    Found {len(drug_names)} drug name mappings")
    
    # Parse side effects
    print("\n[3/4] Parsing side effects...")
    side_effects = parse_side_effects(downloaded_files['meddra_all_se'], drug_names)
    print(f"    Found side effects for {len(side_effects)} drugs")
    
    # Parse frequencies
    print("\n[4/4] Parsing frequencies...")
    frequencies = parse_frequencies(downloaded_files['meddra_freq'], drug_names)
    print(f"    Found {len(frequencies)} frequency records")
    
    # Build and save cache
    print("\nBuilding cache...")
    cache = build_sider_cache(drug_names, side_effects, frequencies)
    
    with open(SIDER_CACHE, 'w') as f:
        json.dump(cache, f)
    
    file_size = SIDER_CACHE.stat().st_size / (1024 * 1024)
    
    print()
    print("=" * 70)
    print("  SIDER Data Fetch Complete")
    print("=" * 70)
    print(f"  Drugs with side effects: {len(cache['drugs'])}")
    print(f"  Cache file: {SIDER_CACHE} ({file_size:.1f} MB)")
    print()


if __name__ == "__main__":
    main()

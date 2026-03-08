#!/usr/bin/env python3
"""
CTD (Comparative Toxicogenomics Database) Data Fetcher

Fetches chemical-gene, chemical-disease, and chemical-pathway associations
from CTD's public REST API.

CTD License: Free for academic/non-commercial use
Source: http://ctdbase.org/

Usage:
    python scripts/fetch_ctd_data.py
    
Output:
    external_data/ctd_cache.json
"""

import json
import os
import sys
import time
import gzip
import requests
from pathlib import Path
from typing import Dict, List, Optional
from io import BytesIO

# Output paths
SCRIPT_DIR = Path(__file__).parent
BASE_DIR = SCRIPT_DIR.parent
CACHE_DIR = BASE_DIR / "external_data"
CACHE_FILE = CACHE_DIR / "ctd_cache.json"

# CTD download URLs (bulk download is faster than API)
CTD_URLS = {
    "chemical_gene": "https://ctdbase.org/reports/CTD_chem_gene_ixns.tsv.gz",
    "chemical_disease": "https://ctdbase.org/reports/CTD_chemicals_diseases.tsv.gz",
    "chemical_pathway": "https://ctdbase.org/reports/CTD_chem_pathways_enriched.tsv.gz",
}

# Cardiovascular-related terms for filtering
CARDIO_TERMS = [
    "cardiovascular", "cardiac", "heart", "arrhythmia", "hypertension",
    "hypotension", "thrombosis", "embolism", "stroke", "infarction",
    "atherosclerosis", "angina", "ischemia", "hemorrhage", "bleeding",
    "coagulation", "anticoagulant", "platelet", "fibrin", "warfarin",
    "aspirin", "clopidogrel", "heparin", "statin", "beta-blocker",
    "calcium channel", "ace inhibitor", "arb", "diuretic"
]


def download_and_parse_tsv(url: str, max_rows: int = 100000) -> List[Dict]:
    """Download gzipped TSV from CTD and parse relevant rows"""
    print(f"  Downloading: {url.split('/')[-1]}")
    
    try:
        response = requests.get(url, timeout=120, stream=True)
        response.raise_for_status()
        
        # Decompress gzip
        content = gzip.decompress(response.content)
        lines = content.decode('utf-8', errors='ignore').split('\n')
        
        # Parse TSV
        rows = []
        header = None
        
        for i, line in enumerate(lines):
            if line.startswith('#'):
                # Header line
                if 'ChemicalName' in line or 'chemicalName' in line.lower():
                    header = line.lstrip('#').strip().split('\t')
                continue
            
            if not line.strip():
                continue
                
            parts = line.split('\t')
            if header and len(parts) >= len(header):
                row = dict(zip(header, parts))
                rows.append(row)
                
                if len(rows) >= max_rows:
                    break
        
        print(f"    Parsed {len(rows)} rows")
        return rows
        
    except Exception as e:
        print(f"    Error downloading: {e}")
        return []


def filter_cardio_relevant(rows: List[Dict], text_fields: List[str]) -> List[Dict]:
    """Filter rows to cardiovascular-relevant entries"""
    filtered = []
    
    for row in rows:
        # Check if any text field contains cardio terms
        text = ' '.join(str(row.get(f, '')) for f in text_fields).lower()
        if any(term in text for term in CARDIO_TERMS):
            filtered.append(row)
    
    return filtered


def fetch_chemical_gene_interactions() -> Dict[str, List[Dict]]:
    """Fetch chemical-gene interactions from CTD"""
    print("\n[1/3] Fetching chemical-gene interactions...")
    
    rows = download_and_parse_tsv(CTD_URLS["chemical_gene"])
    
    # Build index by chemical name
    interactions = {}
    for row in rows:
        chem = row.get('ChemicalName', '').lower()
        if chem:
            if chem not in interactions:
                interactions[chem] = []
            interactions[chem].append({
                'gene': row.get('GeneSymbol', ''),
                'gene_id': row.get('GeneID', ''),
                'interaction': row.get('InteractionActions', ''),
                'pubmed_ids': row.get('PubMedIDs', '')
            })
    
    print(f"    Indexed {len(interactions)} chemicals with gene interactions")
    return interactions


def fetch_chemical_disease_associations() -> Dict[str, List[Dict]]:
    """Fetch chemical-disease associations from CTD"""
    print("\n[2/3] Fetching chemical-disease associations...")
    
    rows = download_and_parse_tsv(CTD_URLS["chemical_disease"])
    
    # Filter to cardio-relevant
    filtered = filter_cardio_relevant(rows, ['DiseaseName', 'ChemicalName'])
    print(f"    Filtered to {len(filtered)} cardiovascular-relevant associations")
    
    # Build index by chemical name
    associations = {}
    for row in filtered:
        chem = row.get('ChemicalName', '').lower()
        if chem:
            if chem not in associations:
                associations[chem] = []
            associations[chem].append({
                'disease': row.get('DiseaseName', ''),
                'disease_id': row.get('DiseaseID', ''),
                'direct_evidence': row.get('DirectEvidence', ''),
                'inference_score': row.get('InferenceScore', ''),
                'pubmed_ids': row.get('PubMedIDs', '')
            })
    
    print(f"    Indexed {len(associations)} chemicals with disease associations")
    return associations


def fetch_chemical_pathway_associations() -> Dict[str, List[Dict]]:
    """Fetch chemical-pathway associations from CTD"""
    print("\n[3/3] Fetching chemical-pathway associations...")
    
    rows = download_and_parse_tsv(CTD_URLS["chemical_pathway"])
    
    # Build index by chemical name
    pathways = {}
    for row in rows:
        chem = row.get('ChemicalName', '').lower()
        if chem:
            if chem not in pathways:
                pathways[chem] = []
            pathways[chem].append({
                'pathway': row.get('PathwayName', ''),
                'pathway_id': row.get('PathwayID', ''),
                'p_value': row.get('PValue', ''),
                'corrected_p_value': row.get('CorrectedPValue', ''),
                'genes': row.get('TargetMatchQty', '')
            })
    
    print(f"    Indexed {len(pathways)} chemicals with pathway associations")
    return pathways


def main():
    """Fetch all CTD data and cache locally"""
    print("=" * 70)
    print("  CTD Data Fetcher")
    print("  Comparative Toxicogenomics Database")
    print("=" * 70)
    print()
    print("Source: http://ctdbase.org/")
    print("License: Free for academic/non-commercial use")
    print()
    
    # Create cache directory
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    
    # Check for existing cache (skip prompt if run non-interactively)
    interactive = sys.stdin.isatty() if hasattr(sys.stdin, 'isatty') else False
    
    if CACHE_FILE.exists():
        print(f"Found existing cache: {CACHE_FILE}")
        if interactive:
            response = input("Re-fetch data? [y/N]: ").strip().lower()
            if response != 'y':
                print("Using existing cache.")
                return
        else:
            print("Using existing cache (non-interactive mode).")
            return
    
    # Fetch all data
    ctd_data = {
        "metadata": {
            "source": "CTD - Comparative Toxicogenomics Database",
            "url": "http://ctdbase.org/",
            "license": "Free for academic/non-commercial use",
            "fetched": time.strftime("%Y-%m-%d %H:%M:%S")
        },
        "chemical_gene_interactions": fetch_chemical_gene_interactions(),
        "chemical_disease_associations": fetch_chemical_disease_associations(),
        "chemical_pathway_associations": fetch_chemical_pathway_associations()
    }
    
    # Save cache
    print(f"\nSaving cache to {CACHE_FILE}...")
    with open(CACHE_FILE, 'w') as f:
        json.dump(ctd_data, f)
    
    # Summary
    file_size = CACHE_FILE.stat().st_size / (1024 * 1024)
    print()
    print("=" * 70)
    print("  CTD Data Fetch Complete")
    print("=" * 70)
    print(f"  Chemical-gene interactions: {len(ctd_data['chemical_gene_interactions'])} chemicals")
    print(f"  Chemical-disease associations: {len(ctd_data['chemical_disease_associations'])} chemicals")
    print(f"  Chemical-pathway associations: {len(ctd_data['chemical_pathway_associations'])} chemicals")
    print(f"  Cache file: {CACHE_FILE} ({file_size:.1f} MB)")
    print()


if __name__ == "__main__":
    main()
